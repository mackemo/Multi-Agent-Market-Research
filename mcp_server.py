import os
from urllib.parse import urlparse

import requests
import serpapi
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from fastmcp import FastMCP


load_dotenv()

SERPAPI_KEY = os.getenv("SERPAPI_KEY")

mcp = FastMCP("MarketResearch")

# Seacrh web tool using query
# -----------------------
@mcp.tool()
def search_web(query: str, num_results: int = 5) -> dict:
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

    # return title and page text
    return {
        "url": url,
        "title": title,
        "text": page_text[:12000],
    }

# Run the MCP server
# -----------------------
if __name__ == "__main__":
    mcp.run(
        transport="http",
        host="127.0.0.1",
        port=8000,
    )