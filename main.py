import json
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel

from crewai import Agent, Flow, LLM
from crewai.flow.flow import listen, start
from crewai.mcp import MCPServerHTTP

load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

# Initialize the LLM
# ---------------------
MODEL_NAME = "gpt-4o-mini"

llm = LLM(
    model=f"openai/{MODEL_NAME}",
    api_key=OPENAI_API_KEY,
    temperature=0,
)

# Points CrewAI to local MCP server created in mcp_server.py
# ---------------------
market_research_mcp = MCPServerHTTP(
    url="http://127.0.0.1:8000/mcp",
    streamable=True,
)


# Init models for research evidence
# ---------------------
class EvidenceItem(BaseModel):
    evidence_id: str
    research_question: str
    fact: str
    source_title: str
    source_url: str
    publisher: str
    accessed_at: str


class ResearchEvidence(BaseModel):
    evidence: list[EvidenceItem]



# Four Agents (Head Planner, Research Agent, Analyst Agent, Strategy Agent)
# ---------------------
head_planner = Agent(
    role="Head Planner",
    goal="Plan the research and review the final GTM document.",
    backstory=(
        "You coordinate market research and GTM work. You turn briefs into "
        "specific research questions and check final deliverables for clarity."
    ),
    llm=llm,
    verbose=True,
)

research_agent = Agent(
    role="Research Agent",
    goal="Find reliable market evidence and record its source.",
    backstory=(
        "You are a careful researcher. Prefer primary and reputable sources. "
        "Use the search and page-fetching tools, cite URLs, and do not invent facts."
    ),
    # Uses web search tools provided by the MarketResearch MCP
    mcps=[market_research_mcp],
    llm=llm,
    verbose=True,
)

analyst_agent = Agent(
    role="Analyst Agent",
    goal="Compare competitors and synthesize the collected evidence.",
    backstory=(
        "You create competitor and pricing comparisons, SWOT, and 4P or 7P "
        "analysis. Mark missing information instead of guessing."
    ),
    llm=llm,
    verbose=True,
)

strategy_agent = Agent(
    role="Strategy Agent",
    goal="Draft a practical, differentiated go-to-market plan.",
    backstory=(
        "You develop target customer profiles, positioning, messaging, "
        "channels, and an actionable launch plan using the supplied analysis."
    ),
    llm=llm,
    verbose=True,
)


# Save outputs from Agents to a file
# ---------------------
def save_output(filename: str, contents: str) -> None:
    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    (output_dir / filename).write_text(contents, encoding="utf-8")


# Testing Agents
# ---------------------
if __name__ == "__main__":
    result = research_agent.kickoff(
        "Use the search tool to find three established inventory "
        "forecasting products for small retailers. Return the product "
        "names and source links."
    )
    print(result.raw)