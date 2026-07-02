"""Intent classification agent powered by Groq API.

Analyzes raw queries, categorizes their intent, and extracts structured parameters.
"""

import json
from typing import Any, Dict

from groq import AsyncGroq
from core.config import settings
from agents.schemas import IntentExtraction, QueryIntent


class IntentClassifier:
    """Classifies user queries into specific knowledge platform intents using Groq API."""

    def __init__(self, api_key: str = settings.GROQ_API_KEY) -> None:
        """Initializes the Async Groq client.

        Args:
            api_key: The Groq API key.
        """
        # If API key is empty, the client will fall back to environment variables or raise an error on call
        self.client = AsyncGroq(api_key=api_key or "mock-key-for-testing")
        self.model = settings.GROQ_MODEL

    def _get_system_prompt(self) -> str:
        """Generates a system prompt dynamically containing the Pydantic JSON schema structure.

        Returns:
            str: System prompt text.
        """
        schema_json = json.dumps(IntentExtraction.model_json_schema(), indent=2)
        return f"""You are the intent classification and parameter extraction agent for Huda, a modular Islamic Knowledge Platform.
Your task is to analyze the user's input query and classify it into one of the designated intents, and extract parameters if applicable.

You MUST respond with a valid JSON object matching the JSON Schema provided below.
Do NOT include any markdown formatting wrappers (like ```json ... ```) or conversational filler; output raw JSON only.

Target JSON Schema:
{schema_json}

Classification Guidelines:
1. SPECIFIC_VERSE:
   - The user is asking for a specific verse or its commentary.
   - Examples: "Explain Surah 2 Ayah 255", "Ayatul Kursi", "2:255", "read Baqarah verse 5", "Malayalam tafsir of 1:1".
   - You MUST extract the 'surah_id' and 'ayah_id' as integers.
   - CRITICAL: Do NOT copy the numbers 2 or 255 from the examples. You must extract the exact Surah and Ayah numbers from the user's query. If the user does not explicitly state a number in their query, surah_id and ayah_id MUST be null (None).
2. EMOTIONAL_GUIDANCE:
   - The user is expressing a feeling, state of mind, or seeking spiritual comfort.
   - Examples: "I feel lonely", "how to deal with grief", "I am anxious", "feeling hopeless".
   - 'surah_id' and 'ayah_id' MUST be null.
3. TOPIC_SEARCH:
   - The user is asking about a general topic, command, or concept in Islam.
   - Examples: "What does the Quran say about charity?", "steps to perform wudu", "concept of mercy".
   - 'surah_id' and 'ayah_id' MUST be null.
4. GENERAL_KNOWLEDGE:
   - General questions about history, context, translations, or comparative religion.
   - 'surah_id' and 'ayah_id' MUST be null.

Query Optimization rules:
- Set 'search_query' to a rewritten, optimized search string in English representing key semantic elements of the query, suitable for vector DB semantic search.
- Set 'language_preference' to the language of the query ('ml' for Malayalam, 'ar' for Arabic, 'en' for English).
- Set 'num_results' to the requested number of verses/results if explicitly mentioned in the query (e.g. "top 20", "5 verses", "give me 15"). Default to 10 if not explicitly mentioned.
"""

    async def classify_query(self, user_text: str) -> IntentExtraction:
        """Invokes LLM to categorize the query intent and parse extraction parameters.

        Includes a fallback logic that catches JSON parsing, network, and API errors,
        returning a safe default TOPIC_SEARCH state.

        Args:
            user_text: Raw query text from the user.

        Returns:
            IntentExtraction: Validated classification parameters.
        """
        if not user_text or not user_text.strip():
            return IntentExtraction(
                intent=QueryIntent.TOPIC_SEARCH,
                search_query="",
                language_preference="en",
            )

        try:
            # Send completion request to Groq API
            response = await self.client.chat.completions.create(
                messages=[
                    {"role": "system", "content": self._get_system_prompt()},
                    {"role": "user", "content": user_text},
                ],
                model=self.model,
                response_format={"type": "json_object"},
                temperature=0.0,  # Zero temperature for deterministic classification
            )

            raw_content = response.choices[0].message.content
            if not raw_content:
                raise ValueError("Groq returned an empty response.")

            parsed_data = json.loads(raw_content.strip())
            return IntentExtraction.model_validate(parsed_data)

        except Exception as err:
            # Graceful Fallback Strategy for High Availability
            print(f"[WARN] IntentClassifier failed to parse/run: {err}. Falling back to default TOPIC_SEARCH.")
            # Build a fallback extraction
            return IntentExtraction(
                intent=QueryIntent.TOPIC_SEARCH,
                search_query=user_text,
                language_preference="en",
            )
