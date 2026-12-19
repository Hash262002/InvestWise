import json
import httpx
import pytest
from unittest.mock import AsyncMock

from src.config import settings
from src.config.settings import Settings
from src.consumers import analysis_consumer
from src.llm.base_client import LLMClient
from src.llm.factory import LLMCreator, PROVIDERS, get_provider
from src.llm.gemini_client import GeminiClient
from src.llm.ollama_client import OllamaClient
from src.llm.openai_client import OpenAIClient
from tests.e2e_test import PORTFOLIO_ANALYSIS_REQUEST, capture_result


@pytest.mark.asyncio
@pytest.mark.parametrize("provider,client_type", [("openai", OpenAIClient), ("gemini", GeminiClient)])
async def test_provider_sends_key_and_returns_response(provider, client_type):
    seen = []

    def handle(request):
        seen.append(request)
        payload = json.loads(request.content)
        if provider == "openai":
            assert request.headers["authorization"] == "Bearer test-key"
            assert payload["model"] == "test-model"
            assert payload["messages"] == [
                {"role": "system", "content": "system"},
                {"role": "user", "content": "question"},
            ]
            assert payload["max_tokens"] == 42
            assert payload["temperature"] == 0.3
            assert payload["stop"] == ["STOP"]
            return httpx.Response(200, json={"choices": [{"message": {"content": "answer"}}]})
        assert request.headers["x-goog-api-key"] == "test-key"
        assert request.url.path.endswith("/models/test-model:generateContent")
        assert payload["contents"] == [{"role": "user", "parts": [{"text": "question"}]}]
        assert payload["systemInstruction"] == {"parts": [{"text": "system"}]}
        assert payload["generationConfig"] == {
            "temperature": 0.3, "maxOutputTokens": 42, "stopSequences": ["STOP"],
        }
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "answer"}]}}]})

    creator, _ = get_provider(provider, settings)
    client = creator.create_client("test-key", "test-model")
    assert isinstance(client, client_type)
    assert not isinstance(client, OllamaClient)
    await client._client.aclose()
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    try:
        assert await client.generate("question", system="system", temperature=0.3, max_tokens=42, stop=["STOP"]) == "answer"
        assert len(seen) == 1
        assert "test-key" not in str(seen[0].url)
    finally:
        await client.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", ["openai", "gemini"])
async def test_provider_does_not_expose_provider_error_body(provider):
    creator, _ = get_provider(provider, settings)
    client = creator.create_client("test-key", "model")
    await client._client.aclose()
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda request: httpx.Response(401, text="test-key")
    ))
    try:
        with pytest.raises(RuntimeError, match="HTTP 401") as error:
            await client.generate("question")
        assert "test-key" not in str(error.value)
    finally:
        await client.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("provider,response_data", [
    ("openai", {"choices": []}),
    ("gemini", {"candidates": []}),
])
async def test_provider_reports_invalid_response(provider, response_data):
    creator, _ = get_provider(provider, settings)
    async with creator.open_client("test-key", "model") as client:
        await client._client.aclose()
        client._client = httpx.AsyncClient(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json=response_data)
        ))
        with pytest.raises(RuntimeError, match="invalid response"):
            await client.generate("question")
    assert client._client.is_closed


def test_factory_rejects_unknown_provider():
    with pytest.raises(ValueError, match="Unsupported"):
        get_provider("other", settings)


@pytest.mark.parametrize("provider,model", [("openai", "openai-test"), ("gemini", "gemini-test")])
def test_factory_selects_provider_model(provider, model):
    test_settings = Settings(_env_file=None, openai_model="openai-test", gemini_model="gemini-test")
    creator, selected_model = get_provider(provider, test_settings)
    assert selected_model == model
    with pytest.raises(ValueError, match="API key and model"):
        creator.create_client("", selected_model)


@pytest.mark.asyncio
@pytest.mark.parametrize("fail", [False, True])
async def test_new_provider_can_be_registered_and_client_is_closed(monkeypatch, fail):
    class ExampleClient(LLMClient):
        def __init__(self):
            self.closed = False

        async def generate(self, prompt, system=None, temperature=0.7, max_tokens=2048, stop=None):
            return "answer"

        async def close(self):
            self.closed = True

    class ExampleCreator(LLMCreator):
        def __init__(self):
            self.client = ExampleClient()

        def create_client(self, api_key, model):
            assert api_key == "test-key"
            assert model == "example-model"
            return self.client

    creator = ExampleCreator()
    monkeypatch.setitem(PROVIDERS, "example", (creator, "openai_model"))
    test_settings = Settings(_env_file=None, openai_model="example-model")
    selected, model = get_provider("example", test_settings)
    assert selected is creator

    if fail:
        with pytest.raises(RuntimeError, match="analysis failed"):
            async with selected.open_client("test-key", model) as client:
                assert await client.generate("question") == "answer"
                raise RuntimeError("analysis failed")
    else:
        async with selected.open_client("test-key", model) as client:
            assert await client.generate("question") == "answer"
    assert creator.client.closed


def test_settings_ignore_unrelated_dotenv_entries(tmp_path, monkeypatch):
    monkeypatch.delenv("LLM_MODE", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("LLM_CREDENTIAL_ENCRYPTION_KEY=example\nLLM_MODE=user\n")
    assert Settings(_env_file=env_file).llm_mode == "user"


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", ["openai", "gemini"])
async def test_job_uses_user_provider_end_to_end_with_mocked_services(provider, monkeypatch):
    answer = "Thought: Complete\nAction: None\nFinal Answer: Sentiment: neutral | Recommendation: hold"

    def handle(request):
        if provider == "openai":
            assert request.headers["authorization"] == "Bearer test-key"
            return httpx.Response(200, json={"choices": [{"message": {"content": answer}}]})
        assert request.headers["x-goog-api-key"] == "test-key"
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": answer}]}}]})

    creator, _ = get_provider(provider, settings)
    client = creator.create_client("test-key", "test-model")
    await client._client.aclose()
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    get_credential = AsyncMock(return_value={"provider": provider, "apiKey": "test-key"})
    monkeypatch.setattr(settings, "llm_mode", "user")
    monkeypatch.setattr(analysis_consumer, "get_job_credential", get_credential)
    monkeypatch.setattr(creator, "create_client", lambda api_key, model: client)
    consumer = analysis_consumer.AnalysisConsumer()
    try:
        _, _, result = await capture_result(consumer, PORTFOLIO_ANALYSIS_REQUEST)
        assert result["status"] == "completed"
        assert len(result["analysis"]["holdings"]) == 3
        get_credential.assert_awaited_once_with(
            PORTFOLIO_ANALYSIS_REQUEST["userId"], PORTFOLIO_ANALYSIS_REQUEST["portfolioId"]
        )
        assert client._client.is_closed
    finally:
        for agent in (consumer.orchestrator.analyst, consumer.orchestrator.risk_assessor, consumer.orchestrator.web_search):
            await agent.llm.close()


@pytest.mark.asyncio
async def test_failed_job_closes_provider_client(monkeypatch):
    creator, _ = get_provider("openai", settings)
    client = creator.create_client("test-key", "test-model")
    await client._client.aclose()
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda request: httpx.Response(401, text="test-key")
    ))
    monkeypatch.setattr(settings, "llm_mode", "user")
    monkeypatch.setattr(
        analysis_consumer, "get_job_credential",
        AsyncMock(return_value={"provider": "openai", "apiKey": "test-key"}),
    )
    monkeypatch.setattr(creator, "create_client", lambda api_key, model: client)
    consumer = analysis_consumer.AnalysisConsumer()
    try:
        _, _, result = await capture_result(consumer, PORTFOLIO_ANALYSIS_REQUEST)
        assert result["status"] == "failed"
        assert "test-key" not in result["error"]
        assert client._client.is_closed
    finally:
        for agent in (consumer.orchestrator.analyst, consumer.orchestrator.risk_assessor, consumer.orchestrator.web_search):
            await agent.llm.close()
