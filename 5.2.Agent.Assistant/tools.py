"""
Web tools: search the web, and open a page in a real (headless) browser.

Plain functions. agent.py wraps them with @tool so the model can call them.
"""
import time

from ddgs import DDGS
from playwright.sync_api import sync_playwright


def web_search(query, max_results=5):
    """Free web search (no API key). Returns a list of {title, href, body}."""
    for attempt in range(3):  # free search engines sometimes refuse a request: try again
        try:
            return DDGS().text(query, max_results=max_results)
        except Exception:
            if attempt == 2:
                raise  # the third failure goes to the agent (see run_tool in agent.py)
            time.sleep(2)


def browse(url):
    """Open a page and return its visible text. Same as 3.MCP's browser_server."""
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(url, timeout=30_000, wait_until="networkidle")
        text = page.inner_text("body")
        browser.close()
    return text[:8000]  # keep it small: it is sent to the model as tokens
