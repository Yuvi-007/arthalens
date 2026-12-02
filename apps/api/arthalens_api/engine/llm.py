"""LLM back-ends. GeminiLLM is the real model; ExtractiveLLM is an offline stand-in that never
generates text: it quotes source sentences verbatim, so the full pipeline (validation,
guardrails, audit) can run and be tested without an API key."""

import json
import re
from typing import Any

_SOURCE = re.compile(r"^(C\d+): (.*)$", re.MULTILINE)
_QUESTION = re.compile(r"^QUESTION: (.*)$", re.MULTILINE)
_STOP = {
    "what",
    "is",
    "the",
    "of",
    "and",
    "was",
    "for",
    "how",
    "did",
    "does",
    "a",
    "an",
    "in",
    "on",
    "to",
    "its",
    "has",
    "have",
    "this",
    "that",
    "bank",
    "with",
}


class ExtractiveLLM:
    name = "extractive-stand-in"

    async def generate_json(
        self, system: str, prompt: str, schema: dict[str, Any]
    ) -> dict[str, Any]:
        if "math" in schema["properties"]:
            return {"math": []}
        question = _QUESTION.search(prompt)
        terms = (
            {w for w in re.findall(r"[a-z]{3,}", question.group(1).lower())} - _STOP
            if question
            else set()
        )
        best: list[tuple[int, str, str]] = []
        for source, text in _SOURCE.findall(prompt):
            for sentence in re.split(r"(?<=[.!?])\s+", text):
                # At least two question terms and a real sentence: one shared word (a slide title
                # like "REVENUE") is not evidence that the passage answers the question.
                score = len(terms & set(re.findall(r"[a-z]{3,}", sentence.lower())))
                if score >= 2 and len(sentence.split()) >= 4:
                    best.append((score, source, sentence.strip()))
        best.sort(key=lambda item: -item[0])
        return {"sentences": [{"text": s, "sources": [c]} for _, c, s in best[:2]]}


class GeminiLLM:
    """Google AI Studio via google-genai. Structured JSON output, temperature 0."""

    def __init__(self, api_key: str, model: str, models: Any | None = None) -> None:
        if models is None:
            from google import genai
            from google.genai import types

            # Bounded: the SDK default retries for minutes on 429/503, which stalls a request.
            options = types.HttpOptions(
                timeout=60_000, retry_options=types.HttpRetryOptions(attempts=2)
            )
            models = genai.Client(api_key=api_key, http_options=options).aio.models
        self.models, self.model, self.name = models, model, model

    async def generate_json(
        self, system: str, prompt: str, schema: dict[str, Any]
    ) -> dict[str, Any]:
        from google.genai import types

        response = await self.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=system,
                response_mime_type="application/json",
                response_json_schema=schema,
                temperature=0,
            ),
        )
        result = json.loads(response.text or "{}")
        if not isinstance(result, dict):
            raise ValueError("model returned non-object JSON")
        return result
