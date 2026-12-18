# Multi-Agent Market Research and GTM Planning

This project implements four CrewAI agents to plan research, gather source evidence, analyze competitors, and draft a go-to-market (GTM) plan. A local FastMCP server provides web search and page-fetching tools to the Research Agent.


## Project files

| File or folder | Purpose |
| --- | --- |
| `main.py` | Defines the LLM, four agents, research evidence models, CrewAI Flow, and saved outputs. |
| `mcp_server.py` | Defines the FastMCP `search_web` and `fetch_page` tools. |
| `requirements.txt` | Python packages installed with pip. |
| `.env` | Local API keys. |
| `output/` | Most recent run's evidence, research plan, analysis, GTM plan, and run logs. |
| `output_first_run/` | Saved outputs from an earlier run for reference. |
| `screenshots-agent-runs/` | Screenshots captured during CrewAI agent runs. |

## Requirements

- macOS with Python installed
- A Python virtual environment (`venv`)
- An OpenAI API key
- A SerpApi API key


## Setup

Install the dependencies listed in `requirements.txt`:

pip install -r requirements.txt

Create a `.env` file in this folder with your own keys:

```text
OPENAI_API_KEY=your_openai_api_key
SERPAPI_KEY=your_serpapi_api_key
```

## Start the CrewAI workflow

The MCP server and the CrewAI flow run in separate terminals.

### Terminal 1: start the MCP server

```bash
source venv/bin/activate
python mcp_server.py
```

The server listens on `127.0.0.1:8000` and exposes its Streamable HTTP MCP endpoint at `http://127.0.0.1:8000/mcp`.

### Terminal 2: run the CrewAI flow

```bash
source venv/bin/activate
python main.py
```

When prompted, enter a product brief. For example:

```text
Compare CrowdStrike Falcon with SentinelOne Singularity, Microsoft Defender for Endpoint, and Palo Alto Cortex XDR. Research their features, target customers, and public pricing. Cite sources and recommend how a new product could stand out.
```

## Agent workflow

1. **Head Planner** creates research questions from the product brief.
2. **Research Agent** uses the MCP tools to search for sources and fetch relevant pages. Its structured evidence includes a fact, research question, source title, URL, publisher, fetch timestamp, and fetch-verification flag.
3. **Analyst Agent** uses the evidence to produce a competitor comparison, pricing matrix, SWOT, 4P or 7P analysis, and synthesis.
4. **Strategy Agent** drafts a structured GTM plan.
5. **Head Planner** reviews the draft and saves the final GTM plan.

The Flow passes each stage's result to the next stage using CrewAI's `@start` and `@listen` decorators.

## MCP research tools

- `search_web(query, num_results)` searches Google through SerpApi and returns result titles, URLs, and snippets.
- `fetch_page(url)` fetches a public HTTP or HTTPS page, extracts readable text, and returns the page title and metadata.

The Research Agent's evidence is checked against `output/mcp_fetch_log.jsonl`. A source URL must match a page fetched by the MCP tool during the current run or the flow stops instead of saving the evidence as verified.

`fetch_verified` means the source URL was fetched by this MCP server during the run. It does not independently prove that the cited page supports the factual claim; claims and source relevance still need human review.

## Generated outputs

The latest run creates or updates these files in `output/`:

| Output | Contents |
| --- | --- |
| `research_plan.md` | Head Planner's research questions. |
| `research_evidence.json` | Structured evidence returned by the Research Agent, with fetch metadata. |
| `mcp_fetch_log.jsonl` | One JSON record for each page successfully fetched by the MCP server. This log is appended to across runs. |
| `analysis.md` | Competitor and market analysis from the Analyst Agent. |
| `gtm_plan.md` | Reviewed GTM plan from the Head Planner. |
| `run_log.json` | Product brief and elapsed flow time for the latest run. |

The Markdown and JSON deliverables other than the MCP fetch log are overwritten by a later run. `output_first_run/` preserves an earlier run.
