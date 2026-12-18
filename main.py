import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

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
    recorded_at_utc: str = ""
    fetch_verified: bool = False


class ResearchEvidence(BaseModel):
    evidence: list[EvidenceItem]


# Below is for internal verification that Research Agent only returns evidence from pages fetched by the MCP tool
# ---------------------
# make sure all urls from the log file are normalized to compare against the evidence source_url
def normalize_url(url: str) -> str:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().removeprefix("www.")
    path = parsed.path.rstrip("/")
    return f"{host}{path}"

# used to verify that the source_url in the evidence returned by the Research Agent was actually fetched by the MCP tool
def find_fetched_page(url: str, run_started_at_utc: str) -> dict | None:
    log_path = Path("output/mcp_fetch_log.jsonl")
    if not log_path.exists():
        return None

    target = normalize_url(url)

    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue

        record = json.loads(line)
        if record.get("fetched_at_utc", "") < run_started_at_utc:
            continue

        logged_urls = (
            record.get("requested_url", ""),
            record.get("final_url", ""),
        )
        if any(normalize_url(logged_url) == target for logged_url in logged_urls):
            return record

    return None
# --------------------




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




# The Agent Flow for market research
# ---------------------
class MarketResearchFlow(Flow):
    # start the flow
    @start()

    # Method that asks Head Planner to create a research plan
    def plan_research(self):
        # input brief defined in main call
        prompt = f"""
Product brief:
{self.state["brief"]}

Create 6 to 10 specific research questions covering the market,
competitors, products, pricing, and target customers.
Do not invent market facts.
"""
        result = head_planner.kickoff(prompt)
        # save result to file
        save_output("research_plan.md", result.raw)
        return result.raw

    # Wait for plan_research to finish, then gather evidence using Research Agent
    @listen(plan_research)
    def gather_evidence(self, research_plan):
        # input brief defined in main call and research plan from previous step
        prompt = f"""
Product brief:
{self.state["brief"]}

Research plan:
{research_plan}

Use the MCP search_web tool to find sources, then use fetch_page to inspect
relevant pages. Research CrowdStrike and other leading cybersecurity products.
Prefer primary sources and reputable industry research.

Return evidence records with:
- evidence_id (E1, E2, ...)
- research_question
- fact (one verifiable claim)
- source_title
- source_url (the exact page URL)
- publisher

Only include claims supported by pages you fetched. Do not guess dates or
publisher names.
"""
        # Kick off the Research Agent with the prompt and specify the expected response format
        result = research_agent.kickoff(
            prompt,
            response_format=ResearchEvidence,
        )

        if result.pydantic is None:
            raise RuntimeError("Research Agent did not return structured evidence.")

        # Verify that each evidence item was fetched by the MCP tool and enrich with metadata
        for item in result.pydantic.evidence:
            fetched_page = find_fetched_page(
                item.source_url,
                self.state["run_started_at_utc"],
            )

            if fetched_page is None:
                raise RuntimeError(
                    f"Evidence source was not fetched by the MCP tool: {item.source_url}"
                )

            item.fetch_verified = True
            item.source_title = fetched_page.get("title") or item.source_title
            item.publisher = fetched_page.get("publisher") or item.publisher
            item.recorded_at_utc = fetched_page["fetched_at_utc"]

        # convert response to json and save to file
        evidence_json = result.pydantic.model_dump_json(indent=2)
        save_output("research_evidence.json", evidence_json)
        return evidence_json

    # Wait for gather_evidence to finish, then analyze the market using Analyst Agent
    @listen(gather_evidence)
    def analyze_market(self, evidence_json):
        # input brief defined in main call and evidence_json from previous step
        prompt = f"""
Product brief:
{self.state["brief"]}

Research evidence:
{evidence_json}

Create:
1. A competitor comparison table.
2. A pricing matrix. Write "Not found" where evidence is missing.
3. A SWOT analysis.
4. A 4P or 7P analysis.
5. A short synthesis of opportunities and threats.

Cite evidence IDs beside factual claims, such as [E2].
Do not add unsupported claims.
"""
        # Kick off the Analyst Agent with the prompt and save to file
        result = analyst_agent.kickoff(prompt)
        save_output("analysis.md", result.raw)
        return result.raw

    # Wait for analyze_market to finish, then draft the GTM plan using Strategy Agent
    @listen(analyze_market)
    # input brief defined in main call and analysis from previous step
    def draft_gtm_plan(self, analysis):
        prompt = f"""
Product brief:
{self.state["brief"]}

Market analysis:
{analysis}

Draft a GTM plan with:
1. Executive summary
2. Ideal customer profiles
3. Customer problem and value proposition
4. Positioning and messaging
5. Recommended channels
6. Phased launch plan with actions
7. Success metrics
8. Risks and mitigations
9. Research gaps and assumptions

Cite evidence IDs beside factual market claims.
Label recommendations and assumptions clearly.
"""
        # Kick off the Strategy Agent with the prompt and save to file
        result = strategy_agent.kickoff(prompt)
        return result.raw

    # Wait for draft_gtm_plan to finish, then review the final GTM plan using Head Planner
    @listen(draft_gtm_plan)
    def review_final_plan(self, draft):
        # input brief defined in main call and draft GTM plan from previous step
        prompt = f"""
Review this GTM plan for clarity and completeness. Keep existing evidence
citations. Do not add unsupported market facts.

Product brief:
{self.state["brief"]}

Draft:
{draft}
"""
        # Kick off the Head Planner with the prompt and save to file
        result = head_planner.kickoff(prompt)
        save_output("gtm_plan.md", result.raw)
        return result.raw



# Main function to run the MarketResearchFlow
# ---------------------
def main():
    # Prompt user for product brief
    brief = input("Describe the product and target market:\n> ").strip()
    if not brief:
        raise ValueError("Enter a product brief before starting.")

    # Create output directory if it doesn't exist
    Path("output").mkdir(exist_ok=True)

    # Run the MarketResearchFlow with the provided brief
    flow = MarketResearchFlow()
    flow.state["brief"] = brief
    flow.state["run_started_at_utc"] = datetime.now(timezone.utc).isoformat()

    # Measure execution time
    start_time = time.perf_counter()
    final_plan = flow.kickoff()
    elapsed_seconds = round(time.perf_counter() - start_time, 1)

    # Save the brief and elapsed time to a JSON file
    Path("output/run_log.json").write_text(
        json.dumps(
            {
                "brief": brief,
                "elapsed_seconds": elapsed_seconds,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"\nFinished in {elapsed_seconds} seconds.")
    print("\n=== FINAL GTM PLAN ===\n")
    print(final_plan)

# Run the main function if this script is executed directly
# ---------------------
if __name__ == "__main__":
    main()