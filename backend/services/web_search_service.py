
import json
import logging
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from urllib.parse import urlparse

# Loading config also loads the project's .env file.
from backend.config import PROJECT_ROOT

logger = logging.getLogger(__name__)

TAVILY_API_URL = "https://api.tavily.com/search"
REQUEST_TIMEOUT = 30


def search_web(
    query: str,
    max_results: int = 5,
    topic: str = "general",
    search_depth: str = "basic"
):
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if not 1 <= max_results <= 10:
        raise ValueError("max_results must be between 1 and 10.")

    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
        raise RuntimeError("TAVILY_API_KEY is missing from .env.")

    payload = {
        "query": query.strip(),
        "topic": topic,
        "search_depth": search_depth,
        "max_results": max_results,
        "include_answer": False,
        "include_raw_content": True
    }

    request = Request(
        TAVILY_API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            data = json.loads(response.read().decode("utf-8"))

    except HTTPError as error:
        if error.code == 401:
            raise RuntimeError("Tavily API authentication failed.") from None
        if error.code == 429:
            raise RuntimeError("Tavily API usage limit reached.") from None

        raise RuntimeError(
            f"Tavily request failed: HTTP {error.code}"
        ) from None

    except (URLError, TimeoutError):
        raise RuntimeError(
            "Could not connect to Tavily."
        ) from None

    results = []

    for item in data.get("results", []):
        url = item.get("url")

        if not url:
            continue

        parsed_url = urlparse(url)

        if parsed_url.scheme not in ("http", "https"):
            continue

        results.append({
            "title": item.get("title", "Untitled"),
            "url": url,
            "domain": parsed_url.netloc,
            "content": item.get("content", ""),
            "raw_content": item.get("raw_content"),
            "score": item.get("score", 0.0),
            "published_date": item.get("published_date")
        })

    return {
        "query": query.strip(),
        "total_results": len(results),
        "results": results,
        "response_time": data.get("response_time")
    }
