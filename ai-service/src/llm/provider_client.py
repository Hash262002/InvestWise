import httpx

from .base_client import LLMClient


class CloudLLMClient(LLMClient):
    provider: str

    def __init__(self, api_key: str, model: str, timeout: int = 180):
        if not api_key or not model:
            raise ValueError("Provider API key and model are required")
        self.model = model
        self._api_key = api_key
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(timeout))

    def _response_data(self, response: httpx.Response):
        if response.is_error:
            raise RuntimeError(f"{self.provider} request failed (HTTP {response.status_code})")
        return response.json()

    def _validate_content(self, content: str) -> str:
        if not isinstance(content, str) or not content.strip():
            raise RuntimeError(f"{self.provider} returned an empty response")
        return content

    async def close(self) -> None:
        await self._client.aclose()
