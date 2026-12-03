"""
A small web server between the React app (web/) and the agent.

  POST /api/chat             {chat_id, text} -> the answer, as text and UI parts
  GET  /api/chat/{chat_id}   the conversation so far (to show it after a reload)

Run: uvicorn server:app --app-dir 5.2.Agent.Assistant --port 8000
"""
from fastapi import FastAPI
from pydantic import BaseModel

import agent
import memory
import ui

app = FastAPI()
memory.setup()


class Message(BaseModel):
    chat_id: str
    text: str


@app.post("/api/chat")
def chat(message: Message):
    answer = agent.chat(message.chat_id, message.text)
    return {"role": "assistant", "parts": ui.to_parts(answer)}


@app.get("/api/chat/{chat_id}")
def history(chat_id: str):
    # The model's answers can contain A2UI blocks; the user's messages are plain text.
    return [{"role": m["role"],
             "parts": ui.to_parts(m["content"]) if m["role"] == "assistant" else [{"text": m["content"]}]}
            for m in memory.load_messages(chat_id)]
