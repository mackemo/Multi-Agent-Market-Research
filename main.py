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


# SerpAPI for Google Search
# ---------------------
class SearchInput(BaseModel):
    query: str = Field(description="A focused market research search query")


class SerpApiSearchTool(BaseTool):
    name: str = "serpapi_google_search"
    description: str = (
        "Search Google and return result titles, links, and snippets."
    )
    args_schema: type[BaseModel] = SearchInput

    def _run(self, query: str) -> str:
        # search Google using SerpAPI
        client = serpapi.Client(api_key=os.environ["SERPAPI_KEY"])
        results = client.search({"engine": "google", "q": query})

        organic_results = results.get("organic_results", [])[:5]

        return json.dumps(
            [
                {
                    "title": item.get("title"),
                    "url": item.get("link"),
                    "snippet": item.get("snippet"),
                }
                for item in organic_results
            ],
            indent=2,
        )




# Four Agents (Head Planner, Research Agent, Analyst Agent, Strategy Agent)
# ---------------------
head_planner = Agent(
    role="Head Planner",
    goal="Turn the project brief into a clear research plan and coordinate the work.",
    backstory=(
        "You lead market research and go-to-market projects. "
        "You turn broad requests into focused questions and clear deliverables."
    ),
    llm=llm
)

research_agent = Agent(
    role="Research Agent",
    goal="Find reliable evidence about the market, competitors, and pricing.",
    backstory=(
        "You are a careful market researcher. You prefer primary and reputable "
        "sources, include source links, and flag information you cannot verify."
    ),
    tools=[SerpApiSearchTool()],
    llm=llm
)

analyst_agent = Agent(
    role="Analyst Agent",
    goal="Compare competitors and make sense of the collected research.",
    backstory=(
        "You are a market analyst. You create competitor and pricing comparisons "
        "and synthesize findings using SWOT and 4P or 7P analysis. "
        "You do not fill gaps with guesses."
    ),
    llm=llm
)

strategy_agent = Agent(
    role="Strategy Agent",
    goal="Draft a practical, differentiated go-to-market plan from the research.",
    backstory=(
        "You are a product marketing strategist. You develop target customer "
        "profiles, positioning, messaging, channel recommendations, and launch plans."
    ),
    llm=llm
)

# Testing Agents
# ---------------------
if __name__ == "__main__":
    result = research_agent.kickoff(
        "Use the search tool to find three established inventory "
        "forecasting products for small retailers. Return the product "
        "names and source links."
    )
    print(result.raw)