"""Main entry point for the Huda API service.

Configures application server startup/shutdown hooks, global state model loading,
CORS permissions, and mounts endpoints.
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sentence_transformers import SentenceTransformer
from qdrant_client import AsyncQdrantClient

from core.config import settings
from api.v1.chat import router as chat_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """App lifespan context manager to handle startup model pre-loading and connection setup.

    Guarantees ML models are loaded into VRAM/RAM only once on startup.
    """
    print("[STARTUP] Initializing Huda API service...")

    # Load SentenceTransformer model once on startup
    print(f"[STARTUP] Loading SentenceTransformer embedding model '{settings.EMBEDDING_MODEL_NAME}' into memory...")
    embedding_model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
    
    # Initialize AsyncQdrantClient
    print(f"[STARTUP] Initializing AsyncQdrantClient on {settings.QDRANT_HOST}:{settings.QDRANT_PORT}...")
    qdrant_client = AsyncQdrantClient(
        host=settings.QDRANT_HOST,
        port=settings.QDRANT_PORT,
        api_key=settings.QDRANT_API_KEY,
        url=settings.QDRANT_URL,
    )

    # Attach loaded models to the application global state
    app.state.embedding_model = embedding_model
    app.state.qdrant_client = qdrant_client

    print("[STARTUP] Lifespan setup complete. Ready to serve requests.")
    yield

    # Clean up client connections on shutdown
    print("[SHUTDOWN] Closing server resources...")
    await qdrant_client.close()
    print("[SHUTDOWN] Cleaned up Qdrant client connections. Server closed.")


# Initialize FastAPI app with lifespan manager
app = FastAPI(
    title="Huda API",
    description="Modular Agentic AI + RAG Islamic Knowledge Platform MVP",
    version="1.0.0",
    lifespan=lifespan,
)

# Configure CORS Middleware
# Allows a future React/Next.js/Vite frontend (commonly on ports 3000, 5173, etc.) to query the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict to trusted domains in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include the Chat V1 router
app.include_router(chat_router, prefix="/api/v1")


@app.get("/")
async def root_health_check() -> dict:
    """Service health check endpoint.

    Returns:
        dict: Health check indicator.
    """
    return {
        "status": "healthy",
        "service": "Huda API",
        "version": "1.0.0",
    }
