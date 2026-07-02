"""Orchestrator for routing search queries to Postgres lookups or Qdrant vector search.

Coordinates database sessions and Qdrant clients, performing parameter-based direct queries
or semantic search with fallback language filters.
"""

import asyncio
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from qdrant_client import AsyncQdrantClient

from models.database_models import QuranVerse, TafsirEntry
from agents.schemas import IntentExtraction, QueryIntent


class RetrievalOrchestrator:
    """Orchestrates RAG data retrieval using database lookups and semantic vector queries."""

    def __init__(
        self,
        embedding_model: Any,
        qdrant_client: AsyncQdrantClient,
        db_session: AsyncSession,
    ) -> None:
        """Initializes the orchestrator.

        Args:
            embedding_model: An initialized SentenceTransformer instance.
            qdrant_client: Active AsyncQdrantClient connection.
            db_session: Active SQLAlchemy AsyncSession.
        """
        self.embedding_model = embedding_model
        self.qdrant_client = qdrant_client
        self.db_session = db_session

    async def _get_verses_with_tafsir(
        self,
        verse_ids: List[str],
        preferred_lang: str,
    ) -> List[Dict[str, Any]]:
        """Eagerly retrieves Quran verses and their linked Tafsir entries in one transactional pass.

        Implements Language Routing: attempts to fetch Tafsir entries matching the preferred
        language, and falls back to English ('en') if a comment in the preferred language
        is missing for a specific verse.

        Args:
            verse_ids: List of string keys matching 'Surah:Ayah' (e.g. ['2:255']).
            preferred_lang: Target ISO language code (e.g. 'ml' for Malayalam).

        Returns:
            List[Dict[str, Any]]: List of dictionary results containing:
                - "verse": QuranVerse ORM model.
                - "tafsirs": List of TafsirEntry ORM models (preferred or fallback).
        """
        if not verse_ids:
            return []

        # 1. Retrieve the base QuranVerse records
        verse_stmt = select(QuranVerse).where(QuranVerse.id.in_(verse_ids))
        verse_result = await self.db_session.execute(verse_stmt)
        verses = list(verse_result.scalars().all())

        # 2. Retrieve the Tafsir entries in one query containing both preferred language and English (fallback)
        tafsir_languages = {preferred_lang, "en"}
        tafsir_stmt = select(TafsirEntry).options(selectinload(TafsirEntry.source)).where(
            TafsirEntry.verse_id.in_(verse_ids),
            TafsirEntry.language.in_(tafsir_languages),
        )
        tafsir_result = await self.db_session.execute(tafsir_stmt)
        tafsir_entries = list(tafsir_result.scalars().all())

        # Group retrieved tafsirs by verse ID for fast lookups
        tafsirs_by_verse: Dict[str, List[TafsirEntry]] = {}
        for entry in tafsir_entries:
            tafsirs_by_verse.setdefault(entry.verse_id, []).append(entry)

        retrieved_results = []
        for verse in verses:
            verse_tafsirs = tafsirs_by_verse.get(verse.id, [])

            # Filter tafsirs for the preferred language first
            filtered_tafsirs = [t for t in verse_tafsirs if t.language == preferred_lang]

            # Fallback logic: If no tafsir in preferred language and preferred language is not English, use English
            if not filtered_tafsirs and preferred_lang != "en":
                filtered_tafsirs = [t for t in verse_tafsirs if t.language == "en"]

            retrieved_results.append(
                {
                    "verse": verse,
                    "tafsirs": filtered_tafsirs,
                }
            )

        return retrieved_results

    async def retrieve(
        self,
        extraction: IntentExtraction,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        """Processes intent classifications and retrieves matching database structures.

        Routes 'SPECIFIC_VERSE' intents directly to PostgreSQL primary keys (skipping vector DB).
        Routes all semantic or general search intents to Qdrant before loading SQL contexts.

        Args:
            extraction: Structured parameters extracted from the user query.
            top_k: Number of search hits to retrieve from vector search.

        Returns:
            List[Dict[str, Any]]: Relational models and commentary texts for consumption.
        """
        # Route 1: Direct SQL Lookup (SPECIFIC_VERSE)
        if extraction.intent == QueryIntent.SPECIFIC_VERSE:
            if extraction.surah_id is not None:
                print(f"[INFO] Routing query to Postgres direct lookup: surah_id={extraction.surah_id}, ayah_id={extraction.ayah_id}")
                stmt = select(QuranVerse).where(QuranVerse.surah_id == extraction.surah_id)
                if extraction.ayah_id is not None:
                    stmt = stmt.where(QuranVerse.ayah_id == extraction.ayah_id)
                
                verse_result = await self.db_session.execute(stmt)
                verses = list(verse_result.scalars().all())
                
                if not verses:
                    print(f"[INFO] Direct SQL lookup returned 0 verses for surah_id={extraction.surah_id}, ayah_id={extraction.ayah_id}. Returning empty source list.")
                    return []
                
                verse_ids = [v.id for v in verses]
                return await self._get_verses_with_tafsir(verse_ids, extraction.language_preference)
            else:
                print("[WARN] SPECIFIC_VERSE intent missing Surah ID parameter. Falling back to semantic search.")

        # Route 2: Semantic Vector Search (EMOTIONAL_GUIDANCE, TOPIC_SEARCH, GENERAL_KNOWLEDGE fallbacks)
        search_query = extraction.search_query or ""
        print(f"[INFO] Routing query to Qdrant semantic search: '{search_query}'")

        # Encode search string in a separate worker thread to keep async loop responsive
        query_vector = await asyncio.to_thread(
            self.embedding_model.encode,
            search_query,
            show_progress_bar=False,
            convert_to_numpy=True,
        )

        # Enforce context window protection safeguard limit (max 20)
        safe_limit = min(extraction.num_results, 20) if hasattr(extraction, "num_results") else top_k
        print(f"[INFO] Executing semantic search with safe_limit={safe_limit}")

        # Execute semantic lookup in Qdrant Vector DB
        query_response = await self.qdrant_client.query_points(
            collection_name="quran_semantic",
            query=query_vector.tolist(),
            limit=safe_limit,
        )
        search_results = query_response.points

        # Extract verse IDs from Qdrant matches
        verse_ids = []
        for hit in search_results:
            if hit.payload and "verse_id" in hit.payload:
                verse_ids.append(hit.payload["verse_id"])

        if not verse_ids:
            return []

        # Retrieve SQL entities eager-loaded with proper commentaries
        db_results = await self._get_verses_with_tafsir(verse_ids, extraction.language_preference)

        # Qdrant returns hits sorted by search relevance.
        # Postgres `IN (...)` queries do not preserve this ranking, so we sort the results in memory.
        verse_rank_map = {vid: rank for rank, vid in enumerate(verse_ids)}
        db_results.sort(key=lambda r: verse_rank_map.get(r["verse"].id, 999))

        return db_results
