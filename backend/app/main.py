from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
import os

from app.core.config import settings
from app.db.session import engine, check_db_connection, Base
from app.api.router import api_router
# Import models so Base.metadata is fully aware of all tables
import app.models  # noqa: F401

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Auto-create tables on startup if database is available
    db_check = check_db_connection()
    if db_check.get("status") == "connected":
        try:
            Base.metadata.create_all(bind=engine)
            logger.info("Database tables verified/created successfully (dialect=%s).", db_check.get("dialect"))
        except Exception as e:
            logger.warning("Could not create database tables: %s", e)

        # Auto-rebuild ChromaDB vectors from PostgreSQL if running on ephemeral storage (e.g. free HF Spaces)
        # and ChromaDB is empty while candidates already exist in the database.
        if settings.ENVIRONMENT == "production":
            try:
                from app.db.session import SessionLocal
                from app.models.db_models import Candidate
                from app.services.vector_service import vector_service

                if vector_service.collection.count() == 0:
                    db = SessionLocal()
                    try:
                        cand_count = db.query(Candidate).count()
                        if cand_count > 0:
                            logger.info(
                                "ChromaDB is empty on startup with %s candidate(s) in DB; auto-reindexing vectors.",
                                cand_count,
                            )
                            res = vector_service.reindex_all_resumes(db)
                            logger.info("Startup auto-reindex complete: %s", res)
                    finally:
                        db.close()
            except Exception as e:
                logger.warning("Startup ChromaDB auto-reindex skipped: %s", e)
    else:
        logger.warning("Database connection status at startup: %s", db_check.get("error") or "disconnected")
    yield
    logger.info("Shutting down AI Resume Screening API.")


app = FastAPI(
    title="AI-Based Resume Screening & Job Matching API",
    version="1.0.0",
    description="Backend service for intelligent resume screening, parsing, debiased matching, and ATS integration.",
    lifespan=lifespan,
)

# Enable CORS using configured origins (set CORS_ORIGINS in production to your deployed Vercel URL)
allow_all_origins = "*" in settings.CORS_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if allow_all_origins else settings.CORS_ORIGINS,
    allow_credentials=not allow_all_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Include API endpoints under /api
app.include_router(api_router, prefix="/api")


# Mount custom OpenAPI generator so Swagger UI renders file upload button for multi-file arrays
def custom_openapi():
    if app.openapi_schema:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )

    # Ensure Swagger UI recognizes binary file arrays in multipart/form-data
    schemas = openapi_schema.get("components", {}).get("schemas", {})
    for schema_name, schema in schemas.items():
        if "properties" in schema:
            for prop_name, prop in schema["properties"].items():
                if prop.get("type") == "array" and "items" in prop:
                    # If it's a file array, Swagger UI needs format: binary
                    if prop["items"].get("contentMediaType") == "application/octet-stream" or prop["items"].get("type") == "string":
                        prop["items"]["type"] = "string"
                        prop["items"]["format"] = "binary"
                        prop["items"].pop("contentMediaType", None)

    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi


@app.get("/")
def read_root():
    return {
        "status": "online",
        "service": "AI Resume Screening & Job Matching API",
        "docs_url": "/docs",
        "jobs_endpoint": "/api/jobs",
    }


@app.get("/api/health")
def health_check():
    gemini_key_configured = bool(os.getenv("GEMINI_API_KEY"))
    db_info = check_db_connection()
    return {
        "status": "healthy" if db_info.get("status") == "connected" else "degraded",
        "service": settings.PROJECT_NAME,
        "database": db_info,
        "gemini_api_configured": gemini_key_configured,
        "supported_formats": ["pdf", "docx", "txt"],
        "version": "1.0.0",
    }
