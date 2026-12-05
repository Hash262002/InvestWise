"""Manual live Ollama test; run as a script, not with pytest."""

import asyncio
from copy import deepcopy
import time

from src.agents.analyst_agent import AnalystAgent
from tests.agent_test_support import ANALYST_CHECKS, TEST_PORTFOLIO, validate_result


async def main():
    agent = AnalystAgent()
    started = time.perf_counter()
    portfolio = deepcopy(TEST_PORTFOLIO)
    try:
        print(f"Testing analyst with {agent.llm.model}; synthetic INR values, no web calls")
        print("Expected: value=30000, cost=28000, P&L=2000, return=7.14%")
        result = await agent.analyze_portfolio(portfolio)
        print(f"\nFinal answer:\n{result.answer}")
        validate_result(result, portfolio, ANALYST_CHECKS)
        print(f"\nPASS: live analyst completed in {time.perf_counter() - started:.1f}s")
    finally:
        await agent.llm.close()


if __name__ == "__main__":
    asyncio.run(main())
