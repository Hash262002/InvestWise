from copy import deepcopy
import json
from unittest.mock import AsyncMock, patch

import pytest

from src.agents.analyst_agent import AnalystAgent
from src.agents.base_agent import AgentResult, AgentStep
from src.agents.risk_agent import RiskAgent
from tests import test_analyst_agent, test_risk_agent
from tests.agent_test_support import ANALYST_CHECKS, RISK_CHECKS, TEST_PORTFOLIO, validate_result


def tool_responses(checks, portfolio):
    return [
        {
            "action": tool,
            "action_input": (
                {"calculation": operation, "data": portfolio}
                if tool == "financial_calculator"
                else {"operation": operation, "portfolio": portfolio}
            ),
        }
        for tool, operation in checks
    ] + [{"final_answer": "Analysis based on the verified synthetic portfolio"}]


@pytest.mark.asyncio
@pytest.mark.parametrize("agent_class,method,checks", [
    (AnalystAgent, "analyze_portfolio", ANALYST_CHECKS),
    (RiskAgent, "assess_risk", RISK_CHECKS),
])
async def test_individual_agent_uses_real_tools_with_full_context(agent_class, method, checks):
    portfolio = deepcopy(TEST_PORTFOLIO)
    llm = AsyncMock()
    llm.generate_with_tools.side_effect = tool_responses(checks, portfolio)
    agent = agent_class(llm=llm)

    result = await getattr(agent, method)(portfolio)

    validate_result(result, portfolio, checks)
    prompt = llm.generate_with_tools.call_args_list[0].kwargs["prompt"]
    assert json.dumps(portfolio) in prompt
    if agent_class is RiskAgent:
        assert '"sector_weights"' in prompt
        assert "does not replace the sector_weights calculation" in prompt
    calculator_schema = next(schema for schema in agent._get_tool_schemas() if schema["name"] == "financial_calculator")
    assert calculator_schema["parameters"]["required"] == ["calculation", "data"]


@pytest.mark.parametrize("result,message", [
    (AgentResult(success=False, answer="", error="timeout"), "Agent failed"),
    (AgentResult(success=True, answer="Fallback", metadata={"synthesized": True}), "exhausted"),
    (AgentResult(success=True, answer=""), "final answer"),
    (AgentResult(success=True, answer="Invented", steps=[AgentStep(1, is_final=True)]), "skipped"),
])
def test_validator_rejects_false_success(result, message):
    with pytest.raises(RuntimeError, match=message):
        validate_result(result, TEST_PORTFOLIO, RISK_CHECKS)


@pytest.mark.asyncio
async def test_risk_validator_rejects_sector_breakdown_without_calculator_weights():
    portfolio = deepcopy(TEST_PORTFOLIO)
    llm = AsyncMock()
    llm.generate_with_tools.side_effect = [
        {"action": "financial_calculator", "action_input": {
            "calculation": "concentration_risk", "data": portfolio,
        }},
        {"action": "portfolio_reader", "action_input": {
            "operation": "get_sector_breakdown", "portfolio": portfolio,
        }},
        {"action": "portfolio_reader", "action_input": {
            "operation": "get_top_holdings", "portfolio": portfolio, "top_n": 3,
        }},
        {"final_answer": "Risk analysis"},
    ]
    result = await RiskAgent(llm=llm).assess_risk(portfolio)

    assert result.success is True
    with pytest.raises(RuntimeError, match="sector_weights"):
        validate_result(result, portfolio, RISK_CHECKS)


@pytest.mark.asyncio
@pytest.mark.parametrize("change,message", [
    ("tool_error", "Tool call failed"),
    ("wrong_data", "original holdings"),
    ("wrong_metric", "expected"),
])
async def test_validator_rejects_bad_tool_evidence(change, message):
    llm = AsyncMock()
    llm.generate_with_tools.side_effect = tool_responses(RISK_CHECKS, TEST_PORTFOLIO)
    agent = RiskAgent(llm=llm)
    result = await agent.assess_risk(deepcopy(TEST_PORTFOLIO))
    if change == "tool_error":
        result.steps[0].observation["error"] = True
    elif change == "wrong_data":
        result.steps[0].action_input = {"operation": "get_sector_breakdown", "portfolio": {"holdings": []}}
    else:
        result.steps[0].observation["observation"]["total_sectors"] = 99
    with pytest.raises(RuntimeError, match=message):
        validate_result(result, TEST_PORTFOLIO, RISK_CHECKS)


@pytest.mark.asyncio
@pytest.mark.parametrize("module,agent_name,method,checks", [
    (test_analyst_agent, "AnalystAgent", "analyze_portfolio", ANALYST_CHECKS),
    (test_risk_agent, "RiskAgent", "assess_risk", RISK_CHECKS),
])
@pytest.mark.parametrize("fails", [False, True])
async def test_script_closes_client_on_success_and_failure(module, agent_name, method, checks, fails):
    llm = AsyncMock()
    llm.model = "mock-model"
    llm.generate_with_tools.side_effect = tool_responses(checks, TEST_PORTFOLIO)
    agent_class = getattr(module, agent_name)
    agent = agent_class(llm=llm)
    if fails:
        setattr(agent, method, AsyncMock(side_effect=RuntimeError("test failure")))
    with patch.object(module, agent_name, return_value=agent):
        if fails:
            with pytest.raises(RuntimeError, match="test failure"):
                await module.main()
        else:
            await module.main()
    llm.close.assert_awaited_once()
