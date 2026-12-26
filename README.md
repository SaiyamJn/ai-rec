# AiREC

AiREC is a multi-service recommendation platform. Upload CSV data, train a recommendation model, and serve it to your own applications through an API.

## Services

| Service | Port | Responsibility |
|---|---:|---|
| Frontend (`frontend/s`) | 5173 | Dashboard (Next.js, three.js) |
| Auth (`backend/auth`) | 8080 | Sign-up, login, Google sign-in, JWT |
| ML backend (`backend/back2`) | 8000 | Projects, training, recommendations, domain agents, experiments |
| Webhooks (`backend/webhooks_services`) | 3001 | App registration, API keys, public recommend API, feedback events, webhooks to registered apps |
| Webhooks consumer | n/a | Stores Kafka events, updates summaries, triggers retraining |
| PostgreSQL | 5432 | Main database (one schema per service) |
| Kafka | 9092 | Event stream |
| Redis | 6379 | Cache for the recommend API |

Kafka and Redis are optional in development: without them there is no event history or cache, but recommendations still work.

## Run everything with Docker

```bash
docker compose up --build
```

Open `http://localhost:5173`. For Google sign-in, set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in a `.env` file next to `docker-compose.yml`.

## Run the services by hand

Needs Node 20 or later, Python 3.11 and a PostgreSQL database. Each service creates its own schema and tables when it starts.

1. Copy `.env.example` to `.env` in `backend/auth`, `backend/back2` and `backend/webhooks_services`, and fill in the values. `JWT_SECRET` must be the same in all three; `BACK2_INTERNAL_KEY` must match between back2 and webhooks.
2. Start each service in its own terminal:

```bash
# Auth
cd backend/auth && npm install && npm start

# ML backend
cd backend/back2
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn saas_api:app --port 8000

# Webhooks
cd backend/webhooks_services && npm install && npm start

# Frontend
cd frontend/s && npm install && npm run dev
```

Optional workers, from `backend/webhooks_services`:

- `npm run start:realtime-processor`: the Kafka consumer (see `KAFKA_SETUP.md`)
- `npm run start:warehouse-rollup`: hourly and daily analytics tables; runs once, so schedule it

To check a service's database settings, run `node ../../scripts/test-db-connection.mjs` from its folder.

## Use the recommend API

Sign in and register an application on the Webhooks page to get an API key, then:

```bash
curl -X POST http://localhost:3001/api/recommend \
  -H "x-api-key: YOUR_API_KEY" -H "Content-Type: application/json" \
  -d '{"project_id": 12, "n": 5, "filters": {"mode": "air", "cities_served": ["Bangalore", "Delhi"], "cost_per_kg": {"max": 5}}}'
```

| Model type | Trained from | Send |
|---|---|---|
| Parameter-driven | One file with a target column | `item_title`, `filters`, or both |
| Content | Items file | `item_title` |
| Collaborative | Ratings file | `user_id` |
| Hybrid | Items and ratings files | `item_title`, `filters`, or both |

`filters` is an object of column names and what you need there:

| Value | Means |
|---|---|
| `"air"` | This value |
| `["Bangalore", "Delhi"]` | Any of these. In a column that lists several values, all of them |
| `{"min": 2, "max": 5}` | A number in this range; either end can be left out |
| `5` | A number as close to this as possible |

`n` sets the number of results (1 to 50, 10 if left out).

Each recommendation has a `title`, a `score` from 0 to 1 (`null` when the request asks for nothing in particular), `matches_all` (whether it meets every filter) and `facts`: the values behind the score, with `ok` telling whether each filter is met. Results that miss a filter come after all results that meet every one.

With the same key, `GET /api/models` lists the trained models the application may use: its owner's, and those trained on the sample data. `GET /api/models/{id}` gives the items, users and filters a request to that model can use (up to 200 values each), and `GET /api/models/{id}/choices?search=matrix` finds more of them.

Instead of filters, an application can send plain words:

```bash
curl -X POST http://localhost:3001/api/agent \
  -H "x-api-key: YOUR_API_KEY" -H "Content-Type: application/json" \
  -d '{"project_id": 12, "message": "an automatic diesel car under 10 lakh"}'
```

This works for every model, whatever its data is about: the agent looks the words up in that data's columns, values, names and descriptions. The answer has the same `recommendations`, and also `answer_text`, the `criteria` it understood, `notes` about what it could not use, and a `session_id`. Send that `session_id` with the next message to continue from there: "cheaper", "not that one", "how many are there?". When `status` is `clarify`, the message said nothing it could look for; `examples` then has things to ask. `GET /api/models/{id}/examples` gives the same examples up front.

An application can also train a model on its own data:

```bash
curl -X POST http://localhost:3001/api/models \
  -H "x-api-key: <your key>" \
  -F project_name=Movies \
  -F content_file=@movies.csv \
  -F 'content_schema_json={"item_id": "movieId", "item_title": "title", "target_column": "title"}' \
  -F interaction_file=@ratings.csv \
  -F 'interaction_schema_json={"user_id": "userId", "item_id": "movieId", "rating": "rating"}'
```

The columns can have any name; the two schemas say which is which. Send items, ratings or both, up to 50 MB. With both, add `-F model_type=collaborative` for a model that recommends to a person instead. `GET /api/models/{id}` says `training`, `ready` or `failed` (with the reason) in `status`. Separators can be commas, semicolons, tabs or bars. Amounts such as `1,248 CC` become numbers, and the unit moves into the column's name (`engine_cc`).

If the application has a webhook URL, AiREC posts the same recommendations there, and tells it when one of its models has been trained. Set the URL on the Webhooks page, or with the API key: `PATCH /api/me` with `{"webhook_url": "https://example.com/hook"}`. `X-AiREC-Signature` holds `sha256=` and the HMAC-SHA256 of the request body, made with the API key, so the receiver can check who sent it. A webhook is sent once, and has 10 seconds to be answered.

To go through all of this as a customer would, including the webhook, run the website in `webhook-demo/` (see its README).

## Main endpoints

**Auth:** `POST /auth/signup`, `POST /auth/login`, `GET /auth/google`

**ML backend** (full list at `http://localhost:8000/docs`): `POST /create-project/`, `GET /projects/`, `GET /project/{id}/status`, `GET /project/{id}/recommendations`, `POST /project/{id}/chat`, `POST /project/{id}/retrain`

**Webhooks,** for signed-in users: `GET /api/apps`, `POST /api/apps/register`, `PATCH /api/apps/{id}`, `DELETE /api/apps/{id}`, `POST /api/apps/{id}/test`. With an API key: `GET /api/me`, `PATCH /api/me`, `GET /api/models`, `POST /api/models`, `GET /api/models/{id}`, `GET /api/models/{id}/choices`, `GET /api/models/{id}/examples`, `POST /api/recommend`, `POST /api/agent`, `POST /api/events/{click|rating|skip|dwell}`. Open: `GET /api/webhooks/metrics`

## Repository layout

```text
backend/
  auth/                 Express service
  back2/                FastAPI service
    saas_api.py           routes and training pipeline
    dynamic_recommender.py  MLflow wrapper that loads and serves every model type
    ParameterDriven.py, Content.py, Collaborative.py   the models
    superagent.py, understanding.py, places.py   the chat: what a message asks for, and the answer in words
    columns.py            what a table's columns hold and mean
    experiment_service.py A/B experiments
  webhooks_services/    Express service, plus workers/ for the consumer and rollups
  agent_datasets/       sample logistics and supply chain CSVs
frontend/s/src/
  app/                  one folder per page (app/app/ is the signed-in part)
  scenes/               the 3D scenes
  components/, hooks/, context/
  api.js                every request to the three services
webhook-demo/           separate website that plays a customer: uses an API key, asks for recommendations, receives webhooks
k8s/                    Kubernetes manifests
scripts/deploy/         deploy.sh, rollback.sh
scripts/dr/             backup.sh, restore.sh
```

## Deploy

CI publishes images to GHCR for each push to `main`, tagged with the commit SHA. On the server:

```bash
IMAGE_PREFIX=ghcr.io/<owner>/ scripts/deploy/deploy.sh <commit-sha>
IMAGE_PREFIX=ghcr.io/<owner>/ scripts/deploy/rollback.sh
```

`deploy.sh` goes back to the previous version if a service is not healthy. Set `JWT_SECRET`, `BACK2_INTERNAL_KEY` and `CORS_ORIGINS` in a `.env` file next to `docker-compose.yml`; the defaults are for development only. The service URLs in the frontend are fixed when its image is built, so set the `NEXT_PUBLIC_*` values in the build environment.

## More

- `ARCHITECTURE.md`: how the parts work together
- `KAFKA_SETUP.md`: running Kafka locally
- `PENDING_WORK.md`: status and roadmap
