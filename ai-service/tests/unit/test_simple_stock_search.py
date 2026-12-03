import json

import httpx
import pytest

from tests.simpleTest import run_agent, search_stock


def test_model_requests_search_and_receives_tool_result():
    requests = []

    def handler(request):
        body = json.loads(request.content)
        requests.append(request.url.host)
        if len(requests) == 1:
            assert "tools" in body
            return httpx.Response(200, json={"message": {
                "role": "assistant",
                "content": "",
                "tool_calls": [{"function": {
                    "name": "web_search",
                    "arguments": {"query": "RELIANCE latest earnings news"},
                }}],
            }})
        if request.url.host == "google.serper.dev":
            assert body["q"] == "RELIANCE latest earnings news"
            assert request.headers["X-API-KEY"] == "test-key"
            return httpx.Response(200, json={"organic": [
                {"title": "News", "snippet": "Earnings update", "link": "https://example.com"}
            ]})
        assert body["messages"][-1]["role"] == "tool"
        assert "Earnings update" in body["messages"][-1]["content"]
        assert "test-key" not in json.dumps(body)
        return httpx.Response(200, json={"message": {"content": "An earnings update."}})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        answer = run_agent(client, "http://localhost:11434", "test-model", "RELIANCE", "test-key")

    assert answer == "An earnings update."
    assert requests == ["localhost", "google.serper.dev", "localhost"]


def test_no_model_tool_call_does_not_trigger_search():
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"message": {"content": "An unsupported claim."}})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(ValueError, match="exactly one"):
            run_agent(client, "http://localhost:11434", "test-model", "RELIANCE", "test-key")
    assert len(requests) == 1


def test_search_reports_http_errors():
    transport = httpx.MockTransport(lambda request: httpx.Response(401))
    with httpx.Client(transport=transport) as client:
        with pytest.raises(httpx.HTTPStatusError):
            search_stock(client, "RELIANCE news", "invalid-key")
