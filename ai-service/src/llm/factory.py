from abc import ABC, abstractmethod
from contextlib import asynccontextmanager
from typing import AsyncIterator

from ..config.settings import Settings
from .base_client import LLMClient
from .gemini_client import GeminiClient
from .openai_client import OpenAIClient


class LLMCreator(ABC):
    @abstractmethod
    def create_client(self, api_key: str, model: str) -> LLMClient:
        """Create a client for one analysis job."""

    @asynccontextmanager
    async def open_client(self, api_key: str, model: str) -> AsyncIterator[LLMClient]:
        client = self.create_client(api_key, model)
        try:
            yield client
        finally:
            await client.close()


class OpenAICreator(LLMCreator):
    def create_client(self, api_key: str, model: str) -> LLMClient:
        return OpenAIClient(api_key=api_key, model=model)


class GeminiCreator(LLMCreator):
    def create_client(self, api_key: str, model: str) -> LLMClient:
        return GeminiClient(api_key=api_key, model=model)


PROVIDERS: dict[str, tuple[LLMCreator, str]] = {
    "openai": (OpenAICreator(), "openai_model"),
    "gemini": (GeminiCreator(), "gemini_model"),
}


def get_provider(provider: str, settings: Settings) -> tuple[LLMCreator, str]:
    try:
        creator, model_setting = PROVIDERS[provider]
    except KeyError:
        raise ValueError("Unsupported LLM provider") from None
    return creator, getattr(settings, model_setting)
