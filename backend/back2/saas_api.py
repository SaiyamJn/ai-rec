import io
import json
import os
import random
import shutil
import tempfile
import time
import traceback
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from functools import lru_cache
from threading import RLock
from typing import Any, Dict, List, Literal, Optional, Tuple

from dotenv import load_dotenv

load_dotenv()  # before the local imports below: they read env vars at import time

import aiofiles
import httpx
import jwt
import mlflow
import pandas as pd
from fastapi import BackgroundTasks, Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import desc, func, or_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

import database
import dataset_agent
import experiment_service as exp_svc
import models
import schemas
import superagent
from columns import concept_of, is_blank, label_and_unit, snake, tidy
from dynamic_recommender import MLflowRecommenderWrapper, fit_model, join_ratings, name_columns, target_column
from feature_store import FeatureStore
from kafka.producer import emit_event, emit_event_bg, get_kafka_status, get_recent_events, shutdown_producer
from ParameterDriven import RATING_COUNT, ParameterDrivenRecommender
from understanding import Table, count_for, read
from vector_store import FAISS_AVAILABLE, ProjectVectorStore, evict_vector_store, get_vector_store, to_dense_for_index

_BACK2_DIR = os.path.dirname(os.path.abspath(__file__))


class InProcessTTLCache:
    def __init__(self, default_ttl_seconds: int = 45, max_entries: int = 1000):
        self.default_ttl_seconds = max(1, int(default_ttl_seconds))
        self.max_entries = max(100, int(max_entries))
        self._data: Dict[str, Any] = {}
        self._lock = RLock()

    def get(self, key: str) -> Optional[Any]:
        now = time.time()
        with self._lock:
            entry = self._data.get(key)
            if not entry:
                return None
            expires_at, value = entry
            if expires_at <= now:
                self._data.pop(key, None)
                return None
            return value

    def set(self, key: str, value: Any, ttl_seconds: Optional[int] = None) -> None:
        ttl = max(1, int(ttl_seconds or self.default_ttl_seconds))
        expires_at = time.time() + ttl
        with self._lock:
            self._data[key] = (expires_at, value)
            if len(self._data) > self.max_entries:
                # Drop oldest expiry entries first to keep cache bounded.
                stale_first = sorted(self._data.items(), key=lambda kv: kv[1][0])[: len(self._data) - self.max_entries]
                for cache_key, _ in stale_first:
                    self._data.pop(cache_key, None)

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


def _path_to_file_uri(path: str) -> str:
    path = os.path.abspath(path)
    if os.name == "nt":
        path = path.replace("\\", "/")
        return "file:///" + path if path[0] != "/" else "file://" + path
    return "file://" + path


async def notify_webhooks(event_type: str, payload: dict, owner_id: Optional[int]):
    """
    Has the webhooks service send an event to this user's apps, or to every registered app when there is no
    owner. A failure is only logged.
    """
    base = (os.getenv("WEBHOOK_SERVICE_URL") or "http://localhost:3001").rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            res = await client.post(
                f"{base}/api/notify",
                json={"event": event_type, "data": payload, "owner_id": owner_id},
                headers={"X-Internal-Key": os.getenv("BACK2_INTERNAL_KEY", "")},
            )
            res.raise_for_status()
    except httpx.HTTPError as e:
        print(f"WARN: no webhooks sent for {event_type}: {e}")


# --- App Setup & Model Storage ---
# Override with USER_UPLOADS_DIR in .env when deploying (e.g. Docker volume path).
USER_UPLOADS_DIR = os.path.normpath(os.getenv("USER_UPLOADS_DIR") or os.path.join(_BACK2_DIR, "user_uploads"))
os.makedirs(USER_UPLOADS_DIR, exist_ok=True)

# Bundled CSVs for domain agents (parameter-driven training). Repo layout: backend/agent_datasets/
AGENT_DATASETS_DIR = os.path.normpath(os.path.join(os.path.dirname(_BACK2_DIR), "agent_datasets"))

# The prebuilt domains, and the column each of them recommends from. The bundled CSVs are {domain}_content.csv and
# {domain}_interactions.csv; every other column in them can be asked for.
AGENT_PRESETS: Dict[str, Dict[str, str]] = {
    "logistics_carriers": {
        "target": "carrier_name",
        "description": "Carriers by mode, cities served, transit time, cost and reliability.",
    },
    "logistics_lanes": {
        "target": "lane_id",
        "description": "Lanes by origin, destination, mode, transit time and cost.",
    },
    "logistics_warehouses": {
        "target": "warehouse_id",
        "description": "Warehouses by place, capacity, temperature, lead time and capabilities.",
    },
    "supply_chain_suppliers": {
        "target": "supplier_name",
        "description": "Suppliers by category, place, lead time, order size, quality and risk.",
    },
    "supply_chain_materials": {
        "target": "material_id",
        "description": "Materials by type, grade, lead time, price and shelf life.",
    },
    "supply_chain_skus": {
        "target": "sku_id",
        "description": "SKUs by product, brand, lead time, stock levels, demand and price.",
    },
}
_BUNDLED = "bundled/"  # starts the stored file name of the sample data: models trained on it are for everyone


def _upload_search_dirs() -> List[str]:
    """Dirs to search for CSVs when DB has a stale absolute path (another host/container)."""
    raw = os.getenv("USER_UPLOADS_FALLBACK_DIRS", "")
    extra = [os.path.normpath(p.strip()) for p in raw.split(",") if p.strip()]
    seen = set()
    out: List[str] = []
    for p in [USER_UPLOADS_DIR] + extra:
        if p and p not in seen and os.path.isdir(p):
            seen.add(p)
            out.append(p)
    return out


def _resolve_uploaded_file_path(file: models.UploadedFile, db: Optional[Session] = None) -> Optional[str]:
    """
    Return a path to the uploaded CSV on this machine. Updates DB if the file is found under
    USER_UPLOADS_DIR (or fallbacks) by basename while the stored path points elsewhere.
    """
    if not file or not (file.storage_path or "").strip():
        return None
    stored = str(file.storage_path).strip()
    if os.path.isfile(stored):
        return stored
    base = os.path.basename(stored.replace("\\", "/"))
    for d in _upload_search_dirs():
        cand = os.path.join(d, base)
        if os.path.isfile(cand):
            if cand != stored and db is not None:
                file.storage_path = cand
                db.commit()
            return cand
    orig = (file.original_filename or "").strip()
    if orig:
        suffix = "_" + orig.replace("\\", "/").split("/")[-1]
        matches: List[str] = []
        for d in _upload_search_dirs():
            try:
                for name in os.listdir(d):
                    if name.endswith(suffix):
                        matches.append(os.path.join(d, name))
            except OSError:
                continue
        if len(matches) == 1:
            cand = matches[0]
            if cand != stored and db is not None:
                file.storage_path = cand
                db.commit()
            return cand
    return None
# Save models to a local directory (avoids MLflow artifact store and Windows path issues).
PROJECT_MODELS_DIR = os.path.join(_BACK2_DIR, "project_models")
os.makedirs(PROJECT_MODELS_DIR, exist_ok=True)
# --- END CONFIG ---

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Server starting...")
    if not os.getenv("JWT_SECRET"):
        print("WARNING: JWT_SECRET not set in backend/back2/.env. Set it (same value as auth service) or project list will return 500 and users will see no projects.")
    try:
        database.create_db_and_tables()
        print("Database tables created.")
    except Exception as e:
        print(f"WARNING: Could not connect to database. Server will start but project/recommendation APIs will fail. Error: {e}")
        print("  Check DATABASE_URL in .env and network (PostgreSQL/Neon required).")
        if "could not translate host name" in str(e) or "Name or service not known" in str(e):
            print("  → DNS cannot resolve the Neon host. Try: Neon dashboard → Connection string → use 'Direct' (non-pooler) URL, or check network/VPN/DNS (e.g. 8.8.8.8).")
    try:
        yield
    finally:
        await shutdown_producer()
        print("Server shutting down.")

app = FastAPI(lifespan=lifespan)
_cors_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:8000",
    "http://localhost:3001",
]
if os.getenv("CORS_ORIGINS"):
    _cors_origins.extend(o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip())
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {
        "ok": True,
        "service": "ml-backend",
        "docs": "/docs",
        "kafka_status": "/kafka/status",
    }


@app.get("/health")
def health():
    return {"ok": True, "service": "ml-backend"}

@app.exception_handler(OperationalError)
def handle_db_unavailable(request: Request, exc: OperationalError):
    """Return 503 with a clear message when DB (Neon/PostgreSQL) is unreachable."""
    return JSONResponse(
        status_code=503,
        content={
            "detail": "Database unavailable. Check DATABASE_URL in backend/back2/.env and ensure Neon/PostgreSQL is reachable (network, DNS)."
        },
    )

# --- Auth: JWT from auth service, or X-Internal-Key for server-to-server (webhook service) ---
BACK2_INTERNAL_KEY = os.getenv("BACK2_INTERNAL_KEY", "")

def get_current_user_id(
    authorization: Optional[str] = Header(None, alias="Authorization"),
    x_internal_key: Optional[str] = Header(None, alias="X-Internal-Key"),
    x_owner_id: Optional[int] = Header(None, alias="X-Owner-Id"),
) -> int:
    # Server-to-server: webhook service calls with X-Internal-Key to get recommendations without user JWT,
    # and adds X-Owner-Id to act for the user who registered the app.
    if BACK2_INTERNAL_KEY and x_internal_key and x_internal_key.strip() == BACK2_INTERNAL_KEY:
        return -1 if x_owner_id is None else x_owner_id
    secret = os.getenv("JWT_SECRET")
    if not secret:
        raise HTTPException(
            status_code=500,
            detail="JWT_SECRET not configured. Set it in backend/back2/.env (same value as auth service) for user-wise projects.",
        )
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization header")
    token = authorization[7:].strip()
    try:
        payload = jwt.decode(token, secret, algorithms=["HS256"])
        user_id = payload.get("id")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        return int(user_id)
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


def _queue_recommendation_event(
    background_tasks: BackgroundTasks,
    *,
    api_route: str,
    project_id: Optional[int],
    user_id: Optional[str],
    recommendations: List[Any],
    metadata: Dict[str, Any],
) -> None:
    """Log a recommendation_served event once the response has been sent."""
    background_tasks.add_task(emit_event_bg, {
        "event_type": "recommendation_served",
        "source_service": "fastapi-recommender",
        "api_route": api_route,
        "project_id": project_id,
        "user_id": user_id,
        "recommendation_count": len(recommendations),
        "recommendations_preview": [
            {"item_id": r.get("item_id"), "title": r.get("title") or r.get("value"), "score": r.get("score")}
            for r in recommendations[:5]
        ],
        "metadata": metadata,
    })


# =========================
# Super agent
# =========================

def _recall(db: Session, session_id: str) -> Dict[str, Any]:
    """What an agent wanted to remember about a conversation."""
    session = db.query(models.SuperAgentSession).filter(models.SuperAgentSession.session_id == session_id).first()
    return json.loads(session.payload_json) if session else {}


def _remember(db: Session, session_id: str, memory: Dict[str, Any]) -> None:
    row = insert(models.SuperAgentSession).values(session_id=session_id, payload_json=json.dumps(memory))
    changed = {"payload_json": row.excluded.payload_json, "updated_at": func.now()}
    db.execute(row.on_conflict_do_update(index_elements=["session_id"], set_=changed))
    db.commit()


class SuperAgentChatRequest(BaseModel):
    session_id: Optional[str] = Field(None, max_length=200, pattern=r"^[\w-]+$")  # no "/": the dataset agent's ids have one
    message: str = Field(min_length=1, max_length=2000)
    target_domain: Optional[str] = None  # overrules what the message is about
    n: int = Field(10, ge=1, le=50)  # results per domain, unless the message asks for a number


class SuperAgentChatResponse(BaseModel):
    session_id: str
    status: str  # "ok", or "clarify" when the answer_text is a question
    answer_text: str
    notes: List[str] = []  # what did not count or was read differently; a result has the notes only it needs
    options: List[str] = []  # domains to choose from when asked what this is about
    results: List[Dict[str, Any]] = []  # one entry per domain


@app.post("/superagent/v1/chat", response_model=SuperAgentChatResponse)
def superagent_chat(
    req: SuperAgentChatRequest,
    background_tasks: BackgroundTasks,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Answers a request in plain words with the user's trained domain models, and remembers the conversation."""
    if req.target_domain:
        _get_preset(req.target_domain)
    session_id = req.session_id or uuid.uuid4().hex
    memory = _recall(db, session_id)
    project_ids = _pick_projects_for_domains(db=db, current_user_id=current_user_id, domains=list(AGENT_PRESETS))

    @lru_cache(maxsize=None)
    def model_for(domain: str) -> Optional[ParameterDrivenRecommender]:
        return _load_model(_serving_path(db, project_ids[domain])).model if domain in project_ids else None

    @lru_cache(maxsize=None)
    def table_for(domain: str) -> Optional[Table]:
        model = model_for(domain)
        return model and superagent.table_of(model)

    plan = superagent.make_plan(
        req.message, memory.get("messages", []), memory.get("domains", []), req.target_domain, table_for
    )
    if plan.question:
        options = list(AGENT_PRESETS) if plan.question == superagent.ASK_DOMAIN else []
        return SuperAgentChatResponse(session_id=session_id, status="clarify", answer_text=plan.question, options=options)

    _remember(db, session_id, {"messages": plan.messages, "domains": plan.domains})
    readings = {domain: read(plan.messages, table) for domain in plan.domains if (table := table_for(domain))}
    notes = superagent.shared_notes(list(readings.values()))
    results = []
    for domain in plan.domains:
        answer = {"domain_slug": domain, "project_id": project_ids.get(domain), "criteria": [], "notes": [], "recommendations": []}
        results.append(answer)
        if domain not in readings:
            answer["summary"] = f"There is no trained model for {superagent.NOUNS[domain][1]} yet."
            continue
        reading, model = readings[domain], model_for(domain)
        answer["criteria"] = superagent.criteria(reading, table_for(domain))
        answer["notes"] = [note for note in reading.notes if note not in notes]
        if reading.asks_average:
            answer["summary"] = superagent.average(superagent.NOUNS[domain], reading, model)
        elif reading.asks_count:
            answer["summary"] = superagent.count(superagent.NOUNS[domain], reading, model)
        else:
            found = _predict_project(
                db=db,
                current_user_id=current_user_id,
                project_id=project_ids[domain],
                request={
                    "wanted": reading.wanted,
                    "prefer": reading.prefer,
                    "item_title": reading.like,
                    "without": reading.without,
                    "worst": reading.worst,
                    "n": count_for(domain, plan.messages, req.n),
                },
            )["recommendations"]
            answer.update(summary=superagent.summary(superagent.NOUNS[domain], reading, found), recommendations=found)
            _queue_recommendation_event(
                background_tasks,
                api_route="/superagent/v1/chat",
                project_id=project_ids[domain],
                user_id=None,
                recommendations=found,
                metadata={"domain_slug": domain, "session_id": session_id},
            )
    text = " ".join(answer["summary"] for answer in results)
    return SuperAgentChatResponse(session_id=session_id, status="ok", answer_text=text, notes=notes, results=results)


def get_next_project_id(db: Session) -> int:
    """Return the smallest positive integer not used as project id (reuse deleted ids)."""
    used = {row[0] for row in db.query(models.RecommenderProject.id).all()}
    candidate = 1
    while candidate in used:
        candidate += 1
    return candidate


def get_project_for_user(project_id: int, user_id: int, db: Session):
    """Return project only if it belongs to user (or legacy owner_id 0/None, or service user -1); else 404."""
    db_project = db.query(models.RecommenderProject).filter(
        models.RecommenderProject.id == project_id
    ).first()
    if not db_project:
        raise HTTPException(status_code=404, detail="Project not found.")
    if user_id == -1:
        return db_project  # internal key (webhook service)
    if db_project.owner_id is None or db_project.owner_id == 0:
        return db_project  # legacy: any authenticated user can access
    if db_project.owner_id != user_id:
        raise HTTPException(status_code=404, detail="Project not found.")
    return db_project


def _ensure_serving_control(db: Session, project_id: int) -> models.ServingControl:
    ctrl = db.query(models.ServingControl).filter(models.ServingControl.project_id == project_id).first()
    if ctrl:
        return ctrl
    ctrl = models.ServingControl(project_id=project_id)
    db.add(ctrl)
    db.commit()
    db.refresh(ctrl)
    return ctrl


def _get_champion_entry(db: Session, project_id: int) -> Optional[models.ModelRegistryEntry]:
    return (
        db.query(models.ModelRegistryEntry)
        .filter(
            models.ModelRegistryEntry.project_id == project_id,
            models.ModelRegistryEntry.role == models.ModelRegistryRole.CHAMPION.value,
            models.ModelRegistryEntry.retired_at.is_(None),
        )
        .order_by(desc(models.ModelRegistryEntry.version))
        .first()
    )


def _get_latest_challenger_entry(db: Session, project_id: int) -> Optional[models.ModelRegistryEntry]:
    return (
        db.query(models.ModelRegistryEntry)
        .filter(
            models.ModelRegistryEntry.project_id == project_id,
            models.ModelRegistryEntry.role == models.ModelRegistryRole.CHALLENGER.value,
            models.ModelRegistryEntry.retired_at.is_(None),
        )
        .order_by(desc(models.ModelRegistryEntry.version))
        .first()
    )


def _register_model_version(
    *,
    db: Session,
    db_project: models.RecommenderProject,
    model_path: str,
    metrics: Optional[Dict[str, Any]] = None,
) -> models.ModelRegistryEntry:
    last_version = (
        db.query(models.ModelRegistryEntry)
        .filter(models.ModelRegistryEntry.project_id == db_project.id)
        .order_by(desc(models.ModelRegistryEntry.version))
        .first()
    )
    next_version = int(last_version.version) + 1 if last_version else 1
    existing_champion = _get_champion_entry(db, db_project.id)
    role = models.ModelRegistryRole.CHAMPION.value if existing_champion is None else models.ModelRegistryRole.CHALLENGER.value
    now_utc = datetime.now(timezone.utc)

    row = models.ModelRegistryEntry(
        project_id=db_project.id,
        owner_id=db_project.owner_id,
        model_type=db_project.model_type,
        version=next_version,
        role=role,
        model_path=model_path,
        metrics_json=json.dumps(metrics or {}),
        promoted_at=now_utc if role == models.ModelRegistryRole.CHAMPION.value else None,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def _sync_live_model_path_from_entry(project_id: int, entry: models.ModelRegistryEntry) -> None:
    live_path = os.path.join(PROJECT_MODELS_DIR, f"project_{project_id}")
    if not entry or not entry.model_path:
        return
    if not os.path.isdir(entry.model_path):
        return
    if os.path.isdir(live_path):
        shutil.rmtree(live_path)
    shutil.copytree(entry.model_path, live_path)
    evict_vector_store(project_id)
    _api_cache.clear()


@lru_cache(maxsize=8)
def _load_saved_model(model_path: str, saved_at: int) -> MLflowRecommenderWrapper:
    return mlflow.pyfunc.load_model(_path_to_file_uri(model_path)).unwrap_python_model()


def _load_model(model_path: str) -> MLflowRecommenderWrapper:
    """The model saved at a path. The last few stay in memory until they are trained again."""
    try:
        saved_at = os.stat(os.path.join(model_path, "MLmodel")).st_mtime_ns
    except OSError:
        raise HTTPException(status_code=404, detail="Model not found. Re-train the project.")
    return _load_saved_model(model_path, saved_at)


def _serving_path(db: Session, project_id: int) -> str:
    """Where the model that answers for a project is saved."""
    champion = _get_champion_entry(db, project_id)
    if champion and os.path.isdir(champion.model_path):
        return champion.model_path
    return os.path.join(PROJECT_MODELS_DIR, f"project_{project_id}")


def _is_sample(db_project: models.RecommenderProject) -> bool:
    return any((f.original_filename or "").startswith(_BUNDLED) for f in db_project.uploaded_files)


def _has_model(project_id: int) -> bool:
    """Whether a project's trained model is on this server. The database can also list models trained elsewhere."""
    return os.path.isfile(os.path.join(PROJECT_MODELS_DIR, f"project_{project_id}", "MLmodel"))


def _timed_recommend(model_path: str, request: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], float]:
    """What a saved model recommends, and how many milliseconds that took."""
    model = _load_model(model_path)
    started = time.perf_counter()
    try:
        found = model.recommend(**request)
    except ValueError as e:  # the request does not fit the model
        raise HTTPException(status_code=400, detail=str(e))
    return found, round((time.perf_counter() - started) * 1000, 3)


async def save_file_and_schema(
    db: Session,
    project_id: int,
    file: UploadFile,
    schema_json: str,
    file_type: models.FileType
) -> models.UploadedFile:

    # Keep only the base name so a crafted filename cannot escape the uploads folder.
    safe_name = os.path.basename((file.filename or "upload.csv").replace("\\", "/"))
    storage_filename = f"{uuid.uuid4()}_{safe_name}"
    storage_path = os.path.join(USER_UPLOADS_DIR, storage_filename)

    async with aiofiles.open(storage_path, 'wb') as out_file:
        content = await file.read()
        await out_file.write(content)

    db_file = models.UploadedFile(
        project_id=project_id,
        original_filename=file.filename,
        storage_path=storage_path,
        file_type=file_type
    )
    db.add(db_file)
    db.commit()
    db.refresh(db_file)

    schema_map = json.loads(schema_json)
    for app_key, user_col in schema_map.items():
        if isinstance(user_col, list):
            for col in user_col:
                db_schema = models.SchemaMapping(
                    app_schema_key='feature_col',
                    user_csv_column=col,
                    file_id=db_file.id,
                )
                db.add(db_schema)
        else:
            db_schema = models.SchemaMapping(
                app_schema_key=app_key,
                user_csv_column=user_col,
                file_id=db_file.id,
            )
            db.add(db_schema)

    db.commit()
    return db_file


async def _create_project_from_uploads(
    *,
    background_tasks: BackgroundTasks,
    current_user_id: int,
    db: Session,
    project_name: str,
    model_type: models.ModelType,
    content_file: Optional[UploadFile] = None,
    content_schema_json: Optional[str] = None,
    interaction_file: Optional[UploadFile] = None,
    interaction_schema_json: Optional[str] = None,
) -> models.RecommenderProject:
    """Store the uploaded CSVs + column mappings as a new project and queue training."""
    db_project = models.RecommenderProject(
        id=get_next_project_id(db),
        owner_id=current_user_id,
        project_name=project_name,
        status=models.ProjectStatus.PENDING,
        model_type=model_type,
    )
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    try:
        if content_file:
            await save_file_and_schema(db, db_project.id, content_file, content_schema_json, models.FileType.CONTENT)
        if interaction_file:
            await save_file_and_schema(
                db, db_project.id, interaction_file, interaction_schema_json, models.FileType.INTERACTION
            )
        await run_in_threadpool(_training_table, db, db_project)  # tells the user now when a file does not fit
    except Exception as e:
        db.rollback()
        delete_project(db_project.id, current_user_id, db)
        raise HTTPException(status_code=400 if isinstance(e, ValueError) else 500, detail=str(e))

    background_tasks.add_task(process_project, db_project.id)
    db.refresh(db_project)
    return db_project


# --- Training ---

# What each model type needs to know about its files.
REQUIRED_COLUMNS = {
    "content": {"content": ["item_id", "item_title"]},
    "parameter_driven": {"content": ["target_column"]},
    "collaborative": {"interaction": ["user_id", "item_id", "rating"]},
    "hybrid": {"content": ["item_id"], "interaction": ["item_id", "rating"]},
}
MAX_RATINGS_TABLE = 50_000_000  # people times items a collaborative model can hold in memory
MODEL_CODE = ("dynamic_recommender.py", "columns.py", "Content.py", "Collaborative.py", "ParameterDriven.py")


def _read_csv(path: str, text_columns: List[str]) -> pd.DataFrame:
    """
    A CSV whose ids and names stay text: "001" is not 1. The header row tells whether commas, semicolons, tabs or
    bars separate the columns. Lines that do not fit the header are skipped, and named in the log.
    """
    with open(path, encoding="utf-8-sig", errors="replace") as file:
        header = file.readline()
    separator = max(",;\t|", key=header.count)
    options = {"dtype": {column: str for column in text_columns}, "low_memory": False, "sep": separator, "on_bad_lines": "warn"}
    try:
        return pd.read_csv(path, **options)
    except UnicodeDecodeError:
        return pd.read_csv(path, encoding="cp1252", encoding_errors="replace", **options)  # saved by Excel


def _read_upload(db: Session, db_project: models.RecommenderProject, file_type: str) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    An uploaded CSV of a project and what its columns are for: {"item_id": column, ..., "feature_cols": [columns]}.
    Raises ValueError when the file or a column the project's model needs is missing.
    """
    file = next((f for f in db_project.uploaded_files if f.file_type == file_type), None)
    if not file:
        raise ValueError(f"The project has no {file_type} file.")
    path = _resolve_uploaded_file_path(file, db)
    if not path:
        name = os.path.basename(str(file.storage_path).replace("\\", "/"))
        raise ValueError(f"{name!r} is not in {USER_UPLOADS_DIR!r} on this server. Upload the file again.")

    mapped = [(m.app_schema_key, m.user_csv_column) for m in file.schema_mappings if (m.user_csv_column or "").strip()]
    schema = {key: column for key, column in mapped if key != "feature_col"}
    table = _read_csv(path, name_columns({file_type: schema}))
    renamed = tidy(table, keep=schema.values())
    table = table.rename(columns=renamed)
    schema = {key: column for key, column in schema.items() if column in table.columns}
    chosen = [renamed.get(column, column) for key, column in mapped if key == "feature_col"]
    schema["feature_cols"] = [column for column in chosen if column in table.columns]
    missing = [key for key in REQUIRED_COLUMNS[db_project.model_type].get(file_type, ["item_id"]) if key not in schema]
    if missing:
        wanted = dict(mapped)
        names = ", ".join(f"{wanted[key]!r} ({key})" if key in wanted else key for key in missing)
        raise ValueError(f"{file.original_filename} has no column for: {names}. It has: {', '.join(map(str, table.columns))}.")
    return table, schema


def _training_table(db: Session, db_project: models.RecommenderProject) -> Tuple[pd.DataFrame, Dict[str, dict]]:
    """The one table a project's model learns from, and what its columns are for."""
    tables, schemas_by_file = {}, {}
    for file_type in REQUIRED_COLUMNS[db_project.model_type]:
        tables[file_type], schemas_by_file[file_type] = _read_upload(db, db_project, file_type)

    if "interaction" not in tables:
        return tables["content"], schemas_by_file
    schema = schemas_by_file["interaction"]
    keys = [schema[key] for key in ("user_id", "item_id", "rating") if key in schema]
    ratings = tables["interaction"][keys]
    ratings = ratings.assign(**{schema["rating"]: pd.to_numeric(ratings[schema["rating"]], errors="coerce")}).dropna()
    if ratings.empty:
        raise ValueError(f"The ratings file has no numbers in the column {schema['rating']!r}.")
    schema["rating_range"] = [float(ratings[schema["rating"]].min()), float(ratings[schema["rating"]].max())]
    if "content" not in tables:
        people, items = ratings[schema["user_id"]].nunique(), ratings[schema["item_id"]].nunique()
        if people * items > MAX_RATINGS_TABLE:
            raise ValueError(
                f"The ratings file is too large: {people:,} people times {items:,} items. "
                f"The most is {MAX_RATINGS_TABLE:,}. Leave out people or items with few ratings."
            )
        if any(file.file_type == "content" for file in db_project.uploaded_files):
            items, columns = _read_upload(db, db_project, "content")
            named = items.dropna(subset=[columns["item_id"], target_column(columns)])
            schema["item_names"] = dict(zip(named[columns["item_id"]], named[target_column(columns)]))
        return ratings, schemas_by_file
    joined = join_ratings(tables["content"], schemas_by_file["content"], ratings, schema)
    if not joined[RATING_COUNT].any():
        raise ValueError("No item in the ratings file is in the items file. Check that both use the same item ids.")
    return joined, schemas_by_file


def _save_model(path: str, model_type: str, table: pd.DataFrame, schemas_by_file: Dict[str, dict]) -> None:
    """Saves a model in MLflow's format. dynamic_recommender.py says what it consists of."""
    with tempfile.TemporaryDirectory() as folder:
        artifacts = {"table": os.path.join(folder, "table.csv"), "model_type_config": os.path.join(folder, "model_type.json")}
        table.to_csv(artifacts["table"], index=False)
        with open(artifacts["model_type_config"], "w") as f:
            json.dump({"model_type": model_type, "schemas": schemas_by_file}, f)
        if os.path.isdir(path):
            shutil.rmtree(path)
        mlflow.pyfunc.save_model(
            path=path,
            python_model=MLflowRecommenderWrapper(),
            artifacts=artifacts,
            code_paths=[os.path.join(_BACK2_DIR, name) for name in MODEL_CODE],
            pip_requirements=os.path.join(_BACK2_DIR, "requirements.txt"),
        )


def _build_vector_index(path: str, model_type: str, model: Any) -> None:
    """Stores the model's vectors next to it, for the similar-items and similar-users endpoints."""
    store = ProjectVectorStore(os.path.join(path, "vector_index"))
    if model_type == "collaborative":
        store.build_users_index(list(model.user_ids), model.user_features)
        store.build_items_index(list(model.item_ids), model.item_features.T)
        return
    rows, column = (
        (model.embeddings(), model.schema_map["item_id"]) if model_type == "content" else (model.feature_matrix_, model.target_col)
    )
    vectors = to_dense_for_index(rows)
    if vectors is not None:
        store.build_items_index(model.df[column].tolist(), vectors)


def _fill_feature_store(db: Session, project_id: int, model_type: str, model: Any) -> None:
    """Stores what the model knows about each item, or about each user."""
    FeatureStore.delete_project_features(db, project_id)
    if model_type == "collaborative":
        rows = [{"user_id": user, "mean_rating": float(mean)} for user, mean in model.ratings.mean(axis=1).items()]
        FeatureStore.bulk_upsert_user_features(db, project_id, rows)
        return
    id_col, features = (
        (model.schema_map["item_id"], model.features) if model_type == "content" else (model.target_col, model.askable)
    )
    records = model.df[[id_col, *(c for c in features if c != id_col)]].to_dict("records")
    rows = [
        {**{c: str(record[c]) for c in features if not is_blank(record[c])}, "item_id": str(record[id_col])} for record in records
    ]
    FeatureStore.bulk_upsert_item_features(db, project_id, rows)


# Why the last training of a project failed, until the server restarts.
_training_errors: Dict[int, str] = {}


async def process_project(project_id: int):
    """
    Background task: train the project's model, then announce it on Kafka and to webhooks.
    Training is CPU-bound, so it runs in a worker thread to keep the API responsive.
    """
    summary = await run_in_threadpool(_train_project, project_id)
    if not summary:
        return

    await emit_event({
        "event_type": "training_completed",
        "source_service": "fastapi-recommender",
        "project_id": project_id,
        "user_id": summary["owner_id"] if summary["owner_id"] != -1 else None,
        "metadata": {k: summary[k] for k in ("project_name", "model_type", "mlflow_model_name")},
    })
    await notify_webhooks("model_ready", {
        "project_id": project_id,
        "project_name": summary["project_name"],
        "model_type": summary["model_type"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }, None if summary["for_everyone"] else summary["owner_id"])


def _train_project(project_id: int) -> Optional[Dict[str, Any]]:
    """Train and register the project's model. Returns a summary, or None if training failed."""
    print(f"[Task {project_id}]: Started processing...")
    db = database.SessionLocal()
    db_project = None
    try:
        db_project = db.query(models.RecommenderProject).filter(models.RecommenderProject.id == project_id).first()
        if not db_project:
            raise ValueError("Project not found.")
        db_project.status = models.ProjectStatus.PROCESSING
        db.commit()

        model_type = db_project.model_type
        table, schemas_by_file = _training_table(db, db_project)
        model = fit_model(model_type, table, schemas_by_file)
        saved_model_path = os.path.join(PROJECT_MODELS_DIR, f"project_{project_id}")
        _save_model(saved_model_path, model_type, table, schemas_by_file)
        print(f"[Task {project_id}]: {model_type} model fitted on {len(table)} rows and saved to {saved_model_path}")
        for name, step in (
            ("vector index", lambda: _build_vector_index(saved_model_path, model_type, model)),
            ("feature store", lambda: _fill_feature_store(db, project_id, model_type, model)),
        ):
            try:
                step()
            except Exception as e:  # recommendations work without these
                db.rollback()
                print(f"[Task {project_id}]: Could not fill the {name}: {e}")

        # Snapshot the model and its vector index as an immutable registry version.
        registry_project_dir = os.path.join(PROJECT_MODELS_DIR, "registry", f"project_{project_id}")
        os.makedirs(registry_project_dir, exist_ok=True)
        last_reg = (
            db.query(models.ModelRegistryEntry)
            .filter(models.ModelRegistryEntry.project_id == project_id)
            .order_by(desc(models.ModelRegistryEntry.version))
            .first()
        )
        snapshot_version = int(last_reg.version) + 1 if last_reg else 1
        snapshot_path = os.path.join(registry_project_dir, f"v{snapshot_version}")
        if os.path.isdir(snapshot_path):
            shutil.rmtree(snapshot_path)
        shutil.copytree(saved_model_path, snapshot_path)

        # --- Update Project in DB ---
        db_project.mlflow_model_name = f"project-{project_id}-recommender"
        db_project.mlflow_model_version = snapshot_version
        db_project.status = models.ProjectStatus.READY
        db.commit()

        reg_entry = _register_model_version(
            db=db,
            db_project=db_project,
            model_path=snapshot_path,
            metrics={
                "trained_at": datetime.now(timezone.utc).isoformat(),
                "project_status": db_project.status,
                "model_type": db_project.model_type,
            },
        )

        if str(reg_entry.role) == models.ModelRegistryRole.CHALLENGER.value:
            champion = _get_champion_entry(db, project_id)
            if champion and os.path.isdir(champion.model_path):
                _sync_live_model_path_from_entry(project_id, champion)
                print(f"[Task {project_id}]: New challenger v{reg_entry.version} stored; champion v{champion.version} kept live.")
        else:
            print(f"[Task {project_id}]: Model version v{reg_entry.version} set as champion.")

        _ensure_serving_control(db, project_id)
        print(f"[Task {project_id}]: Processing complete.")

        return {
            "owner_id": db_project.owner_id,
            "for_everyone": not db_project.owner_id or _is_sample(db_project),
            "project_name": db_project.project_name,
            "model_type": db_project.model_type,
            "mlflow_model_name": db_project.mlflow_model_name,
        }

    except Exception as e:
        print(f"[Task {project_id}]: ERROR processing project. {e}")
        traceback.print_exc()
        db.rollback()
        if db_project:
            db_project.status = models.ProjectStatus.ERROR
            db.commit()
        _training_errors[project_id] = str(e) if isinstance(e, ValueError) else "Something went wrong on our side."
        return None
    finally:
        db.close()
        evict_vector_store(project_id)
        _api_cache.clear()


@app.post("/create-project/", response_model=schemas.RecommenderProject)
async def create_project(
    background_tasks: BackgroundTasks,
    current_user_id: int = Depends(get_current_user_id),
    project_name: str = Form(...),
    content_file: UploadFile = File(None),
    content_schema_json: str = Form(None),
    interaction_file: UploadFile = File(None),
    interaction_schema_json: str = Form(None),
    model_type: Optional[Literal["collaborative"]] = Form(None),
    db: Session = Depends(database.get_db)
):
    """
    Trains a model on the uploaded files. They decide its type: both files make a hybrid model, ratings alone a
    collaborative one, items with a `target_column` a parameter_driven one and other items a content one.
    With `model_type` "collaborative", an items file only gives the recommended items their names.
    """
    if not content_file and not interaction_file:
        raise HTTPException(status_code=400, detail="At least one file (content or interaction) must be provided.")
    if content_file and not content_schema_json:
        raise HTTPException(status_code=400, detail="Content schema is required if content file is provided.")
    if interaction_file and not interaction_schema_json:
        raise HTTPException(status_code=400, detail="Interaction schema is required if interaction file is provided.")

    content_schema: Dict[str, Any] = {}
    for label, raw in (("content", content_schema_json), ("interaction", interaction_schema_json)):
        if not raw:
            continue
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = None
        if not isinstance(parsed, dict):
            raise HTTPException(status_code=400, detail=f"Invalid schema JSON for the {label} file.")
        if label == "content":
            content_schema = parsed

    if model_type and not interaction_file:
        raise HTTPException(status_code=400, detail="A collaborative model needs a ratings file.")
    if interaction_file and (model_type or not content_file):
        model_type = models.ModelType.COLLABORATIVE
    elif interaction_file:
        model_type = models.ModelType.HYBRID
    elif content_schema.get("target_column"):
        model_type = models.ModelType.PARAMETER_DRIVEN  # feature_cols optional (default: all other columns)
    else:
        model_type = models.ModelType.CONTENT

    return await _create_project_from_uploads(
        background_tasks=background_tasks,
        current_user_id=current_user_id,
        db=db,
        project_name=project_name,
        model_type=model_type,
        content_file=content_file,
        content_schema_json=content_schema_json,
        interaction_file=interaction_file,
        interaction_schema_json=interaction_schema_json,
    )


@app.post("/project/{project_id}/retrain")
def retrain_project(
    project_id: int,
    background_tasks: BackgroundTasks,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Retrain the model using the project's existing dataset and schema. No need to re-upload files."""
    db_project = get_project_for_user(project_id, current_user_id, db)
    if not db_project.uploaded_files:
        raise HTTPException(status_code=400, detail="Project has no uploaded files. Cannot retrain.")
    db_project.status = models.ProjectStatus.PROCESSING
    db.commit()
    background_tasks.add_task(process_project, project_id)
    return {"message": "Retrain started.", "status": "processing"}


@app.get("/projects/", response_model=List[schemas.RecommenderProject])
def get_projects(
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    if current_user_id == -1:
        raise HTTPException(status_code=401, detail="Internal key cannot list projects.")
    # Own projects + legacy (owner_id 0 or None) so re-login still sees previously created projects
    projects = db.query(models.RecommenderProject).filter(
        or_(
            models.RecommenderProject.owner_id == current_user_id,
            models.RecommenderProject.owner_id.is_(None),
            models.RecommenderProject.owner_id == 0,
        )
    ).order_by(desc(models.RecommenderProject.id)).all()
    return projects


@app.get("/internal/models")
def list_models_for_apps(
    owner_id: Optional[int] = None,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """
    The models an app may use, newest first. For the webhooks service only, never for users.
    With the `owner_id` of the app: this user's own models with their training status, models trained on
    the sample data and models without an owner. Without it (apps registered before they had owners): every trained model.
    """
    if current_user_id != -1:
        raise HTTPException(status_code=403, detail="Only the internal key can list all models.")
    project = models.RecommenderProject
    file = models.UploadedFile
    samples = {f.project_id for f in db.query(file.project_id).filter(file.original_filename.startswith(_BUNDLED))}
    found = []
    for row in db.query(project).order_by(desc(project.id)):
        own = owner_id is not None and row.owner_id == owner_id
        if owner_id is not None and not own and row.owner_id and row.id not in samples:
            continue
        model = {"id": row.id, "name": row.project_name, "model_type": row.model_type}
        if row.status == models.ProjectStatus.READY:
            if row.mlflow_model_name and _has_model(row.id):
                found.append({**model, "status": "ready"})
        elif own and row.status == models.ProjectStatus.ERROR:
            found.append({**model, "status": "failed", "error": _training_errors.get(row.id, "Training failed.")})
        elif own:
            found.append({**model, "status": "training"})
    return found


@app.get("/kafka/status")
def kafka_status():
    return get_kafka_status()


class ServingControlsUpdateRequest(BaseModel):
    shadow_enabled: Optional[bool] = None
    shadow_percentage: Optional[int] = None
    latency_warn_ms: Optional[int] = None


@app.get("/project/{project_id}/model-registry")
def get_project_model_registry(
    project_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    get_project_for_user(project_id, current_user_id, db)
    rows = (
        db.query(models.ModelRegistryEntry)
        .filter(models.ModelRegistryEntry.project_id == project_id)
        .order_by(desc(models.ModelRegistryEntry.version))
        .all()
    )
    return {
        "project_id": project_id,
        "entries": [
            {
                "id": int(r.id),
                "version": int(r.version),
                "role": str(r.role),
                "model_type": r.model_type,
                "model_path": r.model_path,
                "metrics": json.loads(r.metrics_json or "{}"),
                "created_at": r.created_at,
                "promoted_at": r.promoted_at,
                "retired_at": r.retired_at,
            }
            for r in rows
        ],
    }


@app.post("/project/{project_id}/model-registry/{entry_id}/promote")
def promote_model_version(
    project_id: int,
    entry_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    get_project_for_user(project_id, current_user_id, db)
    target = (
        db.query(models.ModelRegistryEntry)
        .filter(models.ModelRegistryEntry.id == entry_id, models.ModelRegistryEntry.project_id == project_id)
        .first()
    )
    if not target:
        raise HTTPException(status_code=404, detail="Model version not found for project.")
    if target.retired_at is not None:
        raise HTTPException(status_code=400, detail="Cannot promote a retired version.")
    if not os.path.isdir(target.model_path):
        raise HTTPException(status_code=400, detail="Model path for this version is missing on disk.")

    current_champion = _get_champion_entry(db, project_id)
    now_utc = datetime.now(timezone.utc)
    if current_champion and current_champion.id != target.id:
        current_champion.role = models.ModelRegistryRole.RETIRED.value
        current_champion.retired_at = now_utc

    target.role = models.ModelRegistryRole.CHAMPION.value
    target.promoted_at = now_utc
    target.retired_at = None

    # Keep non-promoted active versions as challengers.
    active_others = (
        db.query(models.ModelRegistryEntry)
        .filter(
            models.ModelRegistryEntry.project_id == project_id,
            models.ModelRegistryEntry.id != target.id,
            models.ModelRegistryEntry.retired_at.is_(None),
            models.ModelRegistryEntry.role != models.ModelRegistryRole.RETIRED.value,
        )
        .all()
    )
    for row in active_others:
        row.role = models.ModelRegistryRole.CHALLENGER.value

    db.commit()
    _sync_live_model_path_from_entry(project_id, target)
    return {"project_id": project_id, "champion_version": int(target.version), "status": "promoted"}


@app.post("/project/{project_id}/model-registry/{entry_id}/retire")
def retire_model_version(
    project_id: int,
    entry_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    get_project_for_user(project_id, current_user_id, db)
    target = (
        db.query(models.ModelRegistryEntry)
        .filter(models.ModelRegistryEntry.id == entry_id, models.ModelRegistryEntry.project_id == project_id)
        .first()
    )
    if not target:
        raise HTTPException(status_code=404, detail="Model version not found for project.")
    if str(target.role) == models.ModelRegistryRole.CHAMPION.value:
        raise HTTPException(status_code=400, detail="Cannot retire champion directly. Promote another version first.")
    target.role = models.ModelRegistryRole.RETIRED.value
    target.retired_at = datetime.now(timezone.utc)
    db.commit()
    return {"project_id": project_id, "version": int(target.version), "status": "retired"}


@app.get("/project/{project_id}/serving-controls")
def get_serving_controls(
    project_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    get_project_for_user(project_id, current_user_id, db)
    ctrl = _ensure_serving_control(db, project_id)
    return {
        "project_id": project_id,
        "shadow_enabled": bool(ctrl.shadow_enabled),
        "shadow_percentage": int(ctrl.shadow_percentage or 0),
        "latency_warn_ms": int(ctrl.latency_warn_ms or 0),
    }


@app.put("/project/{project_id}/serving-controls")
def update_serving_controls(
    project_id: int,
    body: ServingControlsUpdateRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    get_project_for_user(project_id, current_user_id, db)
    ctrl = _ensure_serving_control(db, project_id)
    if body.shadow_enabled is not None:
        ctrl.shadow_enabled = bool(body.shadow_enabled)
    if body.shadow_percentage is not None:
        if body.shadow_percentage < 0 or body.shadow_percentage > 100:
            raise HTTPException(status_code=400, detail="shadow_percentage must be between 0 and 100")
        ctrl.shadow_percentage = int(body.shadow_percentage)
    if body.latency_warn_ms is not None:
        if body.latency_warn_ms < 1:
            raise HTTPException(status_code=400, detail="latency_warn_ms must be >= 1")
        ctrl.latency_warn_ms = int(body.latency_warn_ms)
    db.commit()
    db.refresh(ctrl)
    return {
        "project_id": project_id,
        "shadow_enabled": bool(ctrl.shadow_enabled),
        "shadow_percentage": int(ctrl.shadow_percentage or 0),
        "latency_warn_ms": int(ctrl.latency_warn_ms or 0),
    }


@app.get("/project/{project_id}/serving-metrics")
def get_serving_metrics(
    project_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    get_project_for_user(project_id, current_user_id, db)
    ctrl = _ensure_serving_control(db, project_id)
    champion = _get_champion_entry(db, project_id)
    challenger = _get_latest_challenger_entry(db, project_id)
    return {
        "project_id": project_id,
        "champion_version": champion.version if champion else None,
        "challenger_version": challenger.version if challenger else None,
        "champion_latency_ms": ctrl.champion_latency_ms,
        "challenger_latency_ms": ctrl.challenger_latency_ms,
        "shadow_request_count": int(ctrl.shadow_request_count or 0),
        "shadow_error_count": int(ctrl.shadow_error_count or 0),
        "last_request_at": ctrl.last_request_at,
    }

@app.get("/project/{project_id}/status", response_model=schemas.RecommenderProject)
def get_project_status(
    project_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    db_project = get_project_for_user(project_id, current_user_id, db)
    return db_project


@app.delete("/project/{project_id}")
def delete_project(
    project_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    db_project = get_project_for_user(project_id, current_user_id, db)
    for f in db_project.uploaded_files:
        resolved = _resolve_uploaded_file_path(f, db=None)
        if resolved and os.path.isfile(resolved):
            try:
                os.remove(resolved)
            except OSError:
                pass
    db.delete(db_project)
    db.query(models.ModelRegistryEntry).filter(models.ModelRegistryEntry.project_id == project_id).delete()
    db.query(models.ServingControl).filter(models.ServingControl.project_id == project_id).delete()
    session = models.SuperAgentSession
    db.query(session).filter(session.session_id.startswith(f"{project_id}/")).delete(synchronize_session=False)
    db.commit()
    evict_vector_store(project_id)
    _api_cache.clear()
    # Project ids are reused, so nothing of the old model may stay on disk.
    shutil.rmtree(os.path.join(PROJECT_MODELS_DIR, f"project_{project_id}"), ignore_errors=True)
    shutil.rmtree(os.path.join(PROJECT_MODELS_DIR, "registry", f"project_{project_id}"), ignore_errors=True)
    try:
        FeatureStore.delete_project_features(db, project_id)
    except Exception:
        pass
    return {"message": "Project deleted."}


# =============================================================================
# Vector Store endpoints
# =============================================================================

@app.get("/project/{project_id}/vector-store/status")
def vector_store_status(
    project_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Return index statistics for a project's vector store."""
    get_project_for_user(project_id, current_user_id, db)
    vstore = get_vector_store(project_id, PROJECT_MODELS_DIR)
    return vstore.status()


@app.get("/project/{project_id}/vector-store/similar-items")
def vector_store_similar_items(
    project_id: int,
    item_id: str,
    n: int = 10,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """
    Return the top-n items whose embeddings are most similar to *item_id*.
    Uses the FAISS index built at training time.
    """
    get_project_for_user(project_id, current_user_id, db)
    if not FAISS_AVAILABLE:
        raise HTTPException(status_code=501, detail="faiss-cpu is not installed. Run: pip install faiss-cpu")
    vstore = get_vector_store(project_id, PROJECT_MODELS_DIR)
    results = vstore.search_similar_items(item_id, k=max(1, min(n, 100)))
    return {"project_id": project_id, "item_id": item_id, "similar_items": results}


@app.get("/project/{project_id}/vector-store/similar-users")
def vector_store_similar_users(
    project_id: int,
    user_id: str,
    n: int = 10,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """
    Return the top-n users whose embeddings are most similar to *user_id*.
    Only available for collaborative / hybrid projects.
    """
    get_project_for_user(project_id, current_user_id, db)
    if not FAISS_AVAILABLE:
        raise HTTPException(status_code=501, detail="faiss-cpu is not installed. Run: pip install faiss-cpu")
    vstore = get_vector_store(project_id, PROJECT_MODELS_DIR)
    results = vstore.search_similar_users(user_id, k=max(1, min(n, 100)))
    return {"project_id": project_id, "user_id": user_id, "similar_users": results}


# =============================================================================
# Feature Store endpoints
# =============================================================================

@app.get("/project/{project_id}/feature-store/items")
def feature_store_list_items(
    project_id: int,
    limit: int = 100,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """List item feature rows materialised for this project (capped at *limit*)."""
    get_project_for_user(project_id, current_user_id, db)
    rows = FeatureStore.list_item_features(db, project_id, limit=max(1, min(limit, 2000)))
    return {"project_id": project_id, "count": len(rows), "items": rows}


@app.get("/project/{project_id}/feature-store/users")
def feature_store_list_users(
    project_id: int,
    limit: int = 100,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """List user feature rows materialised for this project (capped at *limit*)."""
    get_project_for_user(project_id, current_user_id, db)
    rows = FeatureStore.list_user_features(db, project_id, limit=max(1, min(limit, 2000)))
    return {"project_id": project_id, "count": len(rows), "users": rows}


@app.get("/project/{project_id}/feature-store/item/{item_id}")
def feature_store_get_item(
    project_id: int,
    item_id: str,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Return the stored feature bag for a single item."""
    get_project_for_user(project_id, current_user_id, db)
    feats = FeatureStore.get_item_features(db, project_id, item_id)
    if feats is None:
        raise HTTPException(status_code=404, detail=f"No features found for item '{item_id}' in project {project_id}.")
    return {"project_id": project_id, "item_id": item_id, "features": feats}


@app.get("/project/{project_id}/feature-store/user/{user_id}")
def feature_store_get_user(
    project_id: int,
    user_id: str,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Return the stored feature bag for a single user."""
    get_project_for_user(project_id, current_user_id, db)
    feats = FeatureStore.get_user_features(db, project_id, user_id)
    if feats is None:
        raise HTTPException(status_code=404, detail=f"No features found for user '{user_id}' in project {project_id}.")
    return {"project_id": project_id, "user_id": user_id, "features": feats}


class UserFeaturesUpdateRequest(BaseModel):
    features: Dict[str, Any]


@app.post("/project/{project_id}/feature-store/user/{user_id}")
def feature_store_update_user(
    project_id: int,
    user_id: str,
    body: UserFeaturesUpdateRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """
    Upsert a user's feature bag.  Use this as a lightweight feedback-loop hook:
    after a click/rating event, push updated signals (e.g. avg_rating, last_category)
    so the next recommendation call can read fresh user context.
    """
    get_project_for_user(project_id, current_user_id, db)
    FeatureStore.upsert_user_features(db, project_id, user_id, body.features)
    return {"project_id": project_id, "user_id": user_id, "status": "updated"}


def _ready_model(project_id: int, user_id: int, db: Session) -> Tuple[models.RecommenderProject, MLflowRecommenderWrapper]:
    """A trained project this user may use, and the model that answers for it."""
    db_project = get_project_for_user(project_id, user_id, db)
    if db_project.status != models.ProjectStatus.READY:
        raise HTTPException(status_code=400, detail=f"Project status is {db_project.status}.")
    return db_project, _load_model(_serving_path(db, project_id))


MAX_OPTIONS = 2000  # values offered per dropdown (keeps response and UI fast)
API_CACHE_TTL_SECONDS = int(os.getenv("API_CACHE_TTL_SECONDS", "45"))
_api_cache = InProcessTTLCache(default_ttl_seconds=API_CACHE_TTL_SECONDS, max_entries=1500)


def _cache_key(namespace: str, payload: Dict[str, Any]) -> str:
    safe_payload = payload or {}
    return f"{namespace}:{json.dumps(safe_payload, sort_keys=True, default=str)}"


def _matching(values: List[str], search: str) -> List[str]:
    """The values that contain the text, those that start with it first. At most MAX_OPTIONS."""
    text = search.strip().lower()
    if text:
        values = sorted((v for v in values if text in v.lower()), key=lambda v: not v.lower().startswith(text))
    return values[:MAX_OPTIONS]


@app.get("/project/{project_id}/target-values", response_model=schemas.TargetValuesResponse)
def get_project_target_values(
    project_id: int,
    search: str = "",
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """The items a request can ask similar ones for. For content, parameter_driven and hybrid projects."""
    _, model = _ready_model(project_id, current_user_id, db)
    if model.model_type == "collaborative":
        raise HTTPException(status_code=400, detail="This project recommends to users, not from items.")
    return schemas.TargetValuesResponse(target_column=model.title_column, target_values=_matching(model.titles(), search))


@app.get("/project/{project_id}/users", response_model=List[schemas.ProjectUserResponse])
def get_project_users(
    project_id: int,
    search: str = "",
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """The users a collaborative project knows."""
    _, model = _ready_model(project_id, current_user_id, db)
    if model.model_type != "collaborative":
        raise HTTPException(status_code=400, detail="Only collaborative projects recommend to users.")
    return [{"id": user} for user in _matching([str(user) for user in model.model.user_ids], search)]


def _describe_column(model: ParameterDrivenRecommender, column: str) -> schemas.ContextOptionColumn:
    """A column a request can filter by, and what it can be set to."""
    label, unit = model.labels.get(column) or label_and_unit(column)
    kind, concept = model.kinds[column], concept_of(column)
    described = {"name": column, "label": label, "unit": unit, "column_type": COLUMN_TYPES[kind]}
    if kind == "number":
        low, high = model.span(column) or (0, 0)
        described["numeric_range"] = {"min": low, "max": high if high > low else low + 1}
        described["better"] = concept.better if concept else None
    else:
        described["values"] = model.choices(column)[:MAX_OPTIONS]
    return schemas.ContextOptionColumn(**described)


COLUMN_TYPES = {"number": "numeric", "choice": "categorical", "list": "list"}


@app.get("/project/{project_id}/context-options", response_model=schemas.ContextOptionsResponse)
def get_project_context_options(
    project_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """What a request to a parameter_driven or hybrid project can contain: its filters, and items to start from."""
    _, wrapper = _ready_model(project_id, current_user_id, db)
    if wrapper.model_type not in ("parameter_driven", "hybrid"):
        raise HTTPException(status_code=400, detail="Only parameter_driven and hybrid projects have filters.")
    model = wrapper.model
    return schemas.ContextOptionsResponse(
        target_column=model.target_col,
        feature_columns=[_describe_column(model, column) for column in model.askable],
        target_values=model.target_values()[:MAX_OPTIONS],
    )


def _filters_from_query(request: Request) -> Dict[str, Any]:
    """
    Filters given as query parameters: a text or a number, or JSON for several values or a range.
    For example ?mode=air&cities_served=["Delhi","Mumbai"]&cost_per_kg={"max":4}
    """
    filters = {}
    for name in dict.fromkeys(request.query_params):
        if name in ("user_id", "item_title", "n"):
            continue
        values = [v for v in request.query_params.getlist(name) if v.strip()]
        if len(values) == 1 and values[0].lstrip()[:1] in ("[", "{"):
            try:
                values = [json.loads(values[0])]
            except json.JSONDecodeError:
                raise HTTPException(status_code=400, detail=f"The filter “{name}” is not valid JSON.")
        if values:
            filters[name] = values if len(values) > 1 else values[0]
    return filters


@app.get("/project/{project_id}/recommendations", response_model=schemas.RecommendationResponse)
def get_recommendations(
    request: Request,
    project_id: int,
    background_tasks: BackgroundTasks,
    user_id: Optional[str] = None,
    item_title: Optional[str] = None,
    n: int = Query(10, ge=1, le=100),
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """
    Recommendations from a trained project. Content projects need an item_title and collaborative projects a
    user_id. The others take an item_title, filters, or both; filters are query parameters named after a column.
    """
    db_project = get_project_for_user(project_id, current_user_id, db)
    filters = _filters_from_query(request) if db_project.model_type in ("parameter_driven", "hybrid") else {}
    cache_key = _cache_key(
        "project_recommendations",
        {"project_id": project_id, "filters": filters, "item_title": item_title, "user_id": user_id, "n": n},
    )
    response = _api_cache.get(cache_key)
    if response is None:
        found = _predict_project(
            db=db,
            current_user_id=current_user_id,
            project_id=project_id,
            request={"wanted": filters, "item_title": item_title, "user_id": user_id, "n": n},
        )["recommendations"]
        response = {
            "input_item_title": item_title,
            "input_user_id": user_id,
            "model_type": db_project.model_type,
            "recommendations": found,
        }
        _api_cache.set(cache_key, response)

    # The webhooks service logs its own event (with the app name) for calls it proxies here.
    if current_user_id != -1:
        _queue_recommendation_event(
            background_tasks,
            api_route=f"/project/{project_id}/recommendations",
            project_id=project_id,
            user_id=user_id,
            recommendations=response["recommendations"],
            metadata={},
        )
    return response


# =========================
# Dataset agent
# =========================

class DatasetChatRequest(BaseModel):
    session_id: Optional[str] = Field(None, max_length=200)
    message: str = Field(min_length=1, max_length=2000)
    n: int = Field(10, ge=1, le=50)  # results, unless the message asks for a number


class DatasetChatResponse(BaseModel):
    session_id: str
    status: str  # "ok", or "clarify" when the answer_text is a question
    answer_text: str
    notes: List[str]  # what did not count or was read differently
    criteria: List[Dict[str, str]]  # what counted: {"name": column, "label", "text"}
    recommendations: List[Dict[str, Any]]
    examples: List[str]  # things to ask, with a question


def _dataset(project_id: int, user_id: int, db: Session) -> Tuple[dataset_agent.Dataset, Dict[MLflowRecommenderWrapper, int]]:
    """
    What the dataset agent talks about, and the project of each model it asks. One model knows the items, another
    who likes what. They are two projects of one name when a dataset has both, so either finds the other.
    """
    db_project, model = _ready_model(project_id, user_id, db)
    knows_people, project = model.model_type == "collaborative", models.RecommenderProject
    others = db.query(project).filter(
        project.id != project_id,
        project.project_name == db_project.project_name,
        project.owner_id.is_not_distinct_from(db_project.owner_id),
        project.status == models.ProjectStatus.READY,
        (project.model_type != "collaborative") if knows_people else (project.model_type == "collaborative"),
    )
    for other in sorted(others, key=lambda p: abs(p.id - project_id)):  # made together: ids next to each other
        if not _has_model(other.id) or (_is_sample(db_project) and not _is_sample(other)):
            continue  # the sample data is for everyone, the other data of its owner is not
        partner = _load_model(_serving_path(db, other.id))
        items, people = (partner, model) if knows_people else (model, partner)
        if dataset_agent.same_items(items, people):
            return dataset_agent.dataset_of(db_project.project_name, items, people), {model: project_id, partner: other.id}
    items, people = (None, model) if knows_people else (model, None)
    return dataset_agent.dataset_of(db_project.project_name, items, people), {model: project_id}


@app.get("/project/{project_id}/chat")
def get_chat_examples(
    project_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """What someone can ask about a project's data: a sentence, and examples that have an answer."""
    dataset, _ = _dataset(project_id, current_user_id, db)
    return {"about": dataset.about, "examples": dataset.examples}


@app.post("/project/{project_id}/chat", response_model=DatasetChatResponse)
def chat_about_project(
    project_id: int,
    req: DatasetChatRequest,
    background_tasks: BackgroundTasks,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Answers a request in plain words with a project's model, whatever its data is about, and remembers the conversation."""
    dataset, project_ids = _dataset(project_id, current_user_id, db)
    session_id = req.session_id or uuid.uuid4().hex
    memory_id = f"{project_id}/{current_user_id}/{session_id}"

    def recommend(model: MLflowRecommenderWrapper, request: Dict[str, Any]) -> List[Dict[str, Any]]:
        answer = _predict_project(db=db, current_user_id=current_user_id, project_id=project_ids[model], request=request)
        return answer["recommendations"]

    answer, memory = dataset_agent.chat(dataset, req.message, _recall(db, memory_id), req.n, recommend)
    _remember(db, memory_id, memory)
    # The webhooks service logs its own event (with the app name) for calls it proxies here.
    if answer["recommendations"] and current_user_id != -1:
        _queue_recommendation_event(
            background_tasks,
            api_route=f"/project/{project_id}/chat",
            project_id=project_id,
            user_id=None,
            recommendations=answer["recommendations"],
            metadata={"session_id": session_id},
        )
    return {"session_id": session_id, **answer}


# =========================
# Domain agents
# =========================

class AgentRequest(BaseModel):
    """`context` holds filters: {column: value}, with the same values as `filters` in the recommend API."""

    correlation_id: Optional[str] = None
    context: Dict[str, Any] = {}
    item_title: Optional[str] = None
    n: int = Field(10, ge=1, le=50)


class AgentSingleRecommendRequest(AgentRequest):
    target_domain: Optional[str] = None  # worked out from the columns in `context` when left out


class AgentDomainRecommendRequest(AgentRequest):
    project_id: int


class AgentOrchestrateRequest(AgentRequest):
    domains: List[str] = []  # worked out from the columns in `context` when left out
    project_id_map: Dict[str, int] = {}  # domain -> project, for domains that should not use the newest one


@lru_cache(maxsize=None)
def _domain_columns(domain: str) -> frozenset:
    """The columns the bundled dataset of a domain has."""
    path = os.path.join(AGENT_DATASETS_DIR, f"{domain}_content.csv")
    return frozenset(pd.read_csv(path, nrows=0).columns) if os.path.isfile(path) else frozenset()


def _domains_for_context(context: Dict[str, Any]) -> List[str]:
    """The domain that knows most of these columns. Empty when none or more than one fits best."""
    known = {domain: len(_domain_columns(domain) & {snake(name) for name in context}) for domain in AGENT_PRESETS}
    best = [domain for domain, count in known.items() if count and count == max(known.values())]
    return best if len(best) == 1 else []


def _pick_projects_for_domains(*, db: Session, current_user_id: int, domains: List[str]) -> Dict[str, int]:
    """
    The trained project that answers for each domain: one whose name contains the domain, or else one that
    recommends the domain's column. Hybrid projects come first, then the newest. Domains without a
    trained project are left out.
    """
    ready = db.query(models.RecommenderProject).filter(
        models.RecommenderProject.status == models.ProjectStatus.READY,
        models.RecommenderProject.model_type.in_(["hybrid", "parameter_driven"]),  # the types that take requirements
        or_(
            models.RecommenderProject.owner_id == current_user_id,
            models.RecommenderProject.owner_id.is_(None),
            models.RecommenderProject.owner_id == 0,
        ),
    ).order_by(models.RecommenderProject.model_type, desc(models.RecommenderProject.id))
    candidates = [p for p in ready if _has_model(p.id)]
    targets = dict(
        db.query(models.UploadedFile.project_id, models.SchemaMapping.user_csv_column)
        .join(models.SchemaMapping, models.SchemaMapping.file_id == models.UploadedFile.id)
        .filter(
            models.UploadedFile.project_id.in_([p.id for p in candidates]),
            models.UploadedFile.file_type == models.FileType.CONTENT,
            models.SchemaMapping.app_schema_key == "target_column",
        )
        .all()
    )
    picked = {}
    for domain in domains:
        target = AGENT_PRESETS.get(domain, {}).get("target")
        named = [p.id for p in candidates if domain.lower() in str(p.project_name or "").lower()]
        found = named or [p.id for p in candidates if target and targets.get(p.id) == target]
        if found:
            picked[domain] = found[0]
    return picked


def _predict_project(*, db: Session, current_user_id: int, project_id: int, request: Dict[str, Any]) -> Dict[str, Any]:
    """
    Answers a request, given as the arguments of MLflowRecommenderWrapper.recommend, with the project's
    champion model. A share of the traffic also runs the challenger, to compare latency and errors.
    """
    db_project, model = _ready_model(project_id, current_user_id, db)
    unknown = model.unknown_filters(request.get("wanted"))
    if unknown and not request.get("freely"):  # the dataset agent only asks for columns there are, of any model
        names = ", ".join(f"“{name}”" for name in unknown)
        raise HTTPException(status_code=400, detail=f"This project has no column {names} to filter by.")

    champion = _get_champion_entry(db, project_id)
    found, latency_ms = _timed_recommend(_serving_path(db, project_id), request)

    serving_ctrl = _ensure_serving_control(db, project_id)
    serving_ctrl.last_request_at = datetime.now(timezone.utc)
    serving_ctrl.champion_latency_ms = latency_ms

    challenger = _get_latest_challenger_entry(db, project_id)
    shadow_ran = False
    shadow_error = None
    shadow_latency_ms = None

    if (
        serving_ctrl.shadow_enabled
        and challenger is not None
        and challenger.model_path
        and os.path.isdir(challenger.model_path)
        and random.random() < (max(0, min(100, int(serving_ctrl.shadow_percentage))) / 100.0)
    ):
        shadow_ran = True
        serving_ctrl.shadow_request_count = int(serving_ctrl.shadow_request_count or 0) + 1
        try:
            _, shadow_latency_ms = _timed_recommend(challenger.model_path, request)
            serving_ctrl.challenger_latency_ms = shadow_latency_ms
        except Exception as e:
            shadow_error = str(e)
            serving_ctrl.shadow_error_count = int(serving_ctrl.shadow_error_count or 0) + 1

    db.commit()

    if serving_ctrl.latency_warn_ms and latency_ms > float(serving_ctrl.latency_warn_ms):
        print(
            f"[serving] Latency warning for project {project_id}: champion={latency_ms}ms "
            f"threshold={serving_ctrl.latency_warn_ms}ms"
        )

    return {
        "model_type": db_project.model_type,
        "recommendations": found,
        "serving": {
            "champion_version": champion.version if champion else None,
            "champion_latency_ms": latency_ms,
            "shadow_enabled": bool(serving_ctrl.shadow_enabled),
            "shadow_ran": shadow_ran,
            "shadow_version": challenger.version if (shadow_ran and challenger) else None,
            "shadow_latency_ms": shadow_latency_ms,
            "shadow_error": shadow_error,
        },
    }


def _answer_for_domain(
    background_tasks: BackgroundTasks, db: Session, current_user_id: int, domain: str, project_id: int, req: AgentRequest
) -> Dict[str, Any]:
    """One domain's answer. Columns its project does not have are left out: a request can span several domains."""
    _, model = _ready_model(project_id, current_user_id, db)
    unknown = model.unknown_filters(req.context)
    answer = _predict_project(
        db=db,
        current_user_id=current_user_id,
        project_id=project_id,
        request={
            "wanted": {name: value for name, value in req.context.items() if name not in unknown},
            "item_title": req.item_title,
            "n": req.n,
        },
    )
    _queue_recommendation_event(
        background_tasks,
        api_route="/agent/v1/recommend",
        project_id=project_id,
        user_id=None,
        recommendations=answer["recommendations"],
        metadata={"domain_slug": domain, "correlation_id": req.correlation_id},
    )
    return {"domain_slug": domain, "project_id": project_id, **answer}


def _answer_for_domains(
    background_tasks: BackgroundTasks,
    db: Session,
    current_user_id: int,
    domains: List[str],
    req: AgentRequest,
    project_ids: Optional[Dict[str, int]] = None,
) -> Dict[str, Any]:
    domains = domains or _domains_for_context(req.context)
    if not domains:
        raise HTTPException(status_code=400, detail="Could not tell which domain this is about. Name one.")
    project_ids = {**_pick_projects_for_domains(db=db, current_user_id=current_user_id, domains=domains), **(project_ids or {})}
    if not any(domain in project_ids for domain in domains):
        raise HTTPException(status_code=404, detail=f"There is no trained model yet for: {', '.join(domains)}.")
    results = [
        _answer_for_domain(background_tasks, db, current_user_id, domain, project_ids[domain], req)
        for domain in domains
        if domain in project_ids
    ]
    return {"correlation_id": req.correlation_id, "results": results}


@app.post("/agent/v1/domain/{domain_slug}/recommend")
def agent_domain_recommend(
    domain_slug: str,
    req: AgentDomainRecommendRequest,
    background_tasks: BackgroundTasks,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Recommendations for a domain from one particular project."""
    return _answer_for_domain(background_tasks, db, current_user_id, domain_slug, req.project_id, req)


@app.post("/agent/v1/orchestrate")
def agent_orchestrate(
    req: AgentOrchestrateRequest,
    background_tasks: BackgroundTasks,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Recommendations for several domains at once."""
    return _answer_for_domains(background_tasks, db, current_user_id, req.domains, req, req.project_id_map)


@app.post("/agent/v1/recommend")
def agent_single_recommend(
    req: AgentSingleRecommendRequest,
    background_tasks: BackgroundTasks,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Recommendations for one domain. The best trained project is picked, so callers need no project id."""
    domains = [req.target_domain] if req.target_domain else []
    return _answer_for_domains(background_tasks, db, current_user_id, domains, req)


@app.get("/agent/v1/presets")
def agent_list_presets():
    """List bundled agent datasets (CSV files under backend/agent_datasets/)."""
    files = {domain: {"content_csv": f"{domain}_content.csv", "interaction_csv": f"{domain}_interactions.csv"} for domain in AGENT_PRESETS}
    return {
        "presets": [
            {
                "preset": domain,
                "domain_slug": domain,
                "description": preset["description"],
                **files[domain],
                "available": all(os.path.isfile(os.path.join(AGENT_DATASETS_DIR, name)) for name in files[domain].values()),
            }
            for domain, preset in AGENT_PRESETS.items()
        ]
    }


@app.get("/agent/v1/context-options", response_model=schemas.AgentContextOptionsResponse)
def agent_context_options_by_domain(
    domain_slug: str,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """The same as /project/{id}/context-options, for the project that answers for this domain."""
    picked = _pick_projects_for_domains(db=db, current_user_id=current_user_id, domains=[domain_slug])
    if domain_slug not in picked:
        raise HTTPException(status_code=404, detail=f"There is no trained model yet for: {domain_slug}.")
    project_id = picked[domain_slug]
    options = get_project_context_options(project_id=project_id, current_user_id=current_user_id, db=db)
    return schemas.AgentContextOptionsResponse(project_id=project_id, domain_slug=domain_slug, **options.model_dump())


LOGISTICS_DOMAINS = ("logistics_carriers", "logistics_lanes", "logistics_warehouses")


def _timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")


def _get_preset(domain_slug: str) -> Dict[str, str]:
    preset = AGENT_PRESETS.get(domain_slug)
    if not preset:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown domain: {domain_slug}. Use one of: {', '.join(AGENT_PRESETS)}.",
        )
    return preset


def _bundled_csv(filename: str) -> UploadFile:
    """Open a CSV from backend/agent_datasets/ as if it had been uploaded."""
    path = os.path.join(AGENT_DATASETS_DIR, filename)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail=f"Dataset file missing on server: {filename}")
    with open(path, "rb") as f:
        return UploadFile(filename=_BUNDLED + filename, file=io.BytesIO(f.read()))


async def _train_domain(
    *,
    background_tasks: BackgroundTasks,
    current_user_id: int,
    db: Session,
    domain_slug: str,
    project_name: str,
    content_file: Optional[UploadFile] = None,
    interaction_file: Optional[UploadFile] = None,
) -> models.RecommenderProject:
    """
    Train a domain model: hybrid with ratings, else parameter-driven. Without files it uses the bundled ones.
    Every column besides the ids and the recommended one becomes a filter.
    """
    target = _get_preset(domain_slug)["target"]
    if not content_file:
        content_file, interaction_file = (_bundled_csv(f"{domain_slug}_{kind}.csv") for kind in ("content", "interactions"))
    return await _create_project_from_uploads(
        background_tasks=background_tasks,
        current_user_id=current_user_id,
        db=db,
        project_name=project_name,
        model_type=models.ModelType.HYBRID if interaction_file else models.ModelType.PARAMETER_DRIVEN,
        content_file=content_file,
        content_schema_json=json.dumps({"item_id": "item_id", "item_title": target, "target_column": target}),
        interaction_file=interaction_file,
        interaction_schema_json=json.dumps({"user_id": "user_id", "item_id": "item_id", "rating": "rating"}),
    )


@app.post("/agent/v1/train-preset", response_model=schemas.RecommenderProject)
async def agent_train_preset(
    background_tasks: BackgroundTasks,
    preset: str = Form(...),
    project_name: str = Form(""),
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Train a hybrid model for one domain from the bundled CSVs in backend/agent_datasets/."""
    return await _train_domain(
        background_tasks=background_tasks,
        current_user_id=current_user_id,
        db=db,
        domain_slug=preset,
        project_name=project_name.strip() or f"{preset}_{_timestamp()}",
    )


@app.post("/agent/v1/train-upload", response_model=schemas.RecommenderProject)
async def agent_train_upload(
    background_tasks: BackgroundTasks,
    domain: str = Form(...),
    project_name: str = Form(""),
    content_file: UploadFile = File(...),
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Train one domain from an uploaded content CSV that has the bundled dataset's id and target columns."""
    return await _train_domain(
        background_tasks=background_tasks,
        current_user_id=current_user_id,
        db=db,
        domain_slug=domain,
        project_name=project_name.strip() or f"{domain}_{_timestamp()}",
        content_file=content_file,
    )


@app.post("/agent/v1/train-logistics-all")
async def agent_train_logistics_all(
    background_tasks: BackgroundTasks,
    project_name_prefix: str = Form("logistics"),
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Train all 3 logistics hybrid recommenders (carriers + lanes + warehouses) from the bundled CSVs."""
    ts = _timestamp()
    created: List[Dict[str, Any]] = []
    for domain_slug in LOGISTICS_DOMAINS:
        db_project = await _train_domain(
            background_tasks=background_tasks,
            current_user_id=current_user_id,
            db=db,
            domain_slug=domain_slug,
            project_name=f"{project_name_prefix}_{domain_slug}_{ts}",
        )
        created.append({"id": db_project.id, "domain_slug": domain_slug, "status": db_project.status})
    return {"created": created, "bundle": "logistics_all"}


@app.post("/agent/v1/train-logistics-upload")
async def agent_train_logistics_upload(
    background_tasks: BackgroundTasks,
    project_name_prefix: str = Form("logistics"),
    carriers_content_file: UploadFile = File(...),
    carriers_interactions_file: UploadFile = File(...),
    lanes_content_file: UploadFile = File(...),
    lanes_interactions_file: UploadFile = File(...),
    warehouses_content_file: UploadFile = File(...),
    warehouses_interactions_file: UploadFile = File(...),
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """
    Train all 3 logistics hybrid recommenders from user-uploaded CSVs. They need the bundled datasets'
    id, target and rating columns; every other column becomes a filter.
    """
    ts = _timestamp()
    uploads = (
        ("logistics_carriers", carriers_content_file, carriers_interactions_file),
        ("logistics_lanes", lanes_content_file, lanes_interactions_file),
        ("logistics_warehouses", warehouses_content_file, warehouses_interactions_file),
    )
    created: List[Dict[str, Any]] = []
    for domain_slug, content_file, interaction_file in uploads:
        db_project = await _train_domain(
            background_tasks=background_tasks,
            current_user_id=current_user_id,
            db=db,
            domain_slug=domain_slug,
            project_name=f"{project_name_prefix}_{domain_slug}_{ts}",
            content_file=content_file,
            interaction_file=interaction_file,
        )
        created.append({"id": db_project.id, "domain_slug": domain_slug, "status": db_project.status})
    return {"created": created, "bundle": "logistics_upload"}


# =============================================================================
# Kafka Events Stream (ring-buffer read-only)
# =============================================================================

@app.get("/kafka/events")
def get_kafka_events(
    limit: int = 50,
    current_user_id: int = Depends(get_current_user_id),
):
    """Return the last N events captured in the in-memory ring buffer."""
    events = get_recent_events(limit=min(int(limit), 100))
    return {"events": events, "total": len(events)}


# =============================================================================
# Experimentation Service Routes
# =============================================================================

class ExperimentVariant(BaseModel):
    id: str
    label: str
    weight: int  # must be 0–100; all variants must sum to 100


class CreateExperimentRequest(BaseModel):
    name: str
    description: Optional[str] = None
    project_id: Optional[int] = None
    variants: List[ExperimentVariant]
    goal_metric: Optional[str] = None


class AssignVariantRequest(BaseModel):
    bucket_key: str  # user_id or session_id


class RecordEventRequest(BaseModel):
    assignment_id: int
    event_type: str  # impression | click | conversion | custom
    value: Optional[float] = None
    meta: Dict[str, Any] = {}


class ConcludeExperimentRequest(BaseModel):
    winner_variant: Optional[str] = None


def _serialize_experiment(exp: models.ExperimentDefinition) -> Dict[str, Any]:
    return {
        "id": exp.id,
        "name": exp.name,
        "description": exp.description,
        "project_id": exp.project_id,
        "variants": json.loads(exp.variants_json or "[]"),
        "traffic_split": json.loads(exp.traffic_split_json or "{}"),
        "goal_metric": exp.goal_metric,
        "status": exp.status,
        "winner_variant": exp.winner_variant,
        "created_at": exp.created_at.isoformat() if exp.created_at else None,
        "started_at": exp.started_at.isoformat() if exp.started_at else None,
        "concluded_at": exp.concluded_at.isoformat() if exp.concluded_at else None,
    }


@app.post("/experiments")
def create_experiment(
    req: CreateExperimentRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Create a new A/B experiment definition."""
    variants = [{"id": v.id, "label": v.label, "weight": v.weight} for v in req.variants]
    traffic_split = {v.id: v.weight for v in req.variants}
    exp = exp_svc.create_experiment(
        db=db,
        owner_id=current_user_id,
        project_id=req.project_id,
        name=req.name,
        description=req.description,
        variants=variants,
        traffic_split=traffic_split,
        goal_metric=req.goal_metric,
    )
    return _serialize_experiment(exp)


@app.get("/experiments")
def list_experiments(
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """List all experiments owned by (or accessible to) the current user."""
    if current_user_id == -1:
        raise HTTPException(status_code=401, detail="Internal key cannot list experiments.")
    exps = exp_svc.list_experiments(db=db, owner_id=current_user_id)
    return [_serialize_experiment(e) for e in exps]


@app.get("/experiments/{experiment_id}")
def get_experiment(
    experiment_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Get experiment definition."""
    exp = exp_svc.get_experiment(db, experiment_id, current_user_id)
    return _serialize_experiment(exp)


@app.post("/experiments/{experiment_id}/start")
def start_experiment(
    experiment_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Transition experiment from draft → running."""
    exp = exp_svc.start_experiment(db=db, experiment_id=experiment_id, owner_id=current_user_id)
    return _serialize_experiment(exp)


@app.post("/experiments/{experiment_id}/assign")
def assign_experiment_variant(
    experiment_id: int,
    req: AssignVariantRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """
    Deterministically assign a variant to bucket_key.
    Idempotent: same bucket_key always returns the same variant.
    """
    variant, assignment_id = exp_svc.assign_variant(
        db=db,
        experiment_id=experiment_id,
        bucket_key=req.bucket_key,
        owner_id=current_user_id,
    )
    return {"variant": variant, "assignment_id": assignment_id, "bucket_key": req.bucket_key}


@app.post("/experiments/{experiment_id}/event")
def record_experiment_event(
    experiment_id: int,
    req: RecordEventRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Record an outcome event (impression/click/conversion) for an assignment."""
    # Verify assignment belongs to this experiment
    assignment = db.query(models.ExperimentAssignment).filter(
        models.ExperimentAssignment.id == req.assignment_id,
        models.ExperimentAssignment.experiment_id == experiment_id,
    ).first()
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found for this experiment.")
    ev = exp_svc.record_event(
        db=db,
        assignment_id=req.assignment_id,
        event_type=req.event_type,
        value=req.value,
        meta=req.meta,
    )
    return {"event_id": ev.id, "event_type": ev.event_type, "assignment_id": ev.assignment_id}


@app.get("/experiments/{experiment_id}/results")
def get_experiment_results(
    experiment_id: int,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Aggregated per-variant stats: impressions, clicks, conversions, CTR, CVR, lift."""
    return exp_svc.get_experiment_results(db=db, experiment_id=experiment_id, owner_id=current_user_id)


@app.post("/experiments/{experiment_id}/conclude")
def conclude_experiment(
    experiment_id: int,
    req: ConcludeExperimentRequest,
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """Close the experiment, optionally recording a winner."""
    exp = exp_svc.conclude_experiment(
        db=db,
        experiment_id=experiment_id,
        owner_id=current_user_id,
        winner_variant=req.winner_variant,
    )
    return _serialize_experiment(exp)


# =============================================================================
# System Operational Metrics Endpoint
# =============================================================================

@app.get("/system/metrics")
def system_operational_metrics(
    current_user_id: int = Depends(get_current_user_id),
    db: Session = Depends(database.get_db),
):
    """
    Unified operational metrics for the admin dashboard:
    - project counts and status breakdown
    - model registry summary
    - serving controls summary
    - kafka status
    - experiment counts
    """
    # Projects
    all_projects = db.query(models.RecommenderProject).filter(
        or_(
            models.RecommenderProject.owner_id == current_user_id,
            models.RecommenderProject.owner_id.is_(None),
            models.RecommenderProject.owner_id == 0,
        ) if current_user_id != -1 else True
    ).all()

    status_counts: Dict[str, int] = {}
    for p in all_projects:
        s = str(p.status)
        status_counts[s] = status_counts.get(s, 0) + 1

    # Model registry (active versions of the projects above)
    active_versions = db.query(models.ModelRegistryEntry).filter(
        models.ModelRegistryEntry.project_id.in_([p.id for p in all_projects]),
        models.ModelRegistryEntry.retired_at.is_(None),
    )
    champion_count = active_versions.filter(
        models.ModelRegistryEntry.role == models.ModelRegistryRole.CHAMPION.value
    ).count()
    challenger_count = active_versions.filter(
        models.ModelRegistryEntry.role == models.ModelRegistryRole.CHALLENGER.value
    ).count()

    # Experiments
    exp_counts: Dict[str, int] = {}
    if current_user_id != -1:
        exps = exp_svc.list_experiments(db=db, owner_id=current_user_id)
        for e in exps:
            s = str(e.status)
            exp_counts[s] = exp_counts.get(s, 0) + 1

    # Kafka
    kafka = get_kafka_status()

    return {
        "projects": {
            "total": len(all_projects),
            "by_status": status_counts,
        },
        "model_registry": {
            "champions": champion_count,
            "challengers": challenger_count,
        },
        "experiments": {
            "total": sum(exp_counts.values()),
            "by_status": exp_counts,
        },
        "kafka": {
            "enabled": kafka.get("enabled"),
            "producer_initialized": kafka.get("producer_initialized"),
            "circuit_breaker_open": kafka.get("circuit_breaker_open"),
            "total_success": kafka.get("total_success"),
            "total_failures": kafka.get("total_failures"),
            "last_success_at": kafka.get("last_success_at"),
            "last_error": kafka.get("last_error"),
        },
    }
