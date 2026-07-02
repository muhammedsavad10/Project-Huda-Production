"""Base class and schema definitions for the Huda ETL ingestion pipeline.

Provides abstract interface for extracting and transforming data, and a concrete
batching method to load relational databases and vector stores transactionally.
"""

import abc
import asyncio
import uuid
from typing import Any, Dict, List, TypeVar
from pydantic import BaseModel, Field

from sqlalchemy.ext.asyncio import AsyncSession
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import PointStruct


class IngestionChunk(BaseModel):
    """Pydantic model representing a unified chunk of knowledge ready for ingestion."""

    model_config = {"arbitrary_types_allowed": True}

    model_obj: Any = Field(
        ...,
        description="Instantiated SQLAlchemy ORM model object ready for database insertion."
    )
    text_to_embed: str = Field(
        ...,
        description="The clean text block used to generate vector embeddings."
    )
    qdrant_payload: Dict[str, Any] = Field(
        ...,
        description="Metadata dictionary to store alongside the vector in Qdrant."
    )
    point_id_str: str = Field(
        ...,
        description="A unique string seed (e.g., verse ID) used to generate a deterministic Qdrant point UUID."
    )


class BaseKnowledgeIndexer(abc.ABC):
    """Abstract base class for all knowledge ingestion pipelines.

    Ensures consistent transactional loading into PostgreSQL and Qdrant.
    """

    def __init__(self, embedding_model: Any) -> None:
        """Initializes the indexer with an embedding model instance.

        Args:
            embedding_model: An initialized SentenceTransformer or embedding model.
        """
        self.embedding_model = embedding_model

    @abc.abstractmethod
    async def extract(self, file_path: str) -> Any:
        """Reads raw data from the filesystem (e.g., JSON, CSV).

        Args:
            file_path: Absolute path to the source data file.

        Returns:
            Any: The loaded raw data.
        """
        pass

    @abc.abstractmethod
    async def transform_and_chunk(self, raw_data: Any) -> List[IngestionChunk]:
        """Parses and formats raw data into list of validated IngestionChunk objects.

        Args:
            raw_data: The output of the extract method.

        Returns:
            List[IngestionChunk]: The unified chunks.
        """
        pass

    async def embed_and_load(
        self,
        chunks: List[IngestionChunk],
        qdrant_client: AsyncQdrantClient,
        db_session: AsyncSession,
        collection_name: str,
        batch_size: int = 100,
    ) -> None:
        """Transactionally loads relational records into Postgres and vector records into Qdrant.

        Processes chunks in batches. Each batch is wrapped in a Postgres transaction block.
        If either Postgres flush or Qdrant upsert fails, the Postgres transaction for the
        current batch is rolled back and the process terminates.

        Args:
            chunks: List of unified IngestionChunk objects.
            qdrant_client: The active AsyncQdrantClient instance.
            db_session: The active SQLAlchemy AsyncSession instance.
            collection_name: The destination Qdrant collection name.
            batch_size: Number of records to load per batch.
        """
        total_chunks = len(chunks)
        print(f"Starting ingestion of {total_chunks} chunks into PostgreSQL & Qdrant collection '{collection_name}'...")

        for i in range(0, total_chunks, batch_size):
            batch = chunks[i : i + batch_size]
            print(f"Processing batch {i // batch_size + 1} (records {i} to {min(i + batch_size, total_chunks)})...")

            # We use an async transaction block to ensure atomic batch execution
            # Any exception inside the context manager automatically triggers a rollback.
            async with db_session.begin():
                # 1. Add ORM objects to PostgreSQL session
                for chunk in batch:
                    db_session.add(chunk.model_obj)

                # Flush session to trigger database-level validations (FK constraints, nulls, etc.)
                # without committing the transaction yet.
                await db_session.flush()

                # 2. Extract texts and generate vector embeddings asynchronously via threadpool
                texts_to_embed = [chunk.text_to_embed for chunk in batch]
                
                # SentenceTransformer encode is blocking CPU-bound; run in thread to avoid blocking event loop
                embeddings = await asyncio.to_thread(
                    self.embedding_model.encode,
                    texts_to_embed,
                    show_progress_bar=False,
                    convert_to_numpy=True,
                )

                # 3. Formulate Qdrant PointStructs with deterministic UUIDs
                qdrant_points = []
                for idx, chunk in enumerate(batch):
                    # Point ID must be a valid UUID. Generate deterministically from point_id_str
                    point_uuid = uuid.uuid5(uuid.NAMESPACE_DNS, chunk.point_id_str)
                    
                    point = PointStruct(
                        id=str(point_uuid),
                        vector=embeddings[idx].tolist(),
                        payload=chunk.qdrant_payload,
                    )
                    qdrant_points.append(point)

                # 4. Upsert vectors to Qdrant collection
                try:
                    await qdrant_client.upsert(
                        collection_name=collection_name,
                        points=qdrant_points,
                    )
                except Exception as qdrant_err:
                    print(f"Qdrant upsert failed: {qdrant_err}. Rolling back database transaction...")
                    raise qdrant_err

            # The postgres transaction commits automatically here upon leaving the 'async with db_session.begin()' context.
            print(f"Batch {i // batch_size + 1} successfully committed to PostgreSQL and upserted to Qdrant.")

        print("Ingestion pipeline successfully completed all batches.")
