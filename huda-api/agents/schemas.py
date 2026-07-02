"""Pydantic schemas for intent classification and parameter extraction.

Defines schemas that validate structured output from the LLM classifier.
"""

import enum
from typing import Optional
from pydantic import BaseModel, Field


class QueryIntent(str, enum.Enum):
    """Supported query intents for classifying user questions."""

    SPECIFIC_VERSE = "SPECIFIC_VERSE"
    EMOTIONAL_GUIDANCE = "EMOTIONAL_GUIDANCE"
    TOPIC_SEARCH = "TOPIC_SEARCH"
    GENERAL_KNOWLEDGE = "GENERAL_KNOWLEDGE"


class IntentExtraction(BaseModel):
    """Structured parameters extracted from a user query by the IntentClassifier."""

    intent: QueryIntent = Field(
        ...,
        description="The classified search intent of the user query."
    )
    surah_id: Optional[int] = Field(
        default=None,
        description="The surah (chapter) number, extracted only if intent is SPECIFIC_VERSE. Must be an integer."
    )
    ayah_id: Optional[int] = Field(
        default=None,
        description="The ayah (verse) number, extracted only if intent is SPECIFIC_VERSE. Must be an integer."
    )
    search_query: str = Field(
        ...,
        description="A rewritten, optimized search string for the vector database semantic retrieval (e.g. key terms in English)."
    )
    language_preference: str = Field(
        default="en",
        description="Detected user language preference as an ISO 639-1 code (e.g., 'en', 'ar', 'ml')."
    )
    num_results: int = Field(
        default=10,
        description="The number of verses to retrieve, defaults to 10. If the user explicitly asks for a number of verses or search results (e.g., 'top 20', '15 verses'), extract that integer value."
    )
