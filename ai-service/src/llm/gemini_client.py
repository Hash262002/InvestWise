from typing import Optional

from .provider_client import CloudLLMClient


class GeminiClient(CloudLLMClient):
    provider = "gemini"

    async def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2048,
        stop: Optional[list] = None,
    ) -> str:
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
        }
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        if stop:
            payload["generationConfig"]["stopSequences"] = stop
        response = await self._client.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent",
            headers={"x-goog-api-key": self._api_key},
            json=payload,
        )
        data = self._response_data(response)
        try:
            content = "".join(part.get("text", "") for part in data["candidates"][0]["content"]["parts"])
        except (AttributeError, KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("gemini returned an invalid response") from exc
        return self._validate_content(content)
