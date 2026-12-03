# InvestWise AI Service - Codebase Architecture Summary

## Executive Summary
The AI service is a **multi-agent orchestrator system** that uses Ollama LLM for portfolio analysis. It implements a **ReAct pattern** (Reasoning + Acting) with specialized agents and tools. Currently, **web search/Serper integration is NOT implemented** - only the API key configuration placeholder exists.

---

## 1. CURRENT AGENTS (src/agents/)

### **BaseAgent** (base_agent.py) - Abstract Base Class
- Implements the **ReAct pattern** (Think → Act → Observe → Repeat)
- Manages agent execution loop with up to 10 iterations
- Tracks execution state: `IDLE → THINKING → ACTING → COMPLETED/ERROR`
- Provides framework for tool calling and LLM integration
- Returns `AgentResult` with steps, success status, and metadata

### **AnalystAgent** (analyst_agent.py)
**Purpose:** Calculate portfolio metrics and performance analysis
**Capabilities:**
- Portfolio value calculation
- Allocation percentage analysis
- Profit/loss analysis
- Sector weight distribution
- Concentration risk measurement
- Asset performance ranking (winners/losers)

**Tools Used:**
- `financial_calculator` - Performs calculations
- `portfolio_reader` - Extracts portfolio data

**Max Iterations:** 8

**Output:** Portfolio metrics, allocation analysis, top/bottom performers

### **RiskAgent** (risk_agent.py)
**Purpose:** Risk assessment and diversification analysis
**Capabilities:**
- Risk score calculation (0-10 scale)
- Diversification evaluation (0-10 scale)
- Sector concentration analysis
- Risk level classification (low/medium/high)
- Risk factor identification
- Mitigation recommendations

**Tools Used:**
- `financial_calculator` - Risk calculations
- `portfolio_reader` - Portfolio data extraction

**Max Iterations:** 6

**Output:** Risk scores, diversification metrics, risk factors

### **Orchestrator** (orchestrator.py)
**Purpose:** Coordinates multi-agent workflow
**Workflow:**
1. Runs `AnalystAgent` and `RiskAgent` in parallel (async)
2. Aggregates results from both agents
3. Generates individual holding analysis
4. Synthesizes recommendations
5. Creates executive summary
6. Returns unified `AnalysisOutput` with all analysis

**Parallelization:** Yes (asyncio.gather)

---

## 2. CURRENT TOOLS (src/tools/)

### **BaseTool** (base_tool.py) - Abstract Base Class
- Abstract interface for all tools
- Provides schema generation for LLM prompts
- Implements error handling with `ToolResult`
- Status tracking: `SUCCESS`, `ERROR`, `PARTIAL`
- Parameter validation framework

### **FinancialCalculatorTool** (calculator_tool.py)
**Name:** `financial_calculator`
**Purpose:** Perform financial calculations on portfolio data

**Available Calculations:**
1. **portfolio_value** - Total portfolio value sum
2. **allocation_percentages** - Weight of each holding
3. **profit_loss** - P&L for holdings
4. **sector_weights** - Sector allocation percentages
5. **concentration_risk** - Portfolio concentration measure (Herfindahl index)
6. **basic_stats** - Mean, std dev, quartiles

**Required Parameters:**
- `calculation` (string) - Type of calculation
- `data` (object) - Holdings/portfolio data

**Status:** Operational with parameter validation

### **PortfolioAnalysisTool** (portfolio_tool.py)
**Name:** `portfolio_reader`
**Purpose:** Extract and analyze portfolio data structure

**Available Operations:**
1. **get_holdings_summary** - Summary of all holdings
2. **get_sector_breakdown** - Sector-wise breakdown
3. **get_top_holdings** - Top N holdings by value (default: 5)
4. **get_asset_type_breakdown** - Breakdown by asset type
5. **identify_risks** - Identify potential risks

**Required Parameters:**
- `operation` (string) - Operation to perform
- `portfolio` (object) - Portfolio data dictionary
- `top_n` (integer, optional) - Number of holdings to return

**Status:** Operational with error handling

---

## 3. WEB SEARCH / SERPER INTEGRATION STATUS

### **Current State: NOT IMPLEMENTED**
✗ No actual Serper integration in codebase
✗ No web search tool
✗ No API calls to external services

### **Configuration Placeholder Only:**
**File:** `src/config/settings.py`
```python
# Optional: Serper API for web search
serper_api_key: str = ""  # Declared but unused
```

**Environment Files:**
- `.env.example` - Has `SERPER_API_KEY=your-serper-api-key`
- `.env` - Has `SERPER_API_KEY=your-serper-api-key`

### **Search Results:**
- `src/` directory: **0 imports of Serper**
- `src/` directory: **0 references to web search**
- `src/` directory: **0 HTTP client usage** (only for Ollama)
- **No request library imported** (httpx imported for Ollama only)

---

## 4. ORCHESTRATOR ARCHITECTURE DETAILS

**Location:** [src/agents/orchestrator.py](src/agents/orchestrator.py#L1)

**Key Elements:**
- Instantiates `AnalystAgent` and `RiskAgent` in `__init__`
- Uses `get_ollama_client()` for LLM access
- Async execution pattern (async/await)

**Multi-Agent Workflow:**
```
Input Portfolio
    ↓
[Runs in parallel]
├── AnalystAgent → Portfolio Metrics
└── RiskAgent → Risk Assessment
    ↓
Merge Results
    ↓
_analyze_holdings() → Individual holding analysis
    ↓
Generate Recommendations
    ↓
Create Executive Summary
    ↓
AnalysisOutput (unified result)
```

---

## 5. PORTFOLIO ANALYSIS TYPES

### **Performed by AnalystAgent:**
1. Portfolio composition analysis
2. Performance metrics (total value, P&L)
3. Return calculations
4. Allocation percentages
5. Sector distribution
6. Concentration measurements
7. Winner/loser identification
8. Performance ranking

### **Performed by RiskAgent:**
1. Concentration risk scoring
2. Diversification evaluation
3. Sector imbalance assessment
4. Risk factor identification
5. Risk-based recommendations
6. Asset type diversification

### **Output by Orchestrator:**
1. Combined metrics
2. Individual holding analysis
3. Risk assessment
4. Recommendations
5. Executive summary

---

## 6. DATA STRUCTURES & MODELS

**Location:** [src/models/schemas.py](src/models/schemas.py#L1)

**Analysis Output:** `AnalysisOutput`
- Portfolio metrics
- Risk assessment
- Holdings analysis
- Recommendations
- Summary

**Enumerations:**
- **AssetType:** stock, mutual_fund, etf, bond, crypto, other
- **Sentiment:** bullish, bearish, neutral
- **Recommendation:** strong_buy, buy, hold, sell, strong_sell
- **RiskLevel:** low, moderate, high, very_high
- **Priority:** low, medium, high

---

## 7. WHAT WOULD BE NEEDED FOR SERPER/GOOGLE INTEGRATION

### **New Tool to Add: WebSearchTool**

**File to Create:** `src/tools/web_search_tool.py`

**Implementation Requirements:**
1. Extend `BaseTool` class
2. Make HTTP requests to Serper API
3. Parse search results
4. Filter relevant financial data
5. Return structured results

**Key Features Needed:**
```python
class WebSearchTool(BaseTool):
    name = "web_search"
    
    def execute(self, query: str = None, 
                symbol: str = None, 
                search_type: str = "news") -> ToolResult:
        # Query validation
        # Serper API call with serper_api_key from settings
        # Result parsing and structuring
        # Return ToolResult with status
```

**Search Types to Support:**
- Company news
- Earnings reports
- Market analysis
- Sector trends
- Regulatory news
- Analyst updates

**Integration Points:**
1. Add to Analyst/Risk agents' tool list
2. Update system prompts with search instructions
3. Add to orchestrator's analysis pipeline
4. Cache results in Redis (optional)
5. Add rate limiting (asyncio-throttle already available)

**Dependencies Already Available:**
- `httpx` (async HTTP client) - installed
- `aiohttp` (async HTTP library) - installed
- `asyncio-throttle` (rate limiting) - installed
- Settings framework (pydantic) - ready to use

**Example Tool Schema:**
```python
{
    "name": "web_search",
    "description": "Search web for financial news and data",
    "parameters": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search query"},
            "symbol": {"type": "string", "description": "Stock symbol (optional)"},
            "search_type": {
                "type": "string",
                "enum": ["news", "earnings", "analysis", "sector"],
                "description": "Type of search"
            }
        },
        "required": ["query"]
    }
}
```

---

## 8. CURRENT DEPENDENCIES SUMMARY

**Available for HTTP/Async Work:**
- `httpx==0.26.0` - Async HTTP client ✓
- `aiohttp==3.9.1` - Async HTTP library ✓
- `asyncio-throttle==1.0.2` - Rate limiting ✓
- `redis==5.0.1` - Caching capability ✓
- `pydantic==2.5.3` - Data validation ✓

**Not Currently Used:**
- None of these are used for Serper
- Ollama client uses httpx but only for LLM

---

## 9. KEY OBSERVATIONS

### ✓ Architecture Strengths:
1. Clean ReAct pattern implementation
2. Tool-based extensibility
3. Async/parallel execution
4. Proper error handling
5. LLM integration ready

### ⚠️ Current Limitations:
1. Limited to internal calculations only
2. No external data sources
3. No real-time market data
4. No news/sentiment analysis
5. Serper placeholder unused

### 📋 Implementation Priority for Web Search:
1. **High:** Create WebSearchTool
2. **Medium:** Integrate into agents' prompts
3. **Optional:** Add result caching
4. **Optional:** Add rate limiting

---

## 10. FILE STRUCTURE REFERENCE

```
ai-service/src/
├── agents/
│   ├── base_agent.py          ← ReAct pattern implementation
│   ├── analyst_agent.py        ← Performance analysis
│   ├── risk_agent.py           ← Risk assessment
│   ├── orchestrator.py         ← Multi-agent coordination
│   └── __init__.py
├── tools/
│   ├── base_tool.py            ← Tool interface
│   ├── calculator_tool.py      ← Financial calculations
│   ├── portfolio_tool.py       ← Data extraction
│   └── __init__.py
├── config/
│   └── settings.py             ← Config with SERPER_API_KEY
├── models/
│   └── schemas.py              ← Data structures
├── llm/
│   └── ollama_client.py        ← LLM integration
├── consumers/                  ← Kafka consumers
├── producers/                  ← Kafka producers
└── main.py                     ← Entry point
```

---

## CONCLUSION

The AI service has a **solid, extensible architecture** with a multi-agent system using ReAct pattern. It currently performs comprehensive portfolio analysis through two specialized agents (Analyst and Risk) that are orchestrated together. 

**Web search/Serper integration is completely absent** from the implementation, despite having a configuration placeholder. Adding it would be straightforward given the existing architecture and available dependencies.
