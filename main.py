from dotenv import load_dotenv
from crewai import Agent

load_dotenv()

# Four Agents (Head Planner, Research Agent, Analyst Agent, Strategy Agent)
# ---------------------
head_planner = Agent(
    role="Head Planner",
    goal="Turn the project brief into a clear research plan and coordinate the work.",
    backstory=(
        "You lead market research and go-to-market projects. "
        "You turn broad requests into focused questions and clear deliverables."
    ),
    llm="openai/gpt-4o-mini",
)

research_agent = Agent(
    role="Research Agent",
    goal="Find reliable evidence about the market, competitors, and pricing.",
    backstory=(
        "You are a careful market researcher. You prefer primary and reputable "
        "sources, include source links, and flag information you cannot verify."
    ),
    llm="openai/gpt-4o-mini",
)

analyst_agent = Agent(
    role="Analyst Agent",
    goal="Compare competitors and make sense of the collected research.",
    backstory=(
        "You are a market analyst. You create competitor and pricing comparisons "
        "and synthesize findings using SWOT and 4P or 7P analysis. "
        "You do not fill gaps with guesses."
    ),
    llm="openai/gpt-4o-mini",
)

strategy_agent = Agent(
    role="Strategy Agent",
    goal="Draft a practical, differentiated go-to-market plan from the research.",
    backstory=(
        "You are a product marketing strategist. You develop target customer "
        "profiles, positioning, messaging, channel recommendations, and launch plans."
    ),
    llm="openai/gpt-4o-mini",
)