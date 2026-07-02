"""Huda API Ingestion Pipeline package.

Exposes the base indexer, schemas, and specific implementations for indexing
Qur'an verses and Tafsir commentaries.
"""

from ingestion.base import BaseKnowledgeIndexer, IngestionChunk
from ingestion.quran_etl import QuranIndexer
from ingestion.tafsir_etl import TafsirIndexer

__all__ = [
    "BaseKnowledgeIndexer",
    "IngestionChunk",
    "QuranIndexer",
    "TafsirIndexer",
]
