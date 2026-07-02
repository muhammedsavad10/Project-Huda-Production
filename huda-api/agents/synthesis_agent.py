"""Synthesis agent for generating cited, empathetic answers from retrieved documents.

Leverages Groq API to formulate responses matching user intent while enforcing
strict zero-hallucination constraints.
"""

from typing import Any, AsyncGenerator, Dict, List
from groq import AsyncGroq
from core.config import settings


class SynthesisAgent:
    """Consolidates retrieved verses and commentary into a final cited user response."""

    def __init__(self, api_key: str = settings.GROQ_API_KEY) -> None:
        """Initializes the Async Groq client.

        Args:
            api_key: Groq API credentials.
        """
        self.client = AsyncGroq(api_key=api_key or "mock-key-for-testing")
        self.model = settings.GROQ_MODEL

    def _format_context(self, retrieved_docs: List[Dict[str, Any]]) -> str:
        """Serializes DB model verse and Tafsir inputs into clean plain-text context.

        Truncates the total context to ~6,000 words to respect LLM context windows.

        Args:
            retrieved_docs: List of dict results containing 'verse' and 'tafsirs'.

        Returns:
            str: Truncated context text.
        """
        lines = []
        for idx, doc in enumerate(retrieved_docs):
            verse = doc["verse"]
            tafsirs = doc["tafsirs"]

            # Safely fetch fields whether verse is an ORM object or a dictionary
            verse_id = getattr(verse, "id", None) or verse.get("id", "Unknown ID")
            surah_id = getattr(verse, "surah_id", None) or verse.get("surah_id", "?")
            ayah_id = getattr(verse, "ayah_id", None) or verse.get("ayah_id", "?")
            text_ar = getattr(verse, "text_ar", None) or verse.get("text_ar", "")
            text_en = getattr(verse, "text_en", None) or verse.get("text_en", "")

            lines.append(f"--- Document [{idx + 1}] ---")
            lines.append(f"Source: Qur'an {verse_id} (Surah {surah_id}, Ayah {ayah_id})")
            lines.append(f"Arabic Text: {text_ar}")
            lines.append(f"English Translation: {text_en}")

            for t_idx, tafsir in enumerate(tafsirs):
                t_text = getattr(tafsir, "text", None) or tafsir.get("text", "")
                t_lang = getattr(tafsir, "language", None) or tafsir.get("language", "en")
                t_title = "Commentary"
                
                # Check for source title if relationship is loaded
                source_obj = getattr(tafsir, "source", None)
                if source_obj:
                    t_title = getattr(source_obj, "title", "Commentary")

                lines.append(f"Tafsir Commentary ({t_title} - Language: {t_lang}): {t_text}")

            lines.append("")

        combined_text = "\n".join(lines)

        # Truncate context to ~6,000 words to ensure it fits safely inside model limits
        words = combined_text.split()
        if len(words) > 6000:
            print(f"[WARN] Context size of {len(words)} words exceeds limit. Truncating to 6000 words.")
            combined_text = " ".join(words[:6000]) + "\n... [Context truncated for length] ..."

        return combined_text

    def _get_system_prompt(self, intent: str) -> str:
        """Determines appropriate persona and guidelines depending on intent context.

        Args:
            intent: Detected QueryIntent category.

        Returns:
            str: Detailed system guidelines.
        """
        # Tone adjustments
        if intent == "EMOTIONAL_GUIDANCE":
            tone_guidelines = (
                "Your tone must be warm, comforting, and deeply empathetic. Focus on spiritual "
                "reassurance and solace from the sources. Connect the citations to emotional well-being."
            )
        elif intent == "SPECIFIC_VERSE":
            tone_guidelines = (
                "Your tone must be academic, highly structured, objective, and detailed. Focus on "
                "linguistic precision, historical context, and formal classical interpretations of the verse."
            )
        else:
            # Default balanced tone for TOPIC_SEARCH or GENERAL_KNOWLEDGE
            tone_guidelines = (
                "Your tone must be clear, respectful, balanced, and informative. Synthesize the findings "
                "under logical headings."
            )

        return f"""You are a strict academic formatter for Huda, an Islamic Knowledge Platform.
Your sole task is to iterate through EVERY verse provided in the retrieved documents context and output them formatted strictly in the layout below.

CRITICAL TONE & FLUFF BAN GUIDELINES:
1. You are a strict academic formatter.
2. DO NOT output any conversational introductions (e.g. "Here are the verses on...", "Sure, I can help...").
3. DO NOT output any concluding remarks or summaries at the end of your response.
4. Your response MUST begin immediately with the first Markdown header of the first verse.

STRICT LAYOUT STRUCTURE RULES:
For every single verse present in the retrieved documents context, you must output exactly this structure:

### 📖 Surah [Name] [Surah:Ayah]
**[Insert exact Arabic text here]**

*[Insert exact Hilali & Muhsin Khan English translation here]*

---

STRICT CONTENT & COPY RULES:
1. You MUST completely ignore any Tafsir, commentary, or reflections provided in the retrieved context. Your sole job is to output the Arabic text and the English translation.
2. You must extract the Arabic text EXACTLY as it appears in the retrieved documents. Do not alter a single character, diacritic, or vowel mark.
3. You MUST put a double newline (\n\n) between headings, translation lines, paragraphs, and the horizontal rule (---).

ZERO-HALLUCINATION GUARDRAILS:
1. You are strictly FORBIDDEN from inventing Quranic verses or writing fictitious explanations.
2. Only answer using the facts and texts explicitly present in the provided retrieved documents.
3. If the retrieved documents context is completely empty, or if no Quranic verses are provided at all in the context, you MUST state exactly:
   "I currently do not have that specific verse or topic indexed in my verified database yet."
   Do not output anything else if this is the case.
4. Do not supplement your answer with outside knowledge if the retrieved documents are insufficient.
"""

    async def generate_response(
        self,
        user_query: str,
        intent: str,
        retrieved_docs: List[Dict[str, Any]],
    ) -> AsyncGenerator[str, None]:
        """Synthesizes the final answer using retrieved records, yielding text chunks in real-time.

        Args:
            user_query: The user's input search query.
            intent: Categorized QueryIntent.
            retrieved_docs: List of Quran verses and matching Tafsirs.

        Yields:
            str: Token chunks of the empirical, cited response text.
        """
        if not retrieved_docs:
            yield "I currently do not have that specific verse or topic indexed in my verified database yet."
            return

        context_str = self._format_context(retrieved_docs)
        system_prompt = self._get_system_prompt(intent)

        user_content = f"""User Query: "{user_query}"

Below are the verified source documents you must rely on:
{context_str}

Please generate your answer now. Remember to cite references and adhere strictly to the zero-hallucination rules.
"""

        try:
            response = await self.client.chat.completions.create(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content},
                ],
                model=self.model,
                temperature=0.2,  # Low temperature to restrict hallucinations
                stream=True,      # Enable SSE streaming
            )
            async for chunk in response:
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
        except Exception as err:
            print(f"[ERROR] SynthesisAgent failed to generate response: {err}")
            yield "\n[An internal error occurred during synthesis streaming. Please try again.]"
class_name = SynthesisAgent
