"""Manual live Ollama test; run as a script, not with pytest."""

import asyncio
from copy import deepcopy
import time

from src.agents.risk_agent import RiskAgent
from tests.agent_test_support import RISK_CHECKS, TEST_PORTFOLIO, validate_result


async def main():
    agent = RiskAgent()
    started = time.perf_counter()
    portfolio = deepcopy(TEST_PORTFOLIO)
    try:
        print(f"Testing risk_assessor with {agent.llm.model}; synthetic INR values, no web calls")
        print("Expected: sectors=40%/30%/30%, HHI=3400, top-three weight=100%")
        print("Concentration score=10 is a tool heuristic, not a validated market-risk forecast")
        result = await agent.assess_risk(portfolio)
        print(f"\nFinal answer:\n{result.answer}")
        validate_result(result, portfolio, RISK_CHECKS)
        print(f"\nPASS: live risk agent completed in {time.perf_counter() - started:.1f}s")
    finally:
        await agent.llm.close()


if __name__ == "__main__":
    asyncio.run(main())
