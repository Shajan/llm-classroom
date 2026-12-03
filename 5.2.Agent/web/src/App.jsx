// A ChatGPT-style chat. The server answers with parts: {text} is markdown,
// {ui} is a list of A2UI messages that A2UI's React renderer turns into components.
import { useEffect, useMemo, useState } from 'react';
import { A2uiSurface } from '@a2ui/react/v0_9';
import { MessageProcessor } from '@a2ui/web_core/v0_9';
import { basicCatalog } from '@a2ui/web_core/v0_9/basic_catalog';
import { renderMarkdown } from '@a2ui/markdown-it';

export default function App() {
  // The chat id is kept in the browser, so a reload shows the same chat.
  if (!localStorage.chatId) localStorage.chatId = crypto.randomUUID();
  const [chatId, setChatId] = useState(localStorage.chatId);
  const [messages, setMessages] = useState([]); // [{role, parts}]
  const [busy, setBusy] = useState(false);

  // Load the conversation so far (saved in MySQL by the server).
  useEffect(() => {
    fetch(`/api/chat/${chatId}`).then((r) => r.json()).then(setMessages);
  }, [chatId]);

  async function send(text) {
    setMessages((m) => [...m, { role: 'user', parts: [{ text }] }]);
    setBusy(true);
    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ chat_id: chatId, text }),
      });
      if (!response.ok) throw new Error(`server error ${response.status}`);
      const answer = await response.json();
      setMessages((m) => [...m, answer]);
    } catch (error) {
      setMessages((m) => [...m, { role: 'assistant', parts: [{ text: `Error: ${error}` }] }]);
    } finally {
      setBusy(false);
    }
  }

  // A button in the agent's UI was clicked: tell the agent, like a typed message.
  function onAction(action) {
    send(`[Clicked "${action.name}"] ${JSON.stringify(action.context ?? {})}`);
  }

  function newChat() {
    localStorage.chatId = crypto.randomUUID();
    setChatId(localStorage.chatId);
  }

  return (
    <div className="app">
      <header>
        <h1>Agent Chat</h1>
        <button onClick={newChat}>New chat</button>
      </header>
      <main>
        {messages.map((message, i) => (
          <div key={i} className={`message ${message.role}`}>
            {message.parts.map((part, j) =>
              part.ui ? <Ui key={j} messages={part.ui} onAction={onAction} /> : <Markdown key={j} text={part.text} />
            )}
          </div>
        ))}
        {busy && <div className="message assistant thinking">Thinking...</div>}
      </main>
      <form onSubmit={(e) => { e.preventDefault(); send(e.target.text.value); e.target.reset(); }}>
        <input name="text" placeholder="Ask anything" autoComplete="off" disabled={busy} required />
        <button disabled={busy}>Send</button>
      </form>
    </div>
  );
}

// One A2UI block. Each block gets its own processor, so blocks from
// different answers never clash.
function Ui({ messages, onAction }) {
  const processor = useMemo(() => {
    const processor = new MessageProcessor([basicCatalog], onAction);
    processor.processMessages(messages);
    return processor;
  }, [messages]);
  return [...processor.getSurfaces().values()].map((surface) => (
    <A2uiSurface key={surface.id} surface={surface} />
  ));
}

function Markdown({ text }) {
  const [html, setHtml] = useState('');
  useEffect(() => { renderMarkdown(text).then(setHtml); }, [text]);
  // Safe to insert as HTML: renderMarkdown removes scripts and other unsafe HTML (DOMPurify).
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
