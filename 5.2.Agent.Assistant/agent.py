"""
A general-purpose chat agent, like ChatGPT, in one small file.

It is the 2.2 agent (create_agent + @tool) with more tools:
  web_search, browse_page   - the web               (tools.py)
  remember                  - facts about the user  (memory.py, MySQL)
  save_knowledge,
  search_knowledge          - its own knowledge base (retrieval.py, Qdrant)
and it can answer with UI (tables, cards) as well as text (ui.py, A2UI).

Each helper file is plain Python. This file only wraps it as a tool: the
docstring and type hints are what the model sees.

Chat in the terminal: python 5.2.Agent.Assistant/agent.py
Chat in the browser:  see README.md (server.py + the React app in web/)
"""
import os
from typing import Literal

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import ToolCallLimitMiddleware, dynamic_prompt, wrap_tool_call
from langchain.messages import ToolMessage
from langchain.tools import tool

import memory
import retrieval
import tools
import ui

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".env"))

INSTRUCTIONS = """You are a helpful assistant, like ChatGPT.
- For anything recent, or anything you are not sure of, use web_search, then browse_page to read
  the best results. Say which sites you used.
- When the user tells you something new and lasting about themselves (name, job, likes), call
  remember. Skip facts already listed under "What you know about the user".
- When the user asks you to learn or keep something (notes, a document, a web page), store it with
  save_knowledge. Use search_knowledge when a question may be about something stored there.
- Answer in markdown. When a table, a comparison, a list of items or a card makes the answer
  clearer, show it in one A2UI block, with a sentence or two of text around it (do not repeat the
  block's content as text). For short or simple answers, use text only."""


@tool
def web_search(query: str) -> list:
    """Search the web. Returns titles, links and short snippets."""
    return tools.web_search(query)


@tool
def browse_page(url: str) -> str:
    """Open a web page and return its text."""
    return tools.browse(url)


@tool
def remember(fact: str) -> str:
    """Save a lasting fact about the user, e.g. "The user's name is Asha". It is shown to you in every future chat."""
    memory.save_fact(fact)
    return "Saved."


@tool
def save_knowledge(text: str, source: str) -> str:
    """Store text in your knowledge base so you can find it later. source says where it came from (a URL, "user notes", ...)."""
    return f"Stored {retrieval.add(text, source)} chunks."


@tool
def search_knowledge(query: str, mode: Literal["dense", "sparse", "hybrid"] = "hybrid") -> list:
    """Search your knowledge base. mode: "dense" matches meaning, "sparse" matches exact words
    (names, codes, rare terms), "hybrid" (the default) combines both."""
    return retrieval.search(query, mode)


@dynamic_prompt  # rebuilt before every model call, so new facts show up at once
def system_prompt(request):
    facts = "\n".join(f"- {fact}" for fact in memory.load_facts()) or "(nothing yet)"
    # A2UI rules first: our instructions come last, so they win (e.g. "UI only when it helps").
    return f"{ui.PROMPT}\n\n{INSTRUCTIONS}\n\nWhat you know about the user:\n{facts}"


@wrap_tool_call  # runs around every tool call
def run_tool(request, handler):
    """Print each tool call. If a tool fails (no search results, a site is down), tell the model
    instead of crashing."""
    print(f"Tool: {request.tool_call['name']}({request.tool_call['args']})")
    try:
        return handler(request)
    except Exception as error:
        return ToolMessage(f"Tool failed: {error}", tool_call_id=request.tool_call["id"])


agent = create_agent(
    model="openai:gpt-5.4",
    tools=[web_search, browse_page, remember, save_knowledge, search_knowledge],
    # Safety check, as in 2.2: after 10 tool calls, no more tools; the model answers with what it has.
    middleware=[system_prompt, run_tool, ToolCallLimitMiddleware(run_limit=10, exit_behavior="continue")],
)


def chat(chat_id, text):
    """One turn: load the conversation from MySQL, run the agent, save both messages."""
    messages = memory.load_messages(chat_id) + [{"role": "user", "content": text}]
    answer = agent.invoke({"messages": messages})["messages"][-1].text
    memory.save_message(chat_id, "user", text)
    memory.save_message(chat_id, "assistant", answer)
    return answer


if __name__ == "__main__":
    memory.setup()
    while question := input("\nYou (empty line to quit): ").strip():
        print(f"\nAssistant: {chat('terminal', question)}")
