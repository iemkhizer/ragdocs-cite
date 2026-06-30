import { useCallback, useEffect, useRef, useState } from "react";

import { streamChat } from "../api";
import { config } from "../config";
import type { ChatMessage } from "../types";
import Message from "./Message";

let idCounter = 0;
const nextId = () => `m${++idCounter}-${Date.now()}`;

const SUGGESTIONS = [
  "How do I rotate my API key?",
  "What changed in the latest release?",
  "Which endpoints require authentication?",
];

export default function ChatApp({ compact = false }: { compact?: boolean }) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  const patch = useCallback((id: string, update: Partial<ChatMessage>) => {
    setMessages((prev) => prev.map((m) => (m.id === id ? { ...m, ...update } : m)));
  }, []);

  const send = useCallback(
    async (question: string) => {
      const q = question.trim();
      if (!q || busy) return;
      setBusy(true);
      setInput("");

      const userMsg: ChatMessage = { id: nextId(), role: "user", content: q };
      const assistantId = nextId();
      const assistantMsg: ChatMessage = {
        id: assistantId,
        role: "assistant",
        content: "",
        streaming: true,
      };
      setMessages((prev) => [...prev, userMsg, assistantMsg]);

      await streamChat(q, {
        onToken: (text) =>
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, content: m.content + text } : m))
          ),
        onDone: (res) =>
          patch(assistantId, {
            content: res.answer,
            streaming: false,
            refused: res.refused,
            confidence: res.confidence,
            confidenceLabel: res.confidence_label,
            citations: res.citations,
            retrievedChunks: res.retrieved_chunks,
            trace: res.trace,
          }),
        onError: (detail) => patch(assistantId, { streaming: false, error: detail }),
      });

      setBusy(false);
    },
    [busy, patch]
  );

  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void send(input);
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void send(input);
    }
  };

  return (
    <div className={`chat-app ${compact ? "compact" : ""}`}>
      <div className="messages" ref={scrollRef}>
        {messages.length === 0 ? (
          <div className="empty-state">
            <div className="empty-logo">{config.logoEmoji}</div>
            <p className="empty-title">Ask a question about the documentation</p>
            <p className="empty-sub">Every answer is grounded in sources and cited.</p>
            <div className="suggestions">
              {SUGGESTIONS.map((s) => (
                <button key={s} className="suggestion" onClick={() => void send(s)}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((m) => <Message key={m.id} message={m} />)
        )}
      </div>

      <form className="composer" onSubmit={onSubmit}>
        <textarea
          className="composer-input"
          value={input}
          placeholder={config.placeholder}
          rows={1}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKeyDown}
          disabled={busy}
        />
        <button className="composer-send" type="submit" disabled={busy || !input.trim()}>
          {busy ? "…" : "Send"}
        </button>
      </form>
    </div>
  );
}
