from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.api.routes import router as api_router
from app.config import get_settings
from app.logging_config import configure_logging
from app.services.classifier import ModelUnavailableError  # ZeroShotRemarkClassifier disabled — import kept for re-enable
from app.services.heuristic_filter import HeuristicFilter
from app.services.local_llm_service import LocalLLMService
from app.services.rule_engine import RuleEngine
from app.services.semantic_scorer import SentenceTransformerScorer
from app.services.suggestion_service import SuggestionService
from app.services.typing_assist_service import TypingAssistService
from app.services.validation_service import ValidationService

settings = get_settings()
configure_logging(settings.log_level)
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.settings = settings
    app.state.rule_engine = RuleEngine()
    app.state.heuristic_filter = HeuristicFilter()
    # ── DeBERTa zero-shot classifier — DISABLED (not used in pipeline) ──────
    # To re-enable: uncomment the line below and restore the ZeroShotRemarkClassifier import above
    # app.state.classifier = ZeroShotRemarkClassifier(settings)
    class _DisabledClassifier:
        """Stub so health endpoint works without loading DeBERTa."""
        def status(self):
            return {"ready": False, "source": None, "message": "DeBERTa zero-shot classifier is disabled (not used in pipeline)."}
    app.state.classifier = _DisabledClassifier()
    app.state.semantic_scorer = SentenceTransformerScorer(settings)
    app.state.local_llm = LocalLLMService(settings)
    app.state.suggestion_service = SuggestionService(
        settings=settings,
        local_llm_service=app.state.local_llm,
    )
    app.state.validation_service = ValidationService(
        settings=settings,
        rule_engine=app.state.rule_engine,
        heuristic_filter=app.state.heuristic_filter,
        semantic_scorer=app.state.semantic_scorer,
        suggestion_service=app.state.suggestion_service,
    )
    app.state.typing_assist_service = TypingAssistService()
    logger.info("Starting %s version=%s environment=%s", settings.app_name, settings.app_version, settings.environment)
    logger.info("Semantic scorer status: %s", app.state.semantic_scorer.status()["message"])
    logger.info("Local LLM status: %s", app.state.local_llm.status()["message"])
    yield
    logger.info("Application shutdown complete")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "CRM remark validation service using a 3-tier pipeline: Rule Engine, "
        "Structural Heuristics, and Sentence-Transformer semantic scoring with GPT-4o suggestions."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-Request-ID"],
)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.include_router(api_router)


@app.middleware("http")
async def request_context_and_security_headers(request: Request, call_next):
    supplied_request_id = request.headers.get("X-Request-ID", "").strip()
    request_id = supplied_request_id[:100] if supplied_request_id else str(uuid.uuid4())
    request.state.request_id = request_id

    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
    return response


@app.exception_handler(ModelUnavailableError)
async def model_unavailable_handler(request: Request, exc: ModelUnavailableError):
    return JSONResponse(
        status_code=503,
        content={
            "error": "MODEL_UNAVAILABLE",
            "message": str(exc),
            "request_id": getattr(request.state, "request_id", None),
        },
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    logger.exception("Unhandled request failure request_id=%s", getattr(request.state, "request_id", None))
    return JSONResponse(
        status_code=500,
        content={
            "error": "INTERNAL_SERVER_ERROR",
            "message": "An unexpected server error occurred.",
            "request_id": getattr(request.state, "request_id", None),
        },
    )


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "app_name": settings.app_name,
            "app_version": settings.app_version,
            "max_remark_chars": settings.max_remark_chars,
        },
    )
