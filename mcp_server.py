import json
import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
import serpapi
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from fastmcp import FastMCP


load_dotenv()

SERPAPI_KEY = os.getenv("SERPAPI_KEY")

mcp = FastMCP("MarketResearch")

# Define top-tier and vendor domains for classification
# -----------------------
TOP_TIER_DOMAINS = {
    "reuters.com",
    "apnews.com",
    "bloomberg.com",
    "ft.com",
    "wsj.com",
    "economist.com",
    "gartner.com",
    "forrester.com",
    "mckinsey.com",
    "bcg.com",
    "bain.com",
}

VENDOR_DOMAINS = {
    "crowdstrike.com",
    "microsoft.com",
    "sentinelone.com",
    "paloaltonetworks.com",
    "sophos.com",
    "trendmicro.com",
    "broadcom.com",
    "trellix.com",
    "eset.com",
    "bitdefender.com",
}

# Below is for prioritizing search results
# ----------------------
# check if a host matches a domain
def domain_matches(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)

# classify source based on domain
def classify_source(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()

    if any(domain_matches(host, domain) for domain in TOP_TIER_DOMAINS):
        return "top_tier"

    if (
        host.endswith(".gov")
        or host.endswith(".edu")
        or host == "sec.gov"
        or domain_matches(host, "sec.gov")
        or any(domain_matches(host, domain) for domain in VENDOR_DOMAINS)
    ):
        return "primary"

    return "other"

# log fetched page metadata to a JSON file
def log_fetched_page(record: dict) -> None:
    output_dir = Path("output")
    output_dir.mkdir(parents=True, exist_ok=True)

    log_path = output_dir / "mcp_fetch_log.jsonl"
    with log_path.open("a", encoding="utf-8") as log_file:
        log_file.write(json.dumps(record) + "\n")
# ----------------------


        

# Seacrh web tool using query
# -----------------------
@mcp.tool()
def search_web(query: str, num_results: int = 5) -> dict:
    """Search Google using SerpApi and return result titles, URLs, and snippets."""
    # search Google using SerpAPI
    client = serpapi.Client(api_key=SERPAPI_KEY)
    results = client.search({
        "engine": "google",
        "q": query,
        "num": min(max(num_results, 1), 10),
    })

    if "error" in results:
        raise RuntimeError(results["error"])

    rows = results.get("organic_results", [])[:num_results]
    # return title, url, snippet
    return {
        "query": query,
        "results": [
            {
                "title": row.get("title", ""),
                "url": row.get("link", ""),
                "snippet": row.get("snippet", ""),
            }
            # grabs snippet from each search result
            for row in rows
        ],
    }

# Fetch page tool
# -----------------------
@mcp.tool()
def fetch_page(url: str) -> dict:
    """Fetch a public webpage and return its readable text and source metadata."""
    # check if url is valid)
    parsed_url = urlparse(url)
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        raise ValueError("Provide a complete http or https URL.")

    # fetch the page content from search results url
    response = requests.get(
        url,
        headers={"User-Agent": "MarketResearchCapstone/1.0"},
        timeout=20,
    )
    response.raise_for_status()

    # remove unecessary metadata
    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "noscript"]):
        tag.decompose()

    title = soup.title.get_text(strip=True) if soup.title else ""
    page_text = soup.get_text(" ", strip=True)

    # log the fetched page metadata
    fetched_at_utc = datetime.now(timezone.utc).isoformat()
    final_url = response.url
    publisher = urlparse(final_url).hostname or ""

    log_fetched_page({
        "requested_url": url,
        "final_url": final_url,
        "title": title,
        "publisher": publisher,
        "fetched_at_utc": fetched_at_utc,
    })

    # return title and page text
    return {
        "url": final_url,
        "title": title,
        "text": page_text[:12000],
        "publisher": publisher,
        "fetched_at_utc": fetched_at_utc,
    }

# Run the MCP server
# -----------------------
if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="127.0.0.1",
        port=8000,
    )