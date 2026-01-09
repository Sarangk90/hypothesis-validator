# Hypothesis Validator - Project Context

## What We're Building

A multi-agent hypothesis validation system using **Claude Agent SDK** that stress-tests business ideas across 5 dimensions: Market, Technical, Financial, Competitive, and Devil's Advocate.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                         USER INPUT                               │
│              (Business hypothesis / Product narrative)           │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                      ORCHESTRATOR                                │
│  • Parses hypothesis                                            │
│  • Routes to validation agents                                  │
│  • Tracks confidence gaps                                       │
│  • Triggers deep-dives on low-confidence areas                  │
│  • Synthesizes final verdict                                    │
└─────────────────────────────────────────────────────────────────┘
                                │
        ┌───────────┬───────────┼───────────┬───────────┐
        ▼           ▼           ▼           ▼           ▼
   ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
   │ MARKET  │ │TECHNICAL│ │FINANCIAL│ │COMPETI- │ │ DEVIL'S │
   │VALIDATOR│ │VALIDATOR│ │VALIDATOR│ │  TIVE   │ │ADVOCATE │
   └─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘
        │           │           │           │           │
        └───────────┴───────────┼───────────┴───────────┘
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                      EVIDENCE STORE                              │
│  ValidationState with scores, evidence, gaps, verdict           │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                    REPORT GENERATOR                              │
│  Markdown report with verdict, analysis, risks, next steps      │
└─────────────────────────────────────────────────────────────────┘
```

## Key Design Decisions

1. **Market-first weighting**: Market dimension gets 35% weight (user's preference)
2. **Iterative deep-dives**: If confidence < 0.7, automatically deep-dive on that dimension
3. **Evidence-based**: Every claim MUST have a source URL (enforced via hooks)
4. **Devil's Advocate runs last**: Needs all other findings to attack

## Tech Stack

- Python 3.11+
- claude-agent-sdk (latest)
- pydantic v2 (data models)
- rich (CLI output)
- anyio (async)

---

## Project Structure

```
hypothesis-validator/
├── CLAUDE.md                    # This file
├── pyproject.toml
├── .env.example
├── README.md
├── src/
│   └── hypothesis_validator/
│       ├── __init__.py
│       ├── main.py              # CLI entry point
│       ├── orchestrator.py      # Main orchestration logic
│       ├── state.py             # Pydantic models for state
│       ├── tools.py             # Custom MCP tools
│       ├── agents/
│       │   ├── __init__.py
│       │   ├── base.py          # Base validator class
│       │   ├── market.py
│       │   ├── technical.py
│       │   ├── financial.py
│       │   ├── competitive.py
│       │   └── devil.py
│       ├── prompts/
│       │   ├── __init__.py
│       │   ├── market.py
│       │   ├── technical.py
│       │   ├── financial.py
│       │   ├── competitive.py
│       │   ├── devil.py
│       │   └── report.py
│       ├── hooks/
│       │   ├── __init__.py
│       │   └── quality.py       # Evidence validation hooks
│       └── report/
│           ├── __init__.py
│           └── generator.py
├── examples/
│   └── example_hypothesis.py    # Example hypothesis for testing
└── outputs/                     # Generated reports
```

---

## Data Models (state.py)

### Evidence
```python
class Evidence(BaseModel):
    claim: str
    source_url: str  # Must be valid URL
    source_type: Literal["research_report", "news", "forum", "company_blog", "government", "analyst", "github", "job_posting"]
    trust_score: float  # 0.0-1.0
    extracted_at: datetime
    supports_hypothesis: bool
    dimension: str
    quote: str | None = None  # Max 200 chars
```

### DimensionScore
```python
class DimensionScore(BaseModel):
    dimension: str
    score: float  # 1.0-10.0
    confidence: float  # 0.0-1.0
    evidence_count: int
    key_finding: str
    risks: list[str]
    opportunities: list[str]
    gaps_identified: list[str] = []
```

### Gap
```python
class Gap(BaseModel):
    description: str
    dimension: str
    priority: Literal["high", "medium", "low"]
    suggested_queries: list[str]
    resolved: bool = False
```

### Verdict
```python
class Verdict(str, Enum):
    STRONG_GO = "strong_go"
    CONDITIONAL_GO = "conditional_go"
    NEEDS_MORE_DATA = "needs_more_data"
    WEAK_NO = "weak_no"
    STRONG_NO = "strong_no"
```

### ValidationState
```python
class ValidationState(BaseModel):
    hypothesis: str
    hypothesis_structured: dict | None = None
    scores: dict[str, DimensionScore] = {}
    evidence: list[Evidence] = []
    gaps: list[Gap] = []
    iteration: int = 0
    max_iterations: int = 3
    verdict: Verdict | None = None
    created_at: datetime
    completed_at: datetime | None = None

    def lowest_confidence_dimension(self) -> str | None:
        """Returns dimension with lowest confidence"""
        
    def weighted_score(self) -> float:
        """Calculate weighted average:
        - market: 0.35
        - technical: 0.20
        - financial: 0.15
        - competitive: 0.15
        - devil_advocate: 0.15 (INVERTED - high score = bad)
        """
        
    def unresolved_gaps(self) -> list[Gap]:
        """Gaps where resolved=False"""
        
    def should_continue_iteration(self) -> bool:
        """True if iteration < max AND any confidence < 0.7"""
```

---

## Custom MCP Tools (tools.py)

Use `@tool` decorator from claude_agent_sdk:

### record_evidence
- Records a piece of evidence with source URL
- Input: claim, source_url, source_type, trust_score, supports_hypothesis, dimension, quote
- Validates URL format
- Adds to ValidationState.evidence

### score_dimension
- Submits final score for a validation dimension
- Input: dimension, score (1-10), confidence (0-1), key_finding, risks, opportunities, evidence_count
- Creates DimensionScore and adds to state

### identify_gap
- Flags area needing more investigation
- Input: gap_description, dimension, priority, suggested_queries
- Creates Gap and adds to state

### request_deep_dive
- Requests orchestrator to investigate topic deeper
- Input: topic, dimension, specific_questions, reason
- Logged for orchestrator pickup

Create `create_validator_mcp_server(state: ValidationState)` that returns SDK MCP server with all tools.

---

## Agent Prompts

### Market Validator
Focus areas:
- TAM/SAM/SOM from analyst reports (Gartner, Forrester, IDC)
- Pain point validation (Reddit, HN, Twitter complaints)
- Buyer identification (who writes the check)
- Timing analysis (why now?)
- Demand signals (Google Trends, VC investment, job postings)

Rules:
- EVERY claim must use record_evidence with valid URL
- Be SKEPTICAL - assume hypothesis is wrong until proven
- Score conservatively (7 = strong evidence, 8+ needs multiple sources)

### Technical Validator
Focus areas:
- Core feasibility with current tech
- Architecture patterns from similar systems
- Integration complexity (APIs, connectors)
- Technical risks and lessons from similar projects
- Build vs buy analysis
- MVP timeline estimation

### Financial Validator
Focus areas:
- Pricing research from competitors (G2, Capterra)
- Unit economics (CAC, LTV estimates)
- Competitive pricing pressure
- Revenue model viability
- Funding requirements

### Competitive Intelligence
Focus areas:
- Direct competitors (exact same problem)
- Indirect competitors (adjacent, could expand)
- Big Tech threat (could they add this?)
- Recent startup activity (Crunchbase, funding news)
- Defensibility analysis (moats, lock-in)

### Devil's Advocate
RUNS LAST - needs all other findings to attack.

Focus areas:
- Assumption assassination (list and attack every assumption)
- Pre-mortem (write failure post-mortem from 2 years out)
- Counter-evidence for every positive finding
- Timing attacks (why now might be wrong)
- Execution risks
- Black swan identification

Scoring is INVERTED:
- High score (8-10) = Many failure modes found = BAD for hypothesis
- Low score (1-3) = Robust against attacks = GOOD for hypothesis

---

## Orchestrator Logic

```python
class HypothesisValidator:
    async def run(self):
        # Phase 1: Initial sweep (all agents except devil)
        for agent in [market, technical, financial, competitive]:
            await agent.run()
        
        # Run devil's advocate last
        await devil_agent.run()
        
        # Phase 2: Deep dives on low-confidence areas
        while should_continue_iteration():
            lowest = lowest_confidence_dimension()
            if confidence >= 0.7:
                break
            await agents[lowest].run(deep_dive_focus=gaps)
        
        # Calculate verdict
        verdict = calculate_verdict()
        
        # Generate report
        report = await report_generator.generate()
        
        return report, state
```

Verdict calculation:
- weighted >= 7.0 AND devil <= 4.0 → STRONG_GO
- weighted >= 6.0 AND devil <= 6.0 → CONDITIONAL_GO
- weighted >= 5.0 OR many gaps → NEEDS_MORE_DATA
- weighted >= 3.5 → WEAK_NO
- else → STRONG_NO

---

## Quality Hooks (hooks/quality.py)

### validate_evidence_has_source
- PreToolUse hook for record_evidence
- Deny if source_url missing or invalid format
- Regex: `^https?://[^\s/$.?#].[^\s]*$`

### validate_score_bounds
- PreToolUse hook for score_dimension
- Deny if score not in 1-10 or confidence not in 0-1

### log_all_tool_usage
- Log tool calls for debugging

---

## Report Structure

1. **Executive Summary** - 2-3 sentences + verdict
2. **Verdict Rationale** - Why this verdict, market-first explanation
3. **Dimension Analysis** - Each dimension with score, key finding, evidence, risks
4. **Risk Matrix** - Table with severity, likelihood, mitigation
5. **Confidence Gaps** - What we couldn't validate
6. **Recommended Next Steps** - Week-by-week actions
7. **Kill Criteria** - When to abandon (from Devil's Advocate)
8. **Appendix: Sources** - All URLs used

---

## Example Hypothesis (for testing)

```python
EXAMPLE_HYPOTHESIS = '''
Product: "AI-Powered Recipe Meal Planner"

A mobile app that generates personalized weekly meal plans based on dietary
preferences, ingredient availability, and nutritional goals.

Target Personas:
- Busy professionals (25-45) who want healthy meals
- Parents managing family nutrition
- Fitness enthusiasts tracking macros
- People with dietary restrictions (vegan, gluten-free, etc.)

Core Problem:
People struggle to maintain healthy eating habits due to lack of time for meal
planning, limited recipe ideas, and difficulty balancing nutrition with taste
preferences.

First Wedge: Targeting fitness enthusiasts who already track macros but need
meal planning automation.
'''
```

---

## CLI Usage

```bash
# Validate from string
python -m hypothesis_validator "Your hypothesis here"

# Validate from file
python -m hypothesis_validator hypothesis.txt

# With options
python -m hypothesis_validator hypothesis.txt --max-iterations 5 --confidence 0.8 --output report.md
```

---

## Key Claude Agent SDK Patterns

```python
# Basic query with tools
from claude_agent_sdk import query, ClaudeAgentOptions

async for msg in query(
    prompt="...",
    options=ClaudeAgentOptions(
        allowed_tools=["WebSearch", "WebFetch", "mcp__hypothesis-validator__record_evidence"],
        mcp_servers={"hypothesis-validator": mcp_server},
        max_turns=20
    )
):
    process(msg)

# Custom tool definition
from claude_agent_sdk import tool, create_sdk_mcp_server

@tool("tool_name", "description", {"param": str})
async def my_tool(args):
    return {"content": [{"type": "text", "text": "result"}]}

server = create_sdk_mcp_server(name="my-server", tools=[my_tool])

# Hooks
from claude_agent_sdk import HookMatcher

hooks = {
    "PreToolUse": [
        HookMatcher(matcher="tool_name", hooks=[validate_fn])
    ]
}
```