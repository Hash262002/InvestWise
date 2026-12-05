"""Synthetic portfolio and strict checks shared by individual live agent tests."""

from typing import Any, Dict, Tuple

from src.agents.base_agent import AgentResult


TEST_PORTFOLIO = {
    "portfolioId": "isolated-agent-test",
    "name": "Synthetic portfolio - not live prices",
    "currency": "INR",
    "total_invested": 28000,
    "current_value": 30000,
    "holdings": [
        {
            "symbol": "RELIANCE", "name": "Reliance Industries",
            "assetType": "stock", "sector": "Energy",
            "quantity": 10, "averageCost": 1000, "currentPrice": 1200,
            "totalCost": 10000, "currentValue": 12000, "isActive": True,
        },
        {
            "symbol": "TCS", "name": "Tata Consultancy Services",
            "assetType": "stock", "sector": "IT",
            "quantity": 5, "averageCost": 2000, "currentPrice": 1800,
            "totalCost": 10000, "currentValue": 9000, "isActive": True,
        },
        {
            "symbol": "HDFCBANK", "name": "HDFC Bank",
            "assetType": "stock", "sector": "Banking",
            "quantity": 10, "averageCost": 800, "currentPrice": 900,
            "totalCost": 8000, "currentValue": 9000, "isActive": True,
        }
    ],
}

# Hand-calculated values, independent of the tools under test.
ANALYST_CHECKS = {
    ("portfolio_reader", "get_holdings_summary"): {"total_holdings": 3},
    ("financial_calculator", "portfolio_value"): {
        "total_value": 30000, "total_cost": 28000,
        "total_gain_loss": 2000, "total_return_pct": 7.14,
    },
    ("financial_calculator", "profit_loss"): {
        "total_pnl": 2000, "winners": 2, "losers": 1,
    },
    ("financial_calculator", "allocation_percentages"): {"total_value": 30000},
    ("financial_calculator", "sector_weights"): {
        "sector_weights": {"Energy": 40.0, "IT": 30.0, "Banking": 30.0},
    },
    ("financial_calculator", "concentration_risk"): {
        "hhi_index": 3400.0, "top_3_weight_pct": 100.0,
    },
}

RISK_CHECKS = {
    ("portfolio_reader", "get_sector_breakdown"): {"total_sectors": 3, "total_value": 30000},
    ("financial_calculator", "concentration_risk"): {
        "hhi_index": 3400.0, "top_3_weight_pct": 100.0,
        "concentration_score": 10.0, "risk_level": "high",
    },
    ("financial_calculator", "sector_weights"): {
        "sector_weights": {"Energy": 40.0, "IT": 30.0, "Banking": 30.0},
    },
}


def validate_result(
    result: AgentResult,
    portfolio: Dict[str, Any],
    required_checks: Dict[Tuple[str, str], Dict[str, Any]],
) -> None:
    if not result.success:
        raise RuntimeError(f"Agent failed: {result.error}")
    if result.metadata.get("synthesized"):
        raise RuntimeError("Agent exhausted its iterations without a model final answer")
    if not result.answer.strip() or not any(step.is_final for step in result.steps):
        raise RuntimeError("Agent did not produce a final answer")

    verified = set()
    for step in result.steps:
        if not step.action:
            continue
        observation = step.observation
        if not isinstance(observation, dict) or observation.get("error") is not False:
            raise RuntimeError(f"Tool call failed: {step.action}: {observation}")
        if observation.get("status") != "success":
            raise RuntimeError(f"Tool call did not succeed: {step.action}")
        inputs = step.action_input
        if not isinstance(inputs, dict):
            raise RuntimeError("Tool inputs must be a JSON object")
        operation = inputs.get("calculation", inputs.get("operation"))
        key = (step.action, operation)
        if key not in required_checks:
            continue
        supplied_data = inputs.get("data") if step.action == "financial_calculator" else inputs.get("portfolio")
        if not isinstance(supplied_data, dict) or supplied_data.get("holdings") != portfolio["holdings"]:
            raise RuntimeError(f"Tool did not receive the complete original holdings: {key}")
        data = observation.get("observation")
        if not isinstance(data, dict):
            raise RuntimeError(f"Unexpected tool result format: {key}")
        for field, expected in required_checks[key].items():
            if data.get(field) != expected:
                raise RuntimeError(f"{key}: expected {field}={expected}, got {data.get(field)}")
        if operation == "allocation_percentages":
            allocations = {item["symbol"]: item["allocation_pct"] for item in data["allocations"]}
            if allocations != {"RELIANCE": 40.0, "TCS": 30.0, "HDFCBANK": 30.0}:
                raise RuntimeError(f"Unexpected holding allocations: {allocations}")
        verified.add(key)
        print(f"Verified {step.action}: {operation}")

    missing = required_checks.keys() - verified
    if missing:
        raise RuntimeError(f"Agent skipped required tool operations: {sorted(missing)}")
