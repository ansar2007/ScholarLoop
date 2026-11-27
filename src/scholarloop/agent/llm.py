"""Thin Google Gemini LLM client wrapper via the official google-genai SDK."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from google import genai
from google.genai import types

from scholarloop.config import Settings


@dataclass(slots=True)
class ToolCall:
    """Normalized function call emitted by the LLM."""

    name: str
    args: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class LLMResponse:
    """Normalized single-turn LLM output."""

    text: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    raw_content: Any = None


class LLMBackend(Protocol):
    """Protocol enabling offline mocking of Gemini in unit tests."""

    def generate(
        self,
        contents: list[Any],
        system_instruction: str,
        tool_declarations: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        """Generate a single response turn given conversation contents and tools."""
        ...


class GeminiClient:
    """Google Gemini backend configured via environment settings."""

    def __init__(self, settings: Settings, client: genai.Client | None = None) -> None:
        self._settings = settings
        self._model_name = settings.model_name
        self._client = client

    def _get_client(self) -> genai.Client:
        if self._client is not None:
            return self._client
        if self._settings.gemini_api_key is None:
            raise RuntimeError(
                "GEMINI_API_KEY is not configured. Set it in your local .env file or environment."
            )
        self._client = genai.Client(api_key=self._settings.gemini_api_key.get_secret_value())
        return self._client

    def generate(
        self,
        contents: list[Any],
        system_instruction: str,
        tool_declarations: list[dict[str, Any]] | None = None,
    ) -> LLMResponse:
        """Call Gemini `generate_content` with optional function declarations."""
        tools = None
        if tool_declarations:
            declarations = [types.FunctionDeclaration(**decl) for decl in tool_declarations]
            tools = [types.Tool(function_declarations=declarations)]

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            tools=tools,
            temperature=0.2,
        )
        response = self._get_client().models.generate_content(
            model=self._model_name,
            contents=contents,
            config=config,
        )

        tool_calls: list[ToolCall] = []
        for call in response.function_calls or []:
            if call.name:
                tool_calls.append(ToolCall(name=call.name, args=dict(call.args or {})))

        raw_content = None
        text_parts: list[str] = []
        if response.candidates:
            raw_content = response.candidates[0].content
            if raw_content and raw_content.parts:
                for part in raw_content.parts:
                    if getattr(part, "text", None):
                        text_parts.append(part.text)

        text = "\n".join(text_parts).strip() or None
        return LLMResponse(text=text, tool_calls=tool_calls, raw_content=raw_content)
