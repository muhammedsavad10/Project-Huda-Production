"""Quran ETL indexer class for Huda.

Implements extracting, transforming, and chunking Quran verses into a unified database and vector structure.
"""

import json
from typing import Any, List, Union
from pydantic import BaseModel, RootModel

from models.database_models import QuranVerse
from ingestion.base import BaseKnowledgeIndexer, IngestionChunk


class QuranVerseInputSchema(BaseModel):
    """Pydantic schema representing the raw input format for a Quran verse."""

    surah_id: int
    ayah_id: int
    text_ar: str
    text_en: str


# Standard list wrapper for input validation
QuranVerseInputListSchema = RootModel[List[QuranVerseInputSchema]]


class QuranIndexer(BaseKnowledgeIndexer):
    """ETL Pipeline for indexing the Noble Quran."""

    async def extract(self, file_path: str) -> Any:
        """Loads the raw Quran JSON data.

        Args:
            file_path: Path to the Quran JSON file.

        Returns:
            Any: Parsed JSON data (usually a list of verses or surah-grouped structure).
        """
        # Read file in a non-blocking execution block if necessary, but simple open is fine
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)

    async def transform_and_chunk(self, raw_data: Any) -> List[IngestionChunk]:
        """Transforms raw Quran data into unified IngestionChunks.

        Supports both a flat list of verses or a nested surah-group structure.

        Args:
            raw_data: Parsed Quran data.

        Returns:
            List[IngestionChunk]: Validated ingestion chunks.
        """
        parsed_verses: List[QuranVerseInputSchema] = []

        if isinstance(raw_data, list):
            # Flat list format
            parsed_verses = QuranVerseInputListSchema.model_validate(raw_data).root
        elif isinstance(raw_data, dict):
            # Check for surah-nested format: {"surahs": [{"id": 1, "verses": [...]}]}
            if "surahs" in raw_data:
                for surah in raw_data["surahs"]:
                    surah_id = surah.get("id") or surah.get("surah_id")
                    for verse in surah.get("verses", []):
                        parsed_verses.append(
                            QuranVerseInputSchema(
                                surah_id=int(surah_id),
                                ayah_id=int(verse.get("id") or verse.get("ayah_id")),
                                text_ar=verse["text_ar"],
                                text_en=verse["text_en"],
                            )
                        )
            elif "verses" in raw_data:
                parsed_verses = QuranVerseInputListSchema.model_validate(raw_data["verses"]).root
            else:
                raise ValueError("Unsupported JSON dict format for Quran. Must contain 'surahs' or 'verses' key.")
        else:
            raise TypeError("Raw data must be either a JSON list or a JSON dictionary.")

        ingestion_chunks: List[IngestionChunk] = []

        for verse in parsed_verses:
            verse_id = f"{verse.surah_id}:{verse.ayah_id}"
            
            # 1. Create the SQLAlchemy QuranVerse model instance
            model_obj = QuranVerse(
                id=verse_id,
                surah_id=verse.surah_id,
                ayah_id=verse.ayah_id,
                text_ar=verse.text_ar,
                text_en=verse.text_en,
            )

            # 2. Define the text to embed: using English translation for MVP semantic search
            text_to_embed = verse.text_en

            # 3. Formulate the specific Qdrant payload
            qdrant_payload = {
                "verse_id": verse_id,
                "surah_id": verse.surah_id,
                "ayah_id": verse.ayah_id,
            }

            # 4. Define unique point ID seed for deterministic Qdrant ID generation
            point_id_str = f"quran:{verse_id}"

            chunk = IngestionChunk(
                model_obj=model_obj,
                text_to_embed=text_to_embed,
                qdrant_payload=qdrant_payload,
                point_id_str=point_id_str,
            )
            ingestion_chunks.append(chunk)

        return ingestion_chunks
