"""Single gateway for all Claude API calls.

Every LLM interaction in ALaw goes through this module so that retry
policy, JSON repair, model selection and (later) usage accounting live
in exactly one place.

- 3 attempts with exponential backoff on transient API errors
- JSON mode: parse failures trigger a correction round-trip where the
  model is shown its own invalid output and asked to fix it
"""

import asyncio
import json
import logging
import re
from collections.abc import AsyncIterator

import anthropic

from ..config import get_settings

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
BACKOFF_BASE_SECONDS = 2.0
JSON_REPAIR_ATTEMPTS = 2

_RETRYABLE_ERRORS = (
    anthropic.APIConnectionError,
    anthropic.APITimeoutError,
    anthropic.RateLimitError,
    anthropic.InternalServerError,
)

_JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


class LLMError(Exception):
    """Raised when the LLM could not produce a usable response."""


class LLMService:
    def __init__(self) -> None:
        self._client: anthropic.AsyncAnthropic | None = None

    @property
    def client(self) -> anthropic.AsyncAnthropic:
        if self._client is None:
            api_key = get_settings().anthropic_api_key
            if not api_key:
                raise LLMError(
                    "ANTHROPIC_API_KEY is not configured. "
                    "Set it in backend/.env or enable DEMO_MODE=true."
                )
            self._client = anthropic.AsyncAnthropic(api_key=api_key)
        return self._client

    async def _create(self, *, system: str, messages: list[dict], max_tokens: int,
                      temperature: float) -> str:
        last_error: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = await self.client.messages.create(
                    model=get_settings().llm_model,
                    system=system,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
                return "".join(
                    block.text for block in response.content if block.type == "text"
                )
            except _RETRYABLE_ERRORS as error:
                last_error = error
                if attempt < MAX_ATTEMPTS:
                    delay = BACKOFF_BASE_SECONDS ** attempt
                    logger.warning(
                        "LLM call failed (attempt %d/%d): %s — retrying in %.1fs",
                        attempt, MAX_ATTEMPTS, error, delay,
                    )
                    await asyncio.sleep(delay)
        raise LLMError(f"LLM call failed after {MAX_ATTEMPTS} attempts") from last_error

    async def complete(self, *, system: str, user: str, max_tokens: int = 4096,
                       temperature: float = 0.2) -> str:
        """Plain text completion."""
        return await self._create(
            system=system,
            messages=[{"role": "user", "content": user}],
            max_tokens=max_tokens,
            temperature=temperature,
        )

    async def complete_json(self, *, system: str, user: str, max_tokens: int = 4096,
                            temperature: float = 0.2) -> dict | list:
        """Completion that must return valid JSON.

        On parse failure the invalid output is sent back to the model
        with a correction request (hallucination/format safety layer).
        """
        messages: list[dict] = [{"role": "user", "content": user}]
        text = await self._create(
            system=system, messages=messages, max_tokens=max_tokens, temperature=temperature
        )
        for repair_attempt in range(JSON_REPAIR_ATTEMPTS + 1):
            try:
                return _extract_json(text)
            except (json.JSONDecodeError, ValueError) as error:
                if repair_attempt == JSON_REPAIR_ATTEMPTS:
                    raise LLMError(f"LLM returned invalid JSON: {error}") from error
                logger.warning("Invalid JSON from LLM, requesting correction: %s", error)
                messages = messages + [
                    {"role": "assistant", "content": text},
                    {
                        "role": "user",
                        "content": (
                            "Your previous response is not valid JSON "
                            f"(parse error: {error}). Return ONLY the corrected, "
                            "complete JSON with no surrounding text or code fences."
                        ),
                    },
                ]
                text = await self._create(
                    system=system, messages=messages, max_tokens=max_tokens,
                    temperature=temperature,
                )
        raise LLMError("unreachable")  # pragma: no cover

    async def stream(self, *, system: str, messages: list[dict], max_tokens: int = 2048,
                     temperature: float = 0.4) -> AsyncIterator[str]:
        """Token stream for the rehearsal chat (single attempt, no retry
        mid-stream — the caller handles reconnects)."""
        async with self.client.messages.stream(
            model=get_settings().llm_model,
            system=system,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
        ) as stream:
            async for chunk in stream.text_stream:
                yield chunk


def _extract_json(text: str) -> dict | list:
    """Parse JSON from an LLM response, tolerating code fences and prose."""
    cleaned = _JSON_FENCE_RE.sub("", text).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    # Fall back to the outermost {...} or [...] span
    for opener, closer in (("{", "}"), ("[", "]")):
        start = cleaned.find(opener)
        end = cleaned.rfind(closer)
        if start != -1 and end > start:
            return json.loads(cleaned[start : end + 1])
    raise ValueError("no JSON object found in response")


_llm_service: LLMService | None = None


def get_llm_service() -> LLMService:
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service
