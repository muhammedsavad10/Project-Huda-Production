"""FastAPI Router for handling chat queries.

Exposes the /chat endpoint, directing incoming queries through the classification,
retrieval orchestrator, and synthesis agent workflow.
"""

from typing import Any, Dict, List
import json
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from core.database import get_db
from agents.intent_agent import IntentClassifier
from agents.orchestrator import RetrievalOrchestrator
from agents.synthesis_agent import SynthesisAgent

router = APIRouter()

# Instantiate lightweight agent wrappers
intent_classifier = IntentClassifier()
synthesis_agent = SynthesisAgent()


class ChatRequest(BaseModel):
    """Payload format for incoming chat requests."""

    query: str = Field(
        ...,
        description="The raw query string from the user."
    )
    language: str = Field(
        default="en",
        description="Optional preferred language code for the response sources (e.g. 'en', 'ml')."
    )


class VerseSource(BaseModel):
    """JSON format of a returned Quran verse reference."""

    id: str
    surah_id: int
    ayah_id: int
    text_ar: str
    text_en: str


class TafsirSource(BaseModel):
    """JSON format of a returned Tafsir commentary reference."""

    id: str
    text: str
    language: str
    source_title: str


class SourceItem(BaseModel):
    """A referenced source element containing a verse and its commentaries."""

    verse: VerseSource
    tafsirs: List[TafsirSource]


class ChatResponse(BaseModel):
    """The unified JSON output returned by the chat API."""

    answer: str = Field(
        ...,
        description="Synthesized, cited, and empathetic response from Huda."
    )
    intent_detected: str = Field(
        ...,
        description="The classified intent designation of the user's query."
    )
    sources: List[SourceItem] = Field(
        ...,
        description="The list of Quranic verses and Tafsir commentaries referenced in the response."
    )


# Dependency functions to resolve global lifespan models
def get_qdrant_client(request: Request) -> Any:
    """Retrieves the global AsyncQdrantClient from application state."""
    return request.app.state.qdrant_client


def get_embedding_model(request: Request) -> Any:
    """Retrieves the global sentence-transformer embedding model from application state."""
    return request.app.state.embedding_model


@router.post("/chat")
async def chat_endpoint(
    payload: ChatRequest,
    db_session=Depends(get_db),
    qdrant_client=Depends(get_qdrant_client),
    embedding_model=Depends(get_embedding_model),
) -> StreamingResponse:
    """Processes incoming chat requests through classification, retrieval, and streams response.

    Returns a Server-Sent Events (SSE) stream with metadata and text content chunks.
    """
    # 1. Intent Classification & Parameter Extraction
    extraction = await intent_classifier.classify_query(payload.query)

    # If the user explicitly requested a language preference, override the detected default
    if payload.language and payload.language != "en":
        extraction.language_preference = payload.language

    # 2. Document Retrieval Orchestration
    orchestrator = RetrievalOrchestrator(
        embedding_model=embedding_model,
        qdrant_client=qdrant_client,
        db_session=db_session,
    )
    retrieved_docs = await orchestrator.retrieve(extraction)

    # 3. Serialize SQLAlchemy ORM results to dictionary list schemas
    serialized_sources = []
    for doc in retrieved_docs:
        verse = doc["verse"]
        tafsirs = doc["tafsirs"]

        verse_src = VerseSource(
            id=verse.id,
            surah_id=verse.surah_id,
            ayah_id=verse.ayah_id,
            text_ar=verse.text_ar,
            text_en=verse.text_en,
        )

        tafsirs_src = []
        for tafsir in tafsirs:
            source_title = getattr(tafsir.source, "title", "Unknown Commentary")
            tafsirs_src.append(
                TafsirSource(
                    id=str(tafsir.id),
                    text=tafsir.text,
                    language=tafsir.language,
                    source_title=source_title,
                )
            )

        serialized_sources.append(
            SourceItem(
                verse=verse_src,
                tafsirs=tafsirs_src,
            )
        )

    # 4. Define async stream generator
    async def sse_generator():
        # First, yield the metadata containing intent and sources (serialized as dicts for safety)
        metadata_payload = {
            "type": "metadata",
            "intent": extraction.intent.name,
            "sources": [src.model_dump() for src in serialized_sources],
        }
        yield f"data: {json.dumps(metadata_payload)}\n\n"

        # Then, stream the synthesized response word-by-word
        try:
            async for token in synthesis_agent.generate_response(
                user_query=payload.query,
                intent=extraction.intent.name,
                retrieved_docs=retrieved_docs,
            ):
                text_payload = {
                    "type": "text",
                    "content": token,
                }
                yield f"data: {json.dumps(text_payload)}\n\n"
        except Exception as e:
            print(f"[ERROR] Error in SSE stream generation: {e}")
            error_payload = {
                "type": "text",
                "content": "\n[Internal Server Error during streaming]",
            }
            yield f"data: {json.dumps(error_payload)}\n\n"

    return StreamingResponse(sse_generator(), media_type="text/event-stream")
