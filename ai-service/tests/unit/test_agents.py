"""
Unit tests for AI Service agents
Tests BaseAgent, AnalystAgent, RiskAgent, and Orchestrator
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from typing import Dict, Any

# Import agents
from src.agents.orchestrator import Orchestrator
from src.agents.base_agent import BaseAgent, AgentResult, AgentStep, AgentState
from src.agents.analyst_agent import AnalystAgent
from src.agents.risk_agent import RiskAgent
from src.llm.ollama_client import OllamaClient


class TestAgentResult:
    """Tests for AgentResult dataclass"""
    
    def test_successful_result(self):
        """Test creating successful agent result"""
        result = AgentResult(
            success=True,
            answer="Analysis complete",
            steps=[],
        )
        
        assert result.success is True
        assert result.answer == "Analysis complete"
        assert result.error is None
    
    def test_failed_result(self):
        """Test creating failed agent result"""
        result = AgentResult(
            success=False,
            answer="",
            error="LLM timeout",
        )
        
        assert result.success is False
        assert result.error == "LLM timeout"
    
    def test_result_with_steps(self):
        """Test result with execution steps"""
        steps = [
            AgentStep(
                step_number=1,
                thought="I need to analyze the portfolio",
                action="portfolio_reader",
                action_input={"operation": "get_holdings_summary"},
                observation="Found 5 holdings",
            ),
            AgentStep(
                step_number=2,
                thought="Now I'll calculate returns",
                action="financial_calculator",
                action_input={"calculation": "portfolio_return"},
                observation="Return is 15%",
            ),
        ]
        
        result = AgentResult(
            success=True,
            answer="Portfolio return is 15%",
            steps=steps,
        )
        
        assert len(result.steps) == 2
        assert result.steps[0].action == "portfolio_reader"


class TestAnalystAgent:
    """Tests for AnalystAgent"""
    
    @pytest.fixture
    def mock_llm(self):
        """Mock LLM client"""
        llm = AsyncMock()
        llm.generate_with_tools = AsyncMock(return_value={
            "thought": "Analysis complete",
            "action": None,
            "final_answer": "Portfolio analyzed",
        })
        return llm
    
    @pytest.fixture
    def analyst_agent(self, mock_llm):
        """Create analyst agent with mocked LLM"""
        agent = AnalystAgent()
        agent.llm = mock_llm
        return agent
    
    def test_agent_metadata(self, analyst_agent):
        """Test agent has correct metadata"""
        assert analyst_agent.name == "analyst"
        assert analyst_agent.description is not None
    
    def test_agent_has_tools(self, analyst_agent):
        """Test analyst agent has required tools"""
        tool_names = [t.name for t in analyst_agent.tools]
        
        assert "financial_calculator" in tool_names
        assert "portfolio_reader" in tool_names
    
    @pytest.mark.asyncio
    async def test_analyze_portfolio(self, analyst_agent, sample_portfolio):
        """Test portfolio analysis execution"""
        # Mock LLM to return final answer
        analyst_agent.llm.generate_with_tools = AsyncMock(return_value={
            "final_answer": "The portfolio shows strong performance with 15% returns."
        })
        
        result = await analyst_agent.analyze_portfolio(sample_portfolio)
        
        assert isinstance(result, AgentResult)
        assert result.success is True
        assert "15%" in result.answer or "return" in result.answer.lower()
    
    @pytest.mark.asyncio
    async def test_agent_uses_tools(self, analyst_agent, sample_portfolio):
        """Test that agent actually uses tools during analysis"""
        analyst_agent.llm.generate_with_tools = AsyncMock(side_effect=[
            {
                "thought": "Get the portfolio summary",
                "action": "portfolio_reader",
                "action_input": {"operation": "get_holdings_summary", "portfolio": sample_portfolio},
            },
            {"final_answer": "Portfolio analyzed successfully with 3 holdings."},
        ])
        
        result = await analyst_agent.analyze_portfolio(sample_portfolio)
        
        assert result.success is True
        assert result.steps[0].action == "portfolio_reader"
        assert result.steps[0].observation["error"] is False
    
    @pytest.mark.asyncio
    async def test_agent_handles_llm_error(self, analyst_agent, sample_portfolio):
        """Test agent handles LLM errors gracefully"""
        analyst_agent.llm.generate_with_tools = AsyncMock(side_effect=Exception("LLM error"))
        
        result = await analyst_agent.analyze_portfolio(sample_portfolio)
        
        # Should return result with error, not raise exception
        assert result.success is False or result.error is not None


class TestRiskAgent:
    """Tests for RiskAgent"""
    
    @pytest.fixture
    def risk_agent(self, mock_ollama_client):
        """Create risk agent with mocked LLM"""
        agent = RiskAgent()
        agent.llm = mock_ollama_client
        return agent
    
    def test_agent_metadata(self, risk_agent):
        """Test agent has correct metadata"""
        assert risk_agent.name == "risk_assessor"
        assert "risk" in risk_agent.description.lower()
    
    @pytest.mark.asyncio
    async def test_assess_risk_concentrated(self, risk_agent, concentrated_portfolio):
        """Test risk assessment for concentrated portfolio"""
        risk_agent.llm.generate_with_tools = AsyncMock(return_value={
            "final_answer": "Risk Level: HIGH. The portfolio is heavily concentrated."
        })
        
        result = await risk_agent.assess_risk(concentrated_portfolio)
        
        assert isinstance(result, AgentResult)
        assert result.success is True
        # Should identify high risk for concentrated portfolio
        assert "high" in result.answer.lower() or "concentrated" in result.answer.lower()
    
    @pytest.mark.asyncio
    async def test_assess_risk_diversified(self, risk_agent, diversified_portfolio):
        """Test risk assessment for diversified portfolio"""
        risk_agent.llm.generate_with_tools = AsyncMock(return_value={
            "final_answer": "Risk Level: LOW. The portfolio is well diversified."
        })
        
        result = await risk_agent.assess_risk(diversified_portfolio)
        
        assert result.success is True
        # Should identify lower risk for diversified portfolio
        assert "low" in result.answer.lower() or "diversified" in result.answer.lower()


class TestOrchestrator:
    """Tests for the multi-agent Orchestrator"""
    
    @pytest.fixture
    def mock_orchestrator(self, mock_ollama_client):
        """Create orchestrator with mocked agents"""
        orchestrator = Orchestrator()
        
        # Mock the agents
        orchestrator.analyst.llm = mock_ollama_client
        orchestrator.risk_assessor.llm = mock_ollama_client
        orchestrator.web_search.llm = mock_ollama_client
        orchestrator.llm = mock_ollama_client
        
        return orchestrator
    
    @pytest.mark.asyncio
    async def test_orchestrator_analyzes_portfolio(self, mock_orchestrator, sample_portfolio):
        """Test orchestrator runs full portfolio analysis"""
        result = await mock_orchestrator.analyze_portfolio(sample_portfolio)
        
        # Should return AnalysisOutput model
        assert result is not None
        assert hasattr(result, "summary")
        assert hasattr(result, "metrics")
        assert hasattr(result, "risk_assessment")
        assert hasattr(result, "recommendations")
    
    @pytest.mark.asyncio
    async def test_orchestrator_calculates_metrics(self, mock_orchestrator, sample_portfolio):
        """Test orchestrator calculates correct metrics"""
        result = await mock_orchestrator.analyze_portfolio(sample_portfolio)
        
        # Check metrics
        assert result.metrics is not None
        assert result.metrics.total_return is not None
        
        # Expected return: (575000 - 500000) / 500000 * 100 = 15%
        assert abs(result.metrics.total_return - 15.0) < 0.1
        assert result.metrics.total_invested == 500000
        assert result.metrics.current_value == 575000
        assert result.metrics.unrealized_gain_loss == 75000

    @pytest.mark.parametrize(
        "portfolio, expected",
        [
            ({"totalInvested": 28000, "currentValue": 30000}, (7.14, 2000)),
            ({"total_invested": 100, "current_value": 80}, (-20.0, -20)),
            ({"totalInvested": 0, "currentValue": 0}, (None, 0)),
            ({"totalInvested": 100}, (None, None)),
        ],
    )
    def test_snapshot_metrics(self, mock_orchestrator, portfolio, expected):
        metrics = mock_orchestrator._build_metrics(portfolio)
        assert (metrics.total_return, metrics.unrealized_gain_loss) == expected

    @pytest.mark.parametrize("value", [-1, float("nan"), True, "100"])
    def test_snapshot_metrics_reject_invalid_totals(self, mock_orchestrator, value):
        with pytest.raises(ValueError, match="Invalid portfolio totalInvested"):
            mock_orchestrator._build_metrics({"totalInvested": value, "currentValue": 100})
    
    @pytest.mark.asyncio
    async def test_orchestrator_assesses_risk(self, mock_orchestrator, sample_portfolio):
        """Test orchestrator includes risk assessment"""
        result = await mock_orchestrator.analyze_portfolio(sample_portfolio)
        
        assert result.risk_assessment is not None
        assert result.risk_assessment.risk_level is not None
        assert result.risk_assessment.diversification_score >= 0
        assert result.risk_assessment.diversification_score <= 100
    
    @pytest.mark.asyncio
    async def test_orchestrator_generates_recommendations(self, mock_orchestrator, concentrated_portfolio):
        """Test orchestrator generates recommendations for risky portfolio"""
        result = await mock_orchestrator.analyze_portfolio(concentrated_portfolio)
        
        assert result.recommendations is not None
        # Concentrated portfolio should have diversification recommendations
        assert len(result.recommendations) > 0
    
    @pytest.mark.asyncio
    async def test_orchestrator_handles_agent_error(self, mock_orchestrator, sample_portfolio):
        """Test orchestrator handles individual agent failures"""
        # Make analyst agent fail
        mock_orchestrator.analyst.analyze_portfolio = AsyncMock(
            side_effect=Exception("Analyst failed")
        )
        
        # Orchestrator should still complete with risk assessment
        result = await mock_orchestrator.analyze_portfolio(sample_portfolio)
        
        # Should not crash, should return partial results
        assert result is not None
        assert result.risk_assessment is not None
    
    @pytest.mark.asyncio
    async def test_orchestrator_analyzes_holdings(self, mock_orchestrator, sample_portfolio):
        """Test orchestrator generates individual holding analysis"""
        result = await mock_orchestrator.analyze_portfolio(sample_portfolio)
        
        assert result.holdings is not None
        assert len(result.holdings) > 0
        
        for holding in result.holdings:
            assert hasattr(holding, "symbol")
            assert hasattr(holding, "sentiment")
            assert hasattr(holding, "recommendation")

    @pytest.mark.asyncio
    async def test_serialized_results_preserve_each_holding_identity(self, sample_portfolio):
        from types import SimpleNamespace
        from src.consumers.analysis_consumer import AnalysisConsumer

        consumer = AnalysisConsumer()
        orchestrator = consumer.orchestrator
        orchestrator.analyst.analyze_portfolio = AsyncMock(
            return_value=AgentResult(success=True, answer="Done")
        )
        orchestrator.risk_assessor.assess_risk = AsyncMock(
            return_value=AgentResult(success=True, answer="Done")
        )
        orchestrator._generate_summary = AsyncMock(return_value="Summary")

        async def analyze(holding):
            if holding["symbol"] == "TCS":
                return AgentResult(success=False, answer="", error="Search failed")
            if holding["symbol"] == "HDFCBANK":
                raise RuntimeError("Search unavailable")
            return AgentResult(
                success=True,
                answer="**Symbol:** WRONG\n**Recommendation:** HOLD",
                metadata={"iterations": 2},
            )

        orchestrator.web_search.analyze_holding = AsyncMock(side_effect=analyze)
        sample_portfolio["holdings"].insert(1, {
            "symbol": "INACTIVE", "name": "Inactive", "isActive": False,
        })
        consumer.producer.producer = SimpleNamespace(send_and_wait=AsyncMock())
        request = {
            "messageId": "message",
            "portfolioId": "portfolio",
            "portfolio": sample_portfolio,
        }
        await consumer._process_message(SimpleNamespace(key="portfolio", value=request))

        message = consumer.producer.producer.send_and_wait.await_args.kwargs["value"]
        assert message["status"] == "completed"
        assert message["analysis"]["metrics"] == {
            "totalReturn": 15.0,
            "totalInvested": 500000,
            "currentValue": 575000,
            "unrealizedGainLoss": 75000,
        }
        holdings = message["analysis"]["holdings"]
        assert [(h["symbol"], h["name"]) for h in holdings] == [
            ("RELIANCE", "Reliance Industries Ltd"),
            ("TCS", "Tata Consultancy Services"),
            ("HDFCBANK", "HDFC Bank"),
        ]
        assert holdings[1]["analysis"] == "Could not fetch web search data."
        assert holdings[2]["analysis"] == "Could not fetch web search data."

    def test_web_result_without_identity_fails_explicitly(self, mock_orchestrator):
        result = AgentResult(success=True, answer="Symbol: RELIANCE")
        with pytest.raises(ValueError, match="missing its holding identity"):
            mock_orchestrator._parse_agent_result_to_holding(result)


class TestAgentToolExecution:
    """Tests for agent tool execution logic"""
    
    @pytest.mark.asyncio
    async def test_agent_parses_tool_call(self):
        """Test agent correctly parses tool call from LLM response"""
        agent = AnalystAgent()
        
        response = """
Thought: I need to calculate returns
Action: financial_calculator
Action Input: {"calculation": "portfolio_return", "data": {"total_invested": 100000, "current_value": 115000}}
"""
        
        parsed = agent._parse_response(response)
        
        assert parsed.get("thought") is not None
        assert parsed.get("action") == "financial_calculator"
        assert parsed.get("action_input") is not None
    
    @pytest.mark.asyncio
    async def test_agent_parses_final_answer(self):
        """Test agent correctly parses final answer"""
        agent = AnalystAgent()
        
        response = """
Thought: I have completed the analysis
Final Answer: The portfolio return is 15% with moderate risk.
"""
        
        parsed = agent._parse_response(response)
        
        assert parsed.get("final_answer") is not None
        assert "15%" in parsed["final_answer"]
    
    @pytest.mark.asyncio
    async def test_agent_executes_tool(self):
        """Test agent executes tool and gets observation"""
        agent = AnalystAgent()
        
        # Execute portfolio_reader tool
        result = await agent._execute_tool(
            "portfolio_reader",
            {
                "operation": "get_holdings_summary",
                "portfolio": {
                    "holdings": [
                        {"symbol": "TCS", "currentValue": 100000},
                    ]
                },
            }
        )
        
        # Should return observation dict
        assert isinstance(result, dict)
    
    @pytest.mark.asyncio
    async def test_agent_handles_unknown_tool(self):
        """Test agent handles unknown tool gracefully"""
        agent = AnalystAgent()
        
        result = await agent._execute_tool("unknown_tool", {})
        
        assert "error" in result
        assert result["error"] is True


class TestAgentMaxIterations:
    """Tests for agent iteration limits"""
    
    @pytest.mark.asyncio
    async def test_agent_respects_max_iterations(self):
        """Test agent stops after max iterations"""
        agent = AnalystAgent()
        agent.max_iterations = 3
        
        agent.llm = AsyncMock()
        agent.llm.generate_with_tools = AsyncMock(return_value={
            "thought": "I need more information",
            "action": "portfolio_reader",
            "action_input": {"operation": "get_holdings_summary", "portfolio": {"holdings": []}},
        })
        
        result = await agent.run("Analyze portfolio", context={})
        
        # Should stop at max iterations
        assert agent.llm.generate_with_tools.await_count == agent.max_iterations
        assert result.metadata["synthesized"] is True

    @pytest.mark.asyncio
    async def test_agent_surfaces_provider_errors(self):
        agent = AnalystAgent()
        agent.llm = AsyncMock()
        agent.llm.generate_with_tools.return_value = {"error": "Ollama timed out"}

        result = await agent.run("Analyze portfolio")

        assert result.success is False
        assert "Ollama timed out" in result.error
        assert agent.llm.generate_with_tools.await_count == 1

    @pytest.mark.asyncio
    async def test_invalid_json_retries_without_executing_or_accepting_invented_answer(self):
        agent = AnalystAgent()
        agent.llm = AsyncMock()
        agent.llm.generate_with_tools.side_effect = [
            {"action": "financial_calculator", "final_answer": "Invented", "error": "Invalid Action Input", "error_type": "invalid_action_input"},
            {"action": "financial_calculator", "action_input": {"calculation": "portfolio_value", "data": {"holdings": []}}},
            {"final_answer": "Calculated"},
        ]

        result = await agent.run("Analyze portfolio")

        assert result.success is True
        assert result.answer == "Calculated"
        assert len(result.steps) == 2
        assert result.steps[0].observation["error"] is False
        retry_prompt = agent.llm.generate_with_tools.await_args_list[1].kwargs["prompt"]
        assert "invalid JSON" in retry_prompt
        followup_prompt = agent.llm.generate_with_tools.await_args_list[2].kwargs["prompt"]
        assert '"calculation": "portfolio_value"' in followup_prompt
        assert '"error": false' in followup_prompt
        assert "Invented" not in followup_prompt

    @pytest.mark.asyncio
    async def test_invalid_json_retries_are_bounded_and_fail_explicitly(self):
        agent = AnalystAgent()
        agent.llm = AsyncMock()
        agent.llm.generate_with_tools.return_value = {
            "error": "Invalid Action Input: invalid JSON",
            "error_type": "invalid_action_input",
        }

        result = await agent.run("Analyze portfolio")

        assert result.success is False
        assert "retry limit reached" in result.error
        assert agent.llm.generate_with_tools.await_count == 3
        assert result.steps == []

    @pytest.mark.asyncio
    async def test_real_parser_recovers_from_invalid_json_response(self):
        llm = OllamaClient()
        llm.generate = AsyncMock(side_effect=[
            "Thought: Calculate\nAction: financial_calculator\n"
            "Action Input: {'calculation': 'portfolio_value'}\n"
            "Final Answer: Invented",
            'Thought: Calculate\nAction: financial_calculator\n'
            'Action Input: {"calculation": "portfolio_value", "data": {"holdings": []}}',
            "Thought: Done\nAction: None\nFinal Answer: Calculated",
        ])
        agent = AnalystAgent(llm=llm)
        try:
            result = await agent.run("Analyze portfolio")
        finally:
            await llm.close()

        assert result.success is True
        assert result.answer == "Calculated"
        assert len(result.steps) == 2
        assert result.steps[0].action_input["calculation"] == "portfolio_value"
        assert result.steps[0].observation["error"] is False

    @pytest.mark.asyncio
    @pytest.mark.parametrize("final_answer", [None, "Invented analysis"])
    async def test_agent_does_not_report_success_after_all_tool_calls_fail(self, final_answer):
        agent = AnalystAgent()
        agent.max_iterations = 2
        agent.llm = AsyncMock()
        failed_action = {"action": "Perform a web search", "action_input": {}}
        agent.llm.generate_with_tools.side_effect = [
            failed_action,
            {"final_answer": final_answer} if final_answer else failed_action,
        ]

        result = await agent.run("Analyze portfolio")

        assert result.success is False
        assert "All tool calls failed" in result.error
        assert agent.state == AgentState.ERROR

    @pytest.mark.asyncio
    async def test_agent_can_recover_after_failed_tool_call(self):
        agent = AnalystAgent()
        agent.llm = AsyncMock()
        agent.llm.generate_with_tools.side_effect = [
            {"action": "unknown_tool", "action_input": {}},
            {
                "action": "portfolio_reader",
                "action_input": {"operation": "get_holdings_summary", "portfolio": {"holdings": []}},
            },
            {"final_answer": "Portfolio analyzed"},
        ]

        result = await agent.run("Analyze portfolio")

        assert result.success is True
        assert result.steps[1].observation["error"] is False

    @pytest.mark.asyncio
    async def test_agent_without_observations_or_answer_fails(self):
        agent = AnalystAgent()
        agent.max_iterations = 1
        agent.llm = AsyncMock()
        agent.llm.generate_with_tools.return_value = {"thought": "Still thinking"}

        result = await agent.run("Analyze portfolio")

        assert result.success is False
        assert "without observations or a final answer" in result.error
