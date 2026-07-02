"""SQLAlchemy database models for the Huda platform.

Defines the core relational schemas for KnowledgeSource, QuranVerse,
and TafsirEntry using modern SQLAlchemy 2.0 declarative mappings.
"""

import enum
import uuid
from typing import List

from sqlalchemy import ForeignKey, Integer, String, Text, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.database import Base


class KnowledgeDomain(str, enum.Enum):
    """Enumeration of knowledge domains supported by the platform."""

    QURAN = "QURAN"
    TAFSIR = "TAFSIR"
    HADITH = "HADITH"  # Included to demonstrate architectural modularity


class KnowledgeSource(Base):
    """Represents a specific corpus source.

    Examples: 'Tafsir As-Sa'di', 'Malayalam Tafsir (Parappoor)'.
    """

    __tablename__ = "knowledge_sources"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    title: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    domain: Mapped[KnowledgeDomain] = mapped_column(
        SQLEnum(KnowledgeDomain),
        nullable=False,
    )
    language: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )

    # One-to-many relationship: A knowledge source can have many tafsir entries
    tafsir_entries: Mapped[List["TafsirEntry"]] = relationship(
        "TafsirEntry",
        back_populates="source",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return (
            f"<KnowledgeSource(id={self.id}, title='{self.title}', "
            f"domain={self.domain.name}, language='{self.language}')>"
        )


class QuranVerse(Base):
    """Represents a specific verse in the Noble Quran.

    Anchors both Arabic text and basic English translation.
    """

    __tablename__ = "quran_verses"

    id: Mapped[str] = mapped_column(
        String(20),
        primary_key=True,
    )
    surah_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )
    ayah_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )
    text_ar: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    text_en: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    # One-to-many relationship: A verse can have many associated tafsir entries
    tafsir_entries: Mapped[List["TafsirEntry"]] = relationship(
        "TafsirEntry",
        back_populates="verse",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return f"<QuranVerse(id='{self.id}', surah={self.surah_id}, ayah={self.ayah_id})>"


class TafsirEntry(Base):
    """Represents a commentary (tafsir) passage for a specific verse.

    Relies on KnowledgeSource as its authority context.
    """

    __tablename__ = "tafsir_entries"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("knowledge_sources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    verse_id: Mapped[str] = mapped_column(
        String(20),
        ForeignKey("quran_verses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    language: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
    )

    # Bidirectional relationships
    source: Mapped["KnowledgeSource"] = relationship(
        "KnowledgeSource",
        back_populates="tafsir_entries",
    )
    verse: Mapped["QuranVerse"] = relationship(
        "QuranVerse",
        back_populates="tafsir_entries",
    )

    def __repr__(self) -> str:
        return (
            f"<TafsirEntry(id={self.id}, source_id={self.source_id}, "
            f"verse_id='{self.verse_id}', language='{self.language}')>"
        )
