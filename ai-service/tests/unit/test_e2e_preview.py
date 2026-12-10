import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.config import settings
from src.models import AnalysisOutput, PortfolioMetrics, RiskAssessment, RiskLevel
from tests import e2e_test


@pytest.mark.asyncio
@pytest.mark.parametrize("fails", [False, True])
async def test_preview_captures_actual_consumer_and_producer_message(fails, capsys):
    output = AnalysisOutput(
        summary="Example summary",
        metrics=PortfolioMetrics(total_return=7.14),
        risk_assessment=RiskAssessment(
            risk_level=RiskLevel.HIGH,
            diversification_score=52,
            sector_concentration={"Energy": 40.0},
        ),
        holdings=[],
        recommendations=[],
    )
    orchestrator = MagicMock()
    orchestrator.analyze_portfolio = AsyncMock(
        side_effect=RuntimeError("analysis unavailable") if fails else None,
        return_value=output,
    )
    for agent in (orchestrator.analyst, orchestrator.risk_assessor, orchestrator.web_search):
        agent.llm.close = AsyncMock()

    with patch("src.consumers.analysis_consumer.Orchestrator", return_value=orchestrator):
        if fails:
            with pytest.raises(RuntimeError, match="analysis unavailable"):
                await e2e_test.run_preview()
        else:
            result = await e2e_test.run_preview()

    message = json.loads(capsys.readouterr().out)
    assert message["messageId"] == e2e_test.PORTFOLIO_ANALYSIS_REQUEST["messageId"]
    assert message["portfolioId"] == e2e_test.PORTFOLIO_ANALYSIS_REQUEST["portfolioId"]
    assert set(message) == {
        "messageId", "portfolioId", "status", "analysis",
        "error", "completedAt", "processingTime",
    }
    assert isinstance(message["processingTime"], int)
    assert message["completedAt"]
    if fails:
        assert message["status"] == "failed"
        assert message["analysis"] is None
        assert message["error"] == "analysis unavailable"
    else:
        assert result == message
        assert message["status"] == "completed"
        assert message["error"] is None
        assert message["analysis"]["metrics"]["totalReturn"] == 7.14
        assert message["analysis"]["riskAssessment"]["riskLevel"] == "high"
    orchestrator.analyze_portfolio.assert_awaited_once_with(
        e2e_test.PORTFOLIO_ANALYSIS_REQUEST["portfolio"]
    )
    for agent in (orchestrator.analyst, orchestrator.risk_assessor, orchestrator.web_search):
        agent.llm.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_preview_captures_configured_topic_and_request_key():
    orchestrator = MagicMock()
    orchestrator.analyze_portfolio = AsyncMock(side_effect=RuntimeError("failed"))
    with patch("src.consumers.analysis_consumer.Orchestrator", return_value=orchestrator):
        consumer = e2e_test.AnalysisConsumer()
        topic, key, value = await e2e_test.capture_result(
            consumer, e2e_test.PORTFOLIO_ANALYSIS_REQUEST
        )
    assert topic == settings.KAFKA_RESULTS_TOPIC
    assert key == e2e_test.PORTFOLIO_ANALYSIS_REQUEST["portfolioId"]
    assert value["status"] == "failed"
