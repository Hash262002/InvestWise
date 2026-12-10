import asyncio
import time

from src.agents.base_agent import AgentResult
from src.agents.web_search_agent import WebSearchAgent

TEST_HOLDINGS = [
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
            },
            {
                "symbol": "GOLDBEES", "name": "Nippon India ETF Gold BeES",
                "assetType": "etf", "sector": "Gold",
                "quantity": 100, "averageCost": 50, "currentPrice": 55,
                "totalCost": 5000, "currentValue": 5500, "isActive": True,
            }
        ]

async def main():
    agent = WebSearchAgent()
    started = time.perf_counter()
    try:
        print(f"Testing web_search_agent with {agent.llm.model}")
        results = await agent.analyze_portfolio_holdings(TEST_HOLDINGS)
        if len(results) != len(TEST_HOLDINGS):
            raise RuntimeError("The agent did not return a result for every holding")
        for holding, result in zip(TEST_HOLDINGS, results):
            if not isinstance(result, AgentResult) or not result.success:
                raise RuntimeError(f"Agent failed for {holding['symbol']}: {result}")
            searches = [
                step for step in result.steps
                if step.action == "web_search"
                and isinstance(step.observation, dict)
                and step.observation.get("status") == "success"
                and step.observation.get("error") is False
            ]
            if not searches:
                raise RuntimeError("No successful Serper search was performed")
            for step in searches:
                search_data = step.observation.get("observation")
                if not isinstance(search_data, dict):
                    raise RuntimeError("Serper returned an unexpected result format")
                if search_data.get("symbol") != holding["symbol"]:
                    raise RuntimeError("The search did not use the requested stock symbol")
                if not any(search_data.get(key) for key in (
                    "organic_results", "knowledge_graph", "news", "answer_box"
                )):
                    raise RuntimeError("Serper returned no sources for the stock")
            if result.metadata.get("synthesized"):
                raise RuntimeError("Agent exhausted its iterations without a model final answer")
            for step in searches:
                print(f"Successful search input: {step.action_input}")
                search_data = step.observation["observation"]
                for source in search_data.get("organic_results", []):
                    print(f"Source: {source.get('title')} - {source.get('link')}")
            print(f"\nFinal answer for {holding['symbol']}:\n{result.answer}")
        print(f"\nPASS: live web-search agent completed in {time.perf_counter() - started:.1f}s")
    finally:
        await agent.llm.close()

if __name__ == "__main__":
    asyncio.run(main())
