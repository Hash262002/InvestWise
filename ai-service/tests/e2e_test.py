"""Run real agents and print the Kafka result value without publishing it."""

import asyncio
from contextlib import redirect_stdout
import json
import sys
from types import SimpleNamespace

import pytest

from src.consumers.analysis_consumer import AnalysisConsumer
from src.models import AnalysisStatus


PORTFOLIO_ANALYSIS_REQUEST = {
    "messageId": "7f0cfdac-8478-497b-81bf-b713a3f7ada2",
    "portfolioId": "69cd13d28730a524676ca7ff",
    "userId": "69c90163a1bfb21c3a9e46da",
    "portfolio": {
        "name": "Dummy3",
        "totalInvested": 28000,
        "currentValue": 30000,
        "currency": "INR",
        "type": "growth",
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
            },
        ],
    },
    "requestedAt": "2026-04-01T13:26:28.484Z",
}


class CaptureKafkaMessage:
    """Capture the producer's JSON-ready value instead of contacting Kafka."""

    def __init__(self):
        self.messages = []

    async def send_and_wait(self, topic, *, key, value):
        self.messages.append((topic, key, value))


async def capture_result(consumer, request):
    transport = CaptureKafkaMessage()
    consumer.producer.producer = transport
    message = SimpleNamespace(key=request["portfolioId"], value=request)
    await consumer._process_message(message)
    if len(transport.messages) != 1:
        raise RuntimeError(f"Expected one result message; got {len(transport.messages)}")
    return transport.messages[0]



async def run_preview():
    consumer = AnalysisConsumer()
    orchestrator = consumer.orchestrator
    try:
        with redirect_stdout(sys.stderr):
            _, _, result = await capture_result(consumer, PORTFOLIO_ANALYSIS_REQUEST)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        if result["status"] != AnalysisStatus.COMPLETED.value:
            raise RuntimeError(f"Analysis failed: {result.get('error')}")
        return result
    finally:
        for agent in (orchestrator.analyst, orchestrator.risk_assessor, orchestrator.web_search):
            await agent.llm.close()



@pytest.mark.asyncio
async def test_complete_orchestrator_flow_with_real_ai_calls():
    await run_preview()


if __name__ == "__main__":
    asyncio.run(run_preview())
