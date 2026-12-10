import asyncio

import pytest

from src.agents.base_agent import AgentResult
from src.agents.web_search_agent import WebSearchAgent


def test_web_search_schema_exposes_required_symbol():
    schema = WebSearchAgent().web_search_tool.to_schema()
    assert schema["parameters"]["required"] == ["symbol"]
    assert set(schema["parameters"]["properties"]) == {"symbol", "query", "max_results"}


@pytest.mark.asyncio
async def test_holding_runs_are_serial_and_include_holdings_without_active_flag():
    agent = WebSearchAgent()
    running = 0
    calls = []

    async def analyze(holding):
        nonlocal running
        running += 1
        assert running == 1
        calls.append(holding["symbol"])
        await asyncio.sleep(0)
        running -= 1
        return AgentResult(success=True, answer=holding["symbol"])

    agent.analyze_holding = analyze
    results = await agent.analyze_portfolio_holdings([
        {"symbol": "ONE"},
        {"symbol": "TWO", "isActive": True},
        {"symbol": "THREE", "isActive": False},
    ])

    assert calls == ["ONE", "TWO"]
    assert [result.answer for result in results] == calls
    assert [result.metadata["holding_identity"] for result in results] == [
        {"symbol": "ONE", "name": "ONE"},
        {"symbol": "TWO", "name": "TWO"},
    ]


@pytest.mark.asyncio
async def test_failed_holding_keeps_its_identity():
    agent = WebSearchAgent()

    async def fail(holding):
        raise RuntimeError("unavailable")

    agent.analyze_holding = fail
    results = await agent.analyze_portfolio_holdings([
        {"symbol": "ONE", "name": "One"}
    ])

    assert results[0].symbol == "ONE"
    assert results[0].name == "One"
    assert "Could not fetch" in results[0].analysis
