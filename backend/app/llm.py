"""Provider-agnostic wrapper for schema-constrained JSON calls (OpenAI or Anthropic).

Used by the Extraction Agent, the Verifier Agent and the LLM-only benchmark
baseline. Every call goes through `structured_call`, so all three use the same
provider and model -- the benchmark compares architectures, not prompting
setups.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from app.config import settings


class LLMError(RuntimeError):
    pass


@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    calls: int = 0

    def add(self, other: "Usage") -> None:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.calls += other.calls


@dataclass
class LLMResult:
    data: dict
    usage: Usage = field(default_factory=Usage)


_client = None
_openai_client = None


def _get_client():
    global _client
    if _client is None:
        from anthropic import Anthropic

        _client = Anthropic(api_key=settings.anthropic_api_key)
    return _client


def _get_openai_client():
    global _openai_client
    if _openai_client is None:
        from openai import OpenAI

        _openai_client = OpenAI(api_key=settings.openai_api_key)
    return _openai_client


# gpt-4o-mini caps completions at 16,384 tokens.
OPENAI_MAX_COMPLETION_TOKENS = 16_000


def structured_call(system: str, user: str, schema: dict, *, max_tokens: int = 32_000) -> LLMResult:
    """One LLM call whose answer is JSON matching `schema`."""
    if settings.llm_provider == "openai":
        return _openai_call(system, user, schema, max_tokens=min(max_tokens, OPENAI_MAX_COMPLETION_TOKENS))
    return _anthropic_call(system, user, schema, max_tokens=max_tokens)


def _openai_call(system: str, user: str, schema: dict, *, max_tokens: int) -> LLMResult:
    client = _get_openai_client()
    response = client.chat.completions.create(
        model=settings.openai_model,
        max_completion_tokens=max_tokens,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        response_format={
            "type": "json_schema",
            "json_schema": {"name": "result", "schema": schema, "strict": True},
        },
    )
    choice = response.choices[0]
    if choice.message.refusal:
        raise LLMError(f"Model declined the request: {choice.message.refusal}")
    if choice.finish_reason == "length":
        raise LLMError(f"Response truncated at max_completion_tokens={max_tokens} (request id {response._request_id}).")
    if not choice.message.content:
        raise LLMError(f"Empty response (request id {response._request_id}).")

    usage = Usage(
        input_tokens=response.usage.prompt_tokens,
        output_tokens=response.usage.completion_tokens,
        calls=1,
    )
    return LLMResult(data=json.loads(choice.message.content), usage=usage)


def _anthropic_call(system: str, user: str, schema: dict, *, max_tokens: int) -> LLMResult:
    client = _get_client()
    with client.beta.messages.stream(
        model=settings.anthropic_model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_config={
            "effort": settings.anthropic_effort,
            "format": {"type": "json_schema", "schema": schema},
        },
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    ) as stream:
        response = stream.get_final_message()

    if response.stop_reason == "refusal":
        raise LLMError(f"Model declined the request (request id {response._request_id}).")
    if response.stop_reason == "max_tokens":
        raise LLMError(f"Response truncated at max_tokens={max_tokens} (request id {response._request_id}).")

    text = next((b.text for b in response.content if b.type == "text"), None)
    if text is None:
        raise LLMError(f"No text block in response (request id {response._request_id}).")

    usage = Usage(
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        calls=1,
    )
    return LLMResult(data=json.loads(text), usage=usage)


def numbered(lines: list[str]) -> str:
    """Render a document as `L<n>: text` lines -- the shared addressing scheme
    for every agent and for the baseline, so findings can be scored by line."""
    return "\n".join(f"L{i}: {line}" for i, line in enumerate(lines, start=1))
