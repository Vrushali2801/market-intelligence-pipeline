"""LLM router: all calls go to Groq (free). Llama 3.3 70B for all tasks."""

import os
import openai


class LLMRouter:
    """Routes LLM calls to Groq (free).

    Quality tasks use llama-3.3-70b-versatile. If that model hits its daily
    token limit, calls fall back to llama-3.1-8b-instant, which has a separate
    (larger) free-tier token budget — so the pipeline keeps working.
    """

    GROQ_BASE_URL = "https://api.groq.com/openai/v1"
    FAST_MODEL = "llama-3.3-70b-versatile"
    QUALITY_MODEL = "llama-3.3-70b-versatile"
    FALLBACK_MODEL = "llama-3.1-8b-instant"

    def __init__(self):
        # Create once per router instance — avoids rebuilding the HTTP connection pool per call
        self._groq = openai.OpenAI(
            api_key=os.environ["GROQ_API_KEY"],
            base_url=self.GROQ_BASE_URL,
        )

    def _create(self, model: str, messages: list[dict], **kwargs) -> tuple[str, str]:
        response = self._groq.chat.completions.create(
            model=model,
            messages=messages,
            **kwargs,
        )
        return response.choices[0].message.content, model

    def call_fast(self, messages: list[dict], **kwargs) -> tuple[str, str]:
        """Fast structured tasks: relevance scoring, classification."""
        try:
            return self._create(self.FAST_MODEL, messages, **kwargs)
        except openai.RateLimitError:
            return self._create(self.FALLBACK_MODEL, messages, **kwargs)

    def call_quality(self, messages: list[dict], **kwargs) -> tuple[str, str]:
        """Quality tasks: summarisation, trend cards, faithfulness."""
        try:
            return self._create(self.QUALITY_MODEL, messages, **kwargs)
        except openai.RateLimitError:
            return self._create(self.FALLBACK_MODEL, messages, **kwargs)
