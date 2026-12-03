# Assistant: a General-Purpose Agent with an A2UI Interface

A small ChatGPT: it searches the web, reads pages, remembers you, keeps its own knowledge base, and can answer with real UI (tables, cards, buttons) as well as text.

The agent itself is `agent.py`, the same `create_agent` + `@tool` pattern as 2.2. Everything else is a plain Python file that `agent.py` wraps as tools.

## Files

| File | What it shows |
|---|---|
| `agent.py` | **The agent.** Five tools, the system prompt, and `chat()`: one turn of the conversation |
| `tools.py` | Web search (free, no API key) and a headless browser (Playwright, as in 3.MCP) |
| `memory.py` | MySQL: the chat history, and facts the agent chose to remember about you |
| `retrieval.py` | Qdrant: a knowledge base with a dense index, a sparse index and hybrid search |
| `ui.py` | A2UI: tells the model how to write UI, and checks what it wrote |
| `server.py` | A small web server between the React app and the agent |
| `web/` | The React chat app. It draws A2UI with A2UI's React renderer |
| `docker-compose.yml` | Starts MySQL and Qdrant |

## How It Works

```
React app (web/)  --POST /api/chat-->  server.py  -->  agent.chat()
                                                        |  tools: web_search, browse_page,
                                                        |         remember, save_knowledge, search_knowledge
                  <--text + A2UI parts--  ui.to_parts(answer)
```

1. **Memory (MySQL).** `chat()` loads the conversation from the `messages` table, runs the agent, and saves the question and the answer. Facts saved with `remember` go in the `facts` table and are added to the system prompt before every model call (`@dynamic_prompt`), so the agent knows you in every chat.
2. **Retrieval (Qdrant).** The model decides what to store (`save_knowledge`) and how to search (`search_knowledge`). Each chunk is indexed twice:
   - **dense**: an OpenAI embedding, as in 4.1. It matches meaning: "time off" finds the vacation rules.
   - **sparse**: BM25 keyword weights. It matches exact words: names, codes, rare terms.
   - **hybrid**: runs both searches and merges the two rankings (RRF). This is the default.
3. **A2UI.** The system prompt includes A2UI's description of the UI components (`ui.PROMPT`). When a table or card helps, the model writes it in a compact notation inside `<a2ui>...</a2ui>` tags. `ui.to_parts()` checks it and turns it into A2UI messages (JSON). The React app hands those to A2UI's renderer, which draws real components. When you click a button in that UI, the app sends the click to the agent like a typed message.
4. **Safety checks**, as in 2.2: after 10 tool calls, `ToolCallLimitMiddleware` allows no more tools and the model answers with what it has. `run_tool` turns a failing tool (no search results, a site that is down) into a message for the model instead of a crash.

## Setup

You need [Docker](https://www.docker.com/products/docker-desktop/) (for MySQL and Qdrant) and [Node.js](https://nodejs.org) (for the React app). From the repository root:

```bash
pip install -r 5.2.Agent.Assistant/requirements.txt
python -m playwright install chromium
docker compose -f 5.2.Agent.Assistant/docker-compose.yml up -d
cd 5.2.Agent.Assistant/web && npm install && cd ../..
```

`npm install` reports 4 high severity vulnerabilities. They are one known issue in `zod`, a library the A2UI packages use, and there is no fix yet. It does not matter for an app running on your own computer. Do not run `npm audit fix --force`: it replaces `@a2ui/react` with an old version that this app cannot use.

The first run downloads the small BM25 model for sparse search (needs internet once). The agent reads `OPENAI_API_KEY` from the `.env` file in the repository root. It uses `gpt-5.4`: smaller models often write invalid A2UI. Each answer sends A2UI's component descriptions (about 4,000 tokens) to the model.

## Run

In one terminal, start the server:

```bash
uvicorn server:app --app-dir 5.2.Agent.Assistant --port 8000
```

In another, start the React app and open http://localhost:5173:

```bash
cd 5.2.Agent.Assistant/web && npm run dev
```

Try:

```
Compare the 4 largest planets in a table: diameter, moons, distance from the sun.
Search the web for the 3 most populous countries and show a table with the source site.
Give me 3 dinner ideas as cards, each with a Show recipe button.
Remember that I teach Python to high school students.
Learn this note: Project Falcon launches on March 14, 2027. Tracking code FAL-7781.
```

Then click **New chat** and ask `What do you know about me? What is FAL-7781?`. The answer comes from MySQL (the fact) and Qdrant (the note), not from the old chat.

The server prints each tool call (`Tool: web_search({...})`), so you can follow what the agent does.

**Without the browser:** `python 5.2.Agent.Assistant/agent.py` chats in the terminal. The UI blocks are printed as A2UI notation.

## Look Inside

Compare the three kinds of search on the 4.1 handbook. "Ledgerly" is a made-up app name, so its embedding means little: dense search puts an unrelated paragraph (Equipment) first. Sparse search matches the exact word and returns only the Expenses paragraph. Hybrid puts Expenses first.

```bash
python 5.2.Agent.Assistant/retrieval.py add 4.1.RAG/docs/handbook.txt
python 5.2.Agent.Assistant/retrieval.py search "Ledgerly"
```

See what is in memory:

```bash
docker compose -f 5.2.Agent.Assistant/docker-compose.yml exec mysql mysql -uagent -pagent agent -e "SELECT * FROM facts"
```

Qdrant has a web dashboard at http://localhost:6333/dashboard.

## Notes

- **One user.** The facts table is shared by all chats, so it suits one person on their own computer.
- **History keeps only text.** The saved history holds questions and answers, not tool results, so in the next turn the agent remembers what it said, not the full pages it read.
- **Search** uses free search engines through the `ddgs` package. They sometimes refuse requests; `web_search` tries 3 times. For a reliable search, use a search API such as Tavily (free key) in `tools.web_search`.
- **Start fresh:** `docker compose -f 5.2.Agent.Assistant/docker-compose.yml down -v` deletes the MySQL and Qdrant data.
