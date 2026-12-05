import pytest

from src.llm.ollama_client import OllamaClient


def test_parse_final_answer_with_no_action():
    client = OllamaClient()

    result = client._parse_tool_response(
        "Thought: I have enough data\nAction: None\nFinal Answer: Analysis complete"
    )

    assert result["action"] is None
    assert result["final_answer"] == "Analysis complete"


def test_parse_tool_action_and_input():
    client = OllamaClient()

    result = client._parse_tool_response(
        'Thought: Calculate\nAction: financial_calculator\n'
        'Action Input: {"calculation": "portfolio_value", "data": {"holdings": []}}'
    )

    assert result["action"] == "financial_calculator"
    assert result["action_input"]["data"] == {"holdings": []}


@pytest.mark.parametrize("input_text", [
    '`{"symbol": "RELIANCE", "query": "stock price"}`',
    '```json\n{"symbol": "RELIANCE", "query": "stock price"}\n```',
    '{\n"symbol": "RELIANCE",\n"query": "stock price"\n}\n\nSTOP',
])
def test_parse_markdown_wrapped_tool_input(input_text):
    client = OllamaClient()
    result = client._parse_tool_response(
        f"Thought: Search\nAction: web_search\nAction Input: {input_text}"
    )
    assert result["action_input"] == {"symbol": "RELIANCE", "query": "stock price"}


@pytest.mark.parametrize("input_text", ['{"symbol":', '["RELIANCE"]'])
def test_invalid_tool_input_is_explicit_error(input_text):
    result = OllamaClient()._parse_tool_response(
        f"Action: web_search\nAction Input: {input_text}"
    )
    assert result["action_input"] is None
    assert "Invalid Action Input" in result["error"]
    assert result["error_type"] == "invalid_action_input"
