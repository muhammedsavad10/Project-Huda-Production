"""Tafsir ETL indexer class for Huda.

Implements extracting, transforming, and chunking tafsir commentaries into a unified database and vector structure.
"""

import json
import uuid
from typing import Any, List, Optional
from pydantic import BaseModel, Field, RootModel

from models.database_models import TafsirEntry
from ingestion.base import BaseKnowledgeIndexer, IngestionChunk


class TafsirEntryInputSchema(BaseModel):
    """Pydantic schema representing the raw input format for a Tafsir entry."""

    verse_id: Optional[str] = Field(default=None, description="Verse ID in format 'Surah:Ayah'")
    surah_id: Optional[int] = Field(default=None, description="Surah number")
    ayah_id: Optional[int] = Field(default=None, description="Ayah number")
    text: str = Field(..., description="The commentary/explanation text")


TafsirEntryInputListSchema = RootModel[List[TafsirEntryInputSchema]]


class TafsirIndexer(BaseKnowledgeIndexer):
    """ETL Pipeline for indexing Tafsir (commentary) books."""

    def __init__(self, embedding_model: Any, source_id: uuid.UUID, language: str) -> None:
        """Initializes the Tafsir indexer with specific knowledge source metadata.

        Args:
            embedding_model: An initialized SentenceTransformer instance.
            source_id: UUID of the corresponding KnowledgeSource in PostgreSQL.
            language: ISO language code for this tafsir translation (e.g. 'en', 'ml').
        """
        super().__init__(embedding_model)
        self.source_id = source_id
        self.language = language

    async def extract(self, file_path: str) -> Any:
        """Loads the raw Tafsir JSON data.

        Args:
            file_path: Path to the Tafsir JSON file.

        Returns:
            Any: Parsed JSON data.
        """
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)

    async def transform_and_chunk(self, raw_data: Any) -> List[IngestionChunk]:
        """Transforms raw Tafsir data into unified IngestionChunks.

        Args:
            raw_data: Parsed Tafsir data list.

        Returns:
            List[IngestionChunk]: Validated ingestion chunks.
        """
        if not isinstance(raw_data, list):
            raise TypeError("Raw data must be a JSON list of commentary entries.")

        parsed_entries = TafsirEntryInputListSchema.model_validate(raw_data).root
        ingestion_chunks: List[IngestionChunk] = []

        for entry in parsed_entries:
            # Determine the verse ID format
            if entry.verse_id:
                verse_id = entry.verse_id.strip()
            elif entry.surah_id is not None and entry.ayah_id is not None:
                verse_id = f"{entry.surah_id}:{entry.ayah_id}"
            else:
                raise ValueError("Each Tafsir entry must specify either 'verse_id' or both 'surah_id' and 'ayah_id'.")

            # Validate format (basic check)
            if ":" not in verse_id:
                raise ValueError(f"Invalid verse_id format '{verse_id}'. Must be 'Surah:Ayah'.")

            entry_id = uuid.uuid4()

            # 1. Create the SQLAlchemy TafsirEntry model instance
            model_obj = TafsirEntry(
                id=entry_id,
                source_id=self.source_id,
                verse_id=verse_id,
                text=entry.text,
                language=self.language,
            )

            # 2. Define the text to embed: commentary text is used for semantic matching
            text_to_embed = entry.text

            # 3. Formulate the specific Qdrant payload
            qdrant_payload = {
                "verse_id": verse_id,
                "source_id": str(self.source_id),
                "language": self.language,
            }

            # 4. Generate a unique, deterministic seed for the Qdrant point UUID.
            # We incorporate BOTH source_id and verse_id to prevent collisions
            # between different Tafsir books on the same verse.
            point_id_str = f"tafsir:{self.source_id}:{verse_id}"

            chunk = IngestionChunk(
                model_obj=model_obj,
                text_to_embed=text_to_embed,
                qdrant_payload=qdrant_payload,
                point_id_str=point_id_str,
            )
            ingestion_chunks.append(chunk)

        return ingestion_chunks
