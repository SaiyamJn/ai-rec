<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/header-dark.webp">
    <img src=".github/assets/header-light.webp" width="100%" alt="AiREC: turn any table into a recommendation engine. 1, upload a table. 2, train a model. 3, get the best matches.">
  </picture>
</p>

<p align="center">
  AiREC is a multi-service recommendation platform. Upload a CSV file, train a model on it,<br>
  and use it from your own app through an API. Films, laptops, flats, freight carriers: any table works.
</p>

<p align="center">
  <img alt="Next.js 16" src="https://img.shields.io/badge/Next.js_16-be123c?style=flat-square&logo=nextdotjs&logoColor=white">
  <img alt="React 19" src="https://img.shields.io/badge/React_19-be123c?style=flat-square&logo=react&logoColor=white">
  <img alt="three.js" src="https://img.shields.io/badge/three.js-be123c?style=flat-square&logo=threedotjs&logoColor=white">
  <img alt="Tailwind CSS 4" src="https://img.shields.io/badge/Tailwind_CSS_4-be123c?style=flat-square&logo=tailwindcss&logoColor=white">
  <img alt="Python 3.11" src="https://img.shields.io/badge/Python_3.11-0e7490?style=flat-square&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0e7490?style=flat-square&logo=fastapi&logoColor=white">
  <img alt="scikit-learn" src="https://img.shields.io/badge/scikit--learn-0e7490?style=flat-square&logo=scikitlearn&logoColor=white">
  <img alt="MLflow" src="https://img.shields.io/badge/MLflow-0e7490?style=flat-square&logo=mlflow&logoColor=white">
  <img alt="Express" src="https://img.shields.io/badge/Express-404040?style=flat-square&logo=express&logoColor=white">
  <img alt="PostgreSQL 16" src="https://img.shields.io/badge/PostgreSQL_16-404040?style=flat-square&logo=postgresql&logoColor=white">
  <img alt="Kafka 4" src="https://img.shields.io/badge/Kafka_4-404040?style=flat-square&logo=apachekafka&logoColor=white">
  <img alt="Redis 7" src="https://img.shields.io/badge/Redis_7-404040?style=flat-square&logo=redis&logoColor=white">
  <img alt="Docker" src="https://img.shields.io/badge/Docker-404040?style=flat-square&logo=docker&logoColor=white">
</p>

<p align="center">
  <a href="#quick-start"><b>Quick start</b></a> ·
  <a href="#say-it-in-plain-words"><b>Plain words</b></a> ·
  <a href="#how-well-it-works"><b>Numbers</b></a> ·
  <a href="#a-look-inside"><b>Screenshots</b></a> ·
  <a href="#use-it-from-your-app"><b>API</b></a> ·
  <a href="#how-it-fits-together"><b>Architecture</b></a> ·
  <a href="#reference"><b>Reference</b></a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset=".github/assets/demo-still.webp">
    <img src=".github/assets/demo.webp" width="100%" alt="A chat in the demo shop. Asked for an animated comedy from the 90s for the kids, the agent suggests Wallace & Gromit and Toy Story. Asked for something like Toy Story, but newer, it suggests Toy Story 3, Inside Out and The Lego Movie.">
  </picture>
  <br>
  <sub>The <a href="webhook-demo">demo shop</a> asking a model trained on MovieLens films. The answers are real, not scripted.</sub>
</p>

## What it does

AiREC works out what each column of your table holds, trains a model on it, and answers questions like these:

| You want | For example | Model | Trained from |
|---|---|---|---|
| Things like this one | Films like *Toy Story* | **Content** | Items |
| What fits my needs | By air, Bangalore to Delhi, at most 5 per kg | **Parameter-driven** | Items, and the column to recommend |
| Picks for one person | Something for user 414 | **Collaborative** | Ratings |
| Likeness, needs and good ratings together | Like *Toy Story*, but newer | **Hybrid** | Items and ratings |

- **Plain words or exact filters.** Both use the same models.
- **Reasons with every result.** You see the facts behind each score, and which of your needs it meets.
- **Webhooks.** Your app is told when a model is ready, and receives a signed copy of each answer.
- **Safe updates.** A retrained model starts as a challenger. Run it beside the live one or in an A/B test, then promote it.
- **Feedback.** Clicks, ratings and skips go through Kafka into the analytics, and can start a retraining.

## Quick start

With Docker running, in the folder of this repository:

```bash
docker compose up --build
```

1. Open <http://localhost:5173> and sign up.
2. Train something. **Logistics & supply** has a **Train on sample data** button; **Recommender Studio** takes your own CSV files.
3. Open **Super agent** and ask: *an air carrier from Bangalore to Delhi under 4 per kg*.

Two more websites show AiREC from a customer's side. Both need Node 20 or later, and an API key from the **Webhooks** page.

The [**demo shop**](webhook-demo) takes any data you upload. Set filters or talk with the agent, and see the webhooks arrive. Open <http://localhost:4000> after:

```bash
cd webhook-demo && npm install && npm run dev
```

[**Cargo Desk**](logistics-demo) is a logistics platform that recommends by itself, going by what people do on it. Open <http://localhost:4001> after:

```bash
cd logistics-demo && npm install && npm run dev
```

## Say it in plain words

The agent looks your words up in the columns, values, names and descriptions of your own table. It corrects small spelling mistakes, shows what it understood, and remembers the conversation. It runs on rules, without a language model or any outside service, so the same question always gets the same answer.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/words-dark.svg">
    <img src=".github/assets/words-light.svg" width="100%" alt="How the message “a light laptop for travel under 60000 with at least 16 GB” is read. Light becomes a wish: weight, lowest first. The rest must fit: good for travel, price at most 60,000, RAM at least 16 GB. That leaves 232, then 171, then 82 of 600 laptops. The best three are the Corvid Go 13 Mk 8, the Corvid Air 13 Mk 19 and the Halden Go 13 Mk 14.">
  </picture>
</p>

More messages, on other tables too:

| You write | It looks for | Best match |
|---|---|---|
| longer battery *(right after the message above)* | The same, now with Battery: **highest first** | Vireo Air 14 Mk 5 |
| crime films of the 90s | Genres: **Crime** · Year: **1990 to 1999** | The Shawshank Redemption |
| musicals for the kids, not animated | Genres: **Musical and Children, but not Animation** | The Wizard of Oz |
| 2 bed flat in Hillview or Riverbank with a balcony | Type: **Flat** · Area: **Hillview or Riverbank** · Extras: **balcony** · Bedrooms: **2** | 62 Orchard Street, Hillview |
| an air carrier from banglore to delhi under 4 per kg | Mode: **air** · Cost per kg: **at most 4** · Cities served: **Bangalore and Delhi** | Zenanta Aviation Cargo |
| by road instead | The same, now with Mode: **road** | Kelona Trucking |
| how many westerns are there? | Genres: **Western** | 167 of the 9,737 films |

<sub>Real answers from four models. The laptops, flats and carriers are invented; the films are from MovieLens.</sub>

## How well it works

All of this was measured, on the code in this repository. The method and the numbers in tables are at the end of this section.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/quality-dark.svg">
    <img src=".github/assets/quality-light.svg" width="100%" alt="Line chart. The hidden favourite is among the first 10 suggestions for 24% of people with AiREC, 11% with the most popular films and 3% with the best rated films. Among the first 50: 44%, 26% and 13%.">
  </picture>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/speed-dark.svg">
    <img src=".github/assets/speed-light.svg" width="100%" alt="Bar chart. One answer takes 23 ms from 1,000 rows, 35 ms from 10,000 rows and 195 ms from 100,000 rows. Training takes 0.5, 1.3 and 10.5 seconds.">
  </picture>
</p>

Results that meet everything you asked for always come first. Among those, the score decides:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/score-dark.svg">
    <img src=".github/assets/score-light.svg" width="100%" alt="Bar chart of the weight of each part of the score: like an item you name 4, fits the person 4, cheaper, newer or lighter 2.5, about a topic 2.5, good overall 1.">
  </picture>
</p>

This is what a content model makes of the MovieLens films when it only knows their genres, year and average rating:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/films-dark.svg">
    <img src=".github/assets/films-light.svg" width="100%" alt="Map of 9,737 films placed by AiREC's content model. Animation, horror and documentary films each form their own group. The five films closest to Toy Story are Toy Story 2, Monsters, Inc., The Emperor's New Groove, Kirikou and the Sorceress and The Cat Returns.">
  </picture>
</p>

<details>
<summary><b>How this was measured, with the numbers in tables</b></summary>

<br>

**Finding favourites.** The data is MovieLens `ml-latest-small`: 610 people gave 100,836 ratings to 9,724 films. For each person, one film they had given at least 4 stars was hidden, and the collaborative model was trained on the rest. The table shows how often the hidden film came back near the top, among all films that person had not rated. This was done five times with different hidden films, leaving out films that nobody else had rated: 3,000 tests in all. "Best rated" sorts by average rating, where a film with few ratings counts as closer to the overall average.

| Hidden film is in the first | AiREC | Most popular | Best rated |
|---:|---:|---:|---:|
| 10 | **24.0%** | 11.0% | 3.0% |
| 50 | **44.1%** | 26.3% | 13.2% |

**Speed.** Requests to the public API on one laptop (16 cores, one ML process) without the cache, 90 for each size: a third with filters, a third for similar items, and a third in plain words. The tables have 12 columns of invented data. Training is the time from the upload until the model is ready.

| Rows | File | Answer, median | Answer, 95% within | Training |
|---:|---:|---:|---:|---:|
| 1,000 | 0.1 MB | 23 ms | 27 ms | 0.5 s |
| 10,000 | 1.1 MB | 35 ms | 38 ms | 1.3 s |
| 100,000 | 10.7 MB | 195 ms | 244 ms | 10.5 s |

</details>

## A look inside

<img src=".github/assets/agent.webp" alt="The Super agent page. Asked for the best carrier and warehouse from Bangalore to Delhi by air, it lists three carriers and three warehouses with their scores and reasons, and shows them on rings around the agent: the closer, the better the match.">

<p align="center"><sub><b>Super agent.</b> One message, two questions: a carrier and a warehouse. It reads "banglore" as Bangalore and says so.</sub></p>

<table>
  <tr>
    <td width="50%" valign="top">
      <img src=".github/assets/home.webp" alt="The home page, with a 3D map of the services and projects.">
      <p><b>Home.</b> Your services and projects on a live 3D map.</p>
    </td>
    <td width="50%" valign="top">
      <img src=".github/assets/studio.webp" alt="Recommender Studio, with a shelf of ten trained models.">
      <p><b>Recommender Studio.</b> Upload CSV files, train models and try them.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src=".github/assets/domains.webp" alt="Logistics and supply chain, with an island for each of the six prebuilt domains.">
      <p><b>Logistics & supply.</b> Six prebuilt domains with sample data.</p>
    </td>
    <td width="50%" valign="top">
      <img src=".github/assets/registry.webp" alt="The model registry, with three versions of a model on a podium and the live one in the middle.">
      <p><b>Model registry.</b> Every version of a model. Promote one to make it live.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <img src=".github/assets/experiments.webp" alt="An A/B experiment that sends half of the users to each of two models.">
      <p><b>Experiments.</b> Split users between two models and compare the results.</p>
    </td>
    <td width="50%" valign="top">
      <img src=".github/assets/webhooks.webp" alt="The Webhooks page, with a form to register an application and five registered apps as little shops.">
      <p><b>Webhooks.</b> Register an app to get its API key.</p>
    </td>
  </tr>
</table>

<sub>The apps, users and figures in these pictures are invented.</sub>

## Use it from your app

Register an application on the **Webhooks** page to get an API key. Then ask in plain words:

```bash
curl -X POST http://localhost:3001/api/agent \
  -H "x-api-key: YOUR_API_KEY" -H "Content-Type: application/json" \
  -d '{"project_id": 12, "message": "something like Toy Story, but newer"}'
```

<details>
<summary>The answer, shortened</summary>

```json
{
  "status": "ok",
  "answer_text": "Toy Story 3 is the best movie for this.",
  "criteria": [
    { "name": "like", "label": "Similar to", "text": "Toy Story" },
    { "name": "year", "label": "Year", "text": "newest first" }
  ],
  "recommendations": [
    {
      "item_id": "78499",
      "title": "Toy Story 3",
      "score": 0.8364,
      "matches_all": true,
      "facts": [
        { "name": "year", "label": "Year", "value": 2010 },
        { "name": "genres", "label": "Genres", "value": "Adventure, Animation, Children" },
        { "name": "mean_rating", "label": "Average rating", "value": 4.11, "count": 55 }
      ]
    }
  ],
  "session_id": "891e3b0a-750d-4c4e-bbab-8570fcb3f98f"
}
```

</details>

Or say exactly what you need:

```bash
curl -X POST http://localhost:3001/api/recommend \
  -H "x-api-key: YOUR_API_KEY" -H "Content-Type: application/json" \
  -d '{
    "project_id": 12,
    "n": 5,
    "filters": {
      "mode": "air",
      "cities_served": ["Bangalore", "Delhi"],
      "cost_per_kg": {"max": 5}
    }
  }'
```

An app can also bring its own data:

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/flow-dark.svg">
    <img src=".github/assets/flow-light.svg" width="100%" alt="Six steps between your app and AiREC. 1, your app uploads CSV files to /api/models. 2, a webhook says that the model is trained. 3, your app asks /api/agent in plain words. 4, the response has results with scores and reasons. 5, a webhook brings a signed copy. 6, your app sends clicks and ratings to /api/events.">
  </picture>
</p>

Nobody has to ask for a recommendation. [Cargo Desk](logistics-demo), a logistics platform in this repository, makes these requests from what people do on it: the route and the goods they choose, and what they save, book and rate.

<img src=".github/assets/cargo-desk.webp" alt="Cargo Desk, on the page for sending a shipment. Fresh food goes from Mumbai to London, and speed matters most. Beside it, AiREC recommends carriers with room for it that keep it cold, the fastest first, and like the one that was saved.">

Filters, uploads, webhooks and every endpoint are described in the [reference](#reference).

## How it fits together

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/architecture-dark.svg">
    <img src=".github/assets/architecture-light.svg" width="100%" alt="Diagram of AiREC. The dashboard talks to the auth service, the ML backend and the webhooks service. Your app sends requests to the webhooks service and receives webhooks from it. The webhooks service asks the ML backend for recommendations. Both send events to Kafka; a consumer reads them, stores them and can start a retraining. Redis caches answers. PostgreSQL has one schema per service.">
  </picture>
</p>

| Service | Port | What it does |
|---|---:|---|
| Dashboard (`frontend/s`) | 5173 | The website, in Next.js and three.js |
| Auth (`backend/auth`) | 8080 | Sign-up, login, Google sign-in, JWT |
| ML backend (`backend/back2`) | 8000 | Projects, training, recommendations, agents, experiments |
| Webhooks (`backend/webhooks_services`) | 3001 | Applications, API keys, the public API, feedback events, webhooks to registered apps |
| Webhooks consumer | n/a | Stores Kafka events, updates summaries, triggers retraining |
| PostgreSQL | 5432 | Main database, with one schema per service |
| Kafka | 9092 | Event stream |
| Redis | 6379 | Cache for the public API |

Kafka and Redis are optional in development: without them there is no event history or cache, but recommendations still work. [ARCHITECTURE.md](ARCHITECTURE.md) has the details.

## Sample data

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset=".github/assets/lanes-dark.svg">
    <img src=".github/assets/lanes-light.svg" width="100%" alt="World map of the sample data: 1,694 freight lanes between 37 cities in India, China, Europe, the Gulf, Southeast Asia and the Americas.">
  </picture>
</p>

[`backend/agent_datasets`](backend/agent_datasets) has invented data for six domains. Places, distances, times and prices agree with each other, and the ratings follow each item's quality and each user's taste, so a model has something to learn.

| | Carriers | Lanes | Warehouses | Suppliers | Materials | SKUs |
|---|---:|---:|---:|---:|---:|---:|
| Items | 1,200 | 1,694 | 1,200 | 1,200 | 1,200 | 1,200 |
| Ratings | 7,954 | 7,968 | 7,947 | 7,948 | 7,953 | 7,955 |

## Reference

[ARCHITECTURE.md](ARCHITECTURE.md) explains how the parts work together, [KAFKA_SETUP.md](KAFKA_SETUP.md) how to run Kafka locally, and [PENDING_WORK.md](PENDING_WORK.md) what is done and what is next.

<details>
<summary><b>Run the services by hand</b></summary>

<br>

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

- `npm run start:realtime-processor`: the Kafka consumer (see [KAFKA_SETUP.md](KAFKA_SETUP.md))
- `npm run start:warehouse-rollup`: hourly and daily analytics tables; runs once, so schedule it

To check a service's database settings, run `node ../../scripts/test-db-connection.mjs` from its folder.

For Google sign-in, set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`: here in `backend/auth/.env`, and with Docker in a `.env` file next to `docker-compose.yml`.

</details>

<details>
<summary><b>API: what to send and what comes back</b></summary>

<br>

What `POST /api/recommend` takes depends on the model:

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

`POST /api/agent` works for every model, whatever its data is about. Its answer has the same `recommendations`, and also `answer_text`, the `criteria` it understood, `notes` about what it could not use, and a `session_id`. Send that `session_id` with the next message to continue from there: "cheaper", "not that one", "how many are there?". When `status` is `clarify`, the message said nothing it could look for; `examples` then has things to ask. `GET /api/models/{id}/examples` gives the same examples up front.

</details>

<details>
<summary><b>API: train a model on your own data</b></summary>

<br>

```bash
curl -X POST http://localhost:3001/api/models \
  -H "x-api-key: YOUR_API_KEY" \
  -F project_name=Movies \
  -F content_file=@movies.csv \
  -F 'content_schema_json={"item_id": "movieId", "item_title": "title", "target_column": "title"}' \
  -F interaction_file=@ratings.csv \
  -F 'interaction_schema_json={"user_id": "userId", "item_id": "movieId", "rating": "rating"}'
```

The columns can have any name; the two schemas say which is which. Send items, ratings or both, up to 50 MB. With both, add `-F model_type=collaborative` for a model that recommends to a person instead. `GET /api/models/{id}` says `training`, `ready` or `failed` (with the reason) in `status`.

Separators can be commas, semicolons, tabs or bars. Amounts such as `1,248 CC` become numbers, and the unit moves into the column's name (`engine_cc`).

</details>

<details>
<summary><b>API: webhooks</b></summary>

<br>

If the application has a webhook URL, AiREC posts the same recommendations there, and tells it when one of its models has been trained. Set the URL on the Webhooks page, or with the API key: `PATCH /api/me` with `{"webhook_url": "https://example.com/hook"}`.

`X-AiREC-Signature` holds `sha256=` and the HMAC-SHA256 of the request body, made with the API key, so the receiver can check who sent it. A webhook is sent once, and has 10 seconds to be answered.

To go through all of this as a customer would, run the website in [`webhook-demo`](webhook-demo).

</details>

<details>
<summary><b>All main endpoints</b></summary>

<br>

**Auth** (8080)

| Request | What for |
|---|---|
| `POST /auth/signup`, `POST /auth/login` | Sign up and log in |
| `GET /auth/google` | Google sign-in |

**ML backend** (8000), for signed-in users. The full list is at <http://localhost:8000/docs>.

| Request | What for |
|---|---|
| `POST /create-project/` | Upload and train |
| `GET /projects/`, `GET /project/{id}/status` | Projects and how far they are |
| `GET /project/{id}/recommendations` | Recommendations |
| `POST /project/{id}/chat` | Plain words |
| `POST /project/{id}/retrain` | A new version of the model |

**Webhooks** (3001), for signed-in users

| Request | What for |
|---|---|
| `GET /api/apps`, `POST /api/apps/register` | List and register applications |
| `PATCH /api/apps/{id}`, `DELETE /api/apps/{id}` | Change or remove one |
| `POST /api/apps/{id}/test` | Send a test webhook |

**Webhooks** (3001), with an API key

| Request | What for |
|---|---|
| `GET /api/me`, `PATCH /api/me` | This application, and its webhook URL |
| `GET /api/models`, `POST /api/models` | List models, or train one |
| `GET /api/models/{id}` | Status, items, users and filters |
| `GET /api/models/{id}/choices`, `GET /api/models/{id}/examples` | Search the values, and things to ask |
| `POST /api/recommend` | Exact requirements |
| `POST /api/agent` | Plain words |
| `POST /api/events/{click\|rating\|skip\|dwell}` | Feedback |

`GET /api/webhooks/metrics` is open to everyone.

</details>

<details>
<summary><b>Repository layout</b></summary>

<br>

```text
backend/
├─ auth/                       Express: users, login, tokens
├─ back2/                      FastAPI: models, training, agents
│  ├─ saas_api.py                routes and training pipeline
│  ├─ dynamic_recommender.py     MLflow wrapper that loads and serves every model type
│  ├─ ParameterDriven.py         the models, with Content.py and Collaborative.py
│  ├─ superagent.py              the chat over the prebuilt domains
│  ├─ dataset_agent.py           the chat over any other data
│  ├─ understanding.py           what a message asks for, with words.py and places.py
│  ├─ columns.py                 what a table's columns hold and mean
│  └─ experiment_service.py      A/B experiments
├─ webhooks_services/          Express: public API and webhooks
│  └─ workers/                   the Kafka consumer and the rollups
└─ agent_datasets/             sample data, and the script that makes it
frontend/s/src/
├─ app/                        one folder per page; app/app/ is the signed-in part
├─ scenes/                     the 3D scenes
├─ components/, hooks/, context/
└─ api.js                      every request to the three services
webhook-demo/                  a customer's website for any data, separate from the rest
logistics-demo/                a customer's logistics platform, separate too
k8s/                           Kubernetes manifests
scripts/deploy/                deploy.sh, rollback.sh
scripts/dr/                    backup.sh, restore.sh
```

</details>

<details>
<summary><b>Deploy</b></summary>

<br>

CI publishes images to GHCR for each push to `main`, tagged with the commit SHA. On the server:

```bash
IMAGE_PREFIX=ghcr.io/<owner>/ scripts/deploy/deploy.sh <commit-sha>
IMAGE_PREFIX=ghcr.io/<owner>/ scripts/deploy/rollback.sh
```

`deploy.sh` goes back to the previous version if a service is not healthy. Set `JWT_SECRET`, `BACK2_INTERNAL_KEY` and `CORS_ORIGINS` in a `.env` file next to `docker-compose.yml`; the defaults are for development only. The service URLs in the frontend are fixed when its image is built, so set the `NEXT_PUBLIC_*` values in the build environment.

</details>

## Credits

Built by Rohit R Bhat, Sai Vinyas BS, Saiyam Jn and Sourabh Katti.

The films and ratings in the pictures and measurements come from [MovieLens](https://grouplens.org/datasets/movielens/), which is not part of this repository: F. Maxwell Harper and Joseph A. Konstan. 2015. *The MovieLens Datasets: History and Context.* ACM Transactions on Interactive Intelligent Systems 5, 4, Article 19. <https://doi.org/10.1145/2827872>

The icons in the diagrams are from [Lucide](https://lucide.dev), the land on the map is from [Natural Earth](https://www.naturalearthdata.com).
