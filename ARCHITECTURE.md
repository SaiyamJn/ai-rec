# AiREC architecture

```text
 Dashboard (Next.js, 5173)                     External applications
   │ JWT            │ JWT        │ JWT                  │ x-api-key
   ▼                ▼            ▼                      ▼
 Auth (8080)   ML backend (8000) ◄── internal key ── Webhooks (3001) ──► app webhook URLs
   │                │    │                              │   │
   │                │    └────────► Kafka ◄─────────────┘   └──► Redis (cache)
   │                │                 │
   │                │                 ▼
   │                │ ◄─ retrain ─ Webhooks consumer
   ▼                ▼                 ▼
 PostgreSQL: auth │ recommender │ webhooks schemas
```

## Services

- **Auth** (Express) stores users and issues a JWT holding `id`, `email` and `name`. Passwords are hashed with bcrypt. After Google sign-in it redirects to the frontend with the token.
- **ML backend** (FastAPI) checks the JWT with the shared `JWT_SECRET`. Users see their own projects, plus older projects that have no owner. Other services call it with `X-Internal-Key`.
- **Webhooks** (Express) is the public API for external applications. It checks the API key, caches results in Redis, and calls the ML backend with the internal key. Signed-in users manage their own applications with the same JWT.
- **Webhooks consumer** reads the Kafka topic and writes to PostgreSQL.
- **Frontend** (Next.js) is exported as static files and runs entirely in the browser. It sends every request through `src/api.js`. A 401 from the ML backend signs the user out.

## Training

1. `POST /create-project/` stores the CSVs under `user_uploads/`, records the column mapping, and picks the model type from the files:

   | Files | Model type |
   |---|---|
   | Items, with a target column | Parameter-driven |
   | Items, without a target column | Content |
   | Ratings | Collaborative |
   | Items and ratings | Hybrid (item attributes plus the mean rating) |

2. Training runs in a worker thread, so the API keeps responding. The project goes from `pending` to `processing`, then `ready` or `error`.
3. The fitted model is wrapped by `dynamic_recommender.py`, logged to MLflow, and saved under `project_models/`.
4. The run is added to the model registry. The first version becomes the **champion**, which serves requests. Later versions start as **challengers** until they are promoted.
5. A `training_completed` event is sent to Kafka, and `POST /api/notify` on webhooks (internal key) sends a "model ready" webhook to the owner's applications, or to every application for models trained on the sample data.

With shadow testing on, a share of requests also runs the challenger. Its results are not returned; only latency and errors are recorded.

## Recommendations

- **Dashboard:** `GET /project/{id}/recommendations` on the ML backend.
- **External application:** `POST /api/models` on webhooks passes uploaded files on to the ML backend, with the internal key and the application's owner in `X-Owner-Id`; the project then belongs to that user. `GET /api/models` shows what is available (webhooks asks the ML backend with the internal key), then `POST /api/recommend`. After the response is sent, webhooks counts the request, logs an event, and posts the result to the application's webhook URL, once, signed with its API key.
- **Domain agents:** `/agent/v1/*` answers for a logistics or supply chain domain by picking the user's matching trained project.
- **Super agent:** `/superagent/v1/chat` works out the domains, requirements, preferences and result count from a message using rules and the values in the trained tables, then uses the same path, once per domain. Chat sessions are stored in the database.
- **Dataset agent:** `/project/{id}/chat`, or `POST /api/agent` on webhooks for an external application, holds a conversation about one project, whatever is in it (`dataset_agent.py`). It finds the project trained on the other file of the same upload, so it can answer both for a person and by what items are like.

Both agents read messages with `understanding.py`, which knows a table only by its columns and values, and `words.py`, which has the English words for sizes, prices, dates, likes and dislikes. No language model is involved.

A score, from 0 to 1, is how well a row meets the requirements, lowered for less similarity (when asked for items like another), for doing worse on stated preferences, and for lower quality (ratings, and columns such as cost or reliability). Rows that miss a requirement always come after the rows that meet all of them.

## Events and retraining

Applications send feedback to `/api/events/{click|rating|skip|dwell}`. The consumer:

- stores each event in `webhooks.event_logs` and updates the windowed and total summaries
- sends events it cannot store to the dead-letter topic
- asks the ML backend to retrain a project once it has enough new negative feedback, subject to the `ETL_RETRAIN_*` limits

`npm run start:warehouse-rollup` builds the hourly and daily analytics tables from `event_logs`.

## Known limits

- An API key can use its owner's projects, models trained on the sample data, and projects without an owner. Applications registered before they had an owner can still use every trained model, but cannot upload data. Saving one on the Webhooks page makes it the user's own. Sample models trained before uploads through the API existed count as their owner's until they are trained again.
- Applications registered before they had an owner are visible to every signed-in user, with their API keys.
- Uploads and models are on local disk, so the ML backend runs as a single instance.
