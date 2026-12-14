"""FastAPI Application entrypoint for University Policy Assistant."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.database.sqlite_db import db
from app.api.health import router as health_router
from app.api.documents import router as documents_router
from app.api.chat import router as chat_router

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("university_policy_assistant")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle startup and shutdown hooks."""
    logger.info("Initializing University Policy Assistant Backend...")
    # Ensure directories
    settings.abs_document_storage_dir
    settings.abs_faiss_index_dir
    settings.abs_database_path
    # Initialize DB schema
    db.init_db()
    logger.info("Database and storage initialized successfully.")

    # Seed demo policies (digital text — fast). Reprocess failed scanned PDFs in background.
    try:
        from app.services.ocr_service import ocr_service
        ocr_service.refresh_availability()
        from app.services.seed_service import seed_sample_documents, reprocess_failed_documents
        seed_sample_documents()

        import threading

        def _bg_reprocess():
            try:
                reprocess_failed_documents()
            except Exception as bg_exc:
                logger.warning(f"Background reprocess failed: {bg_exc}")

        threading.Thread(target=_bg_reprocess, daemon=True, name="reprocess-failed-docs").start()
    except Exception as exc:
        logger.warning(f"Startup seed/reprocess skipped due to error: {exc}")

    yield
    logger.info("Shutting down University Policy Assistant Backend.")


app = FastAPI(
    title="University Policy Assistant API",
    description="Retrieval-Augmented Generation (RAG) backend for querying university policies.",
    version="1.0.0",
    lifespan=lifespan
)

# CORS configuration
origins = [
    settings.FRONTEND_ORIGIN,
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000"
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers under /api
app.include_router(health_router, prefix="/api")
app.include_router(documents_router, prefix="/api")
app.include_router(chat_router, prefix="/api")


@app.get("/")
def root():
    """Root status endpoint."""
    return {
        "name": "University Policy Assistant API",
        "status": "online",
        "documentation": "/docs",
        "health": "/api/health"
    }
