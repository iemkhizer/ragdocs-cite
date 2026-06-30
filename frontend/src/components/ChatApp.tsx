import { useCallback, useEffect, useRef, useState } from "react";
import type { ComponentType } from "react";

import { chatJson, fetchSuggestions, streamChat } from "../api";
import { config } from "../config";
import type { ChatMessage, Suggestion } from "../types";
import Message from "./Message";
import { IconArrowUp, IconKey, IconList, IconLock, IconMessage, IconPlus, IconSparkle } from "./icons";

let idCounter = 0;
const nextId = () => `m${++idCounter}-${Date.now()}`;

const ICONS: Record<string, ComponentType<{ size?: number }>> = {
  key: IconKey,
  sparkle: IconSparkle,
  lock: IconLock,
  list: IconList,
  message: IconMessage,
};

const FALLBACK: Suggestion[] = [
  { title: "Rotate an API key", question: "How do I rotate my API key?", icon: "key" },
  { title: "Latest release", question: "What changed in the latest release?", icon: "sparkle" },
  { title: "Authentication", question: "Which endpoints require authentication?", icon: "lock" },
  { title: "List projects", question: "How do I list projects with pagination?", icon: "list" },
];

export interface ChatPrefs {
  showCitations: boolean;
  showTrace: boolean;
  stream: boolean;
}

const DEFAULT_PREFS: ChatPrefs = { showCitations: true, showTrace: true, stream: true };

export interface ChatAppProps {
  compact?: boolean;
  seed?: { question: string; nonce: number } | null;
  onUserMessage?: (question: string) => void;
  prefs?: ChatPrefs;
}

export default function ChatApp({
  compact = false,
  seed = null,
  onUserMessage,
  prefs = DEFAULT_PREFS,
}: ChatAppProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [suggestions, setSuggestions] = useState<Suggestion[]>(FALLBACK);
  const scrollRef = useRef<HTMLDivElement>(null);
  const busyRef = useRef(false);

  // Load dynamic, content-aware suggestions (real-time: refetched when the
  // chat is empty, e.g. after a new chat or once docs are ingested).
  const empty = messages.length === 0;
  useEffect(() => {
    if (!empty) return;
    let alive = true;
    fetchSuggestions(4)
      .then((res) => {
        if (alive && res.suggestions.length > 0) setSuggestions(res.suggestions);
      })
      .catch(() => {
        /* keep fallback */
      });
    return () => {
      alive = false;
    };
  }, [empty]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  const patch = useCallback((id: string, update: Partial<ChatMessage>) => {
    setMessages((prev) => prev.map((m) => (m.id === id ? { ...m, ...update } : m)));
  }, []);

  const send = useCallback(
    async (question: string) => {
      const q = question.trim();
      if (!q || busyRef.current) return;
      busyRef.current = true;
      setBusy(true);
      setInput("");
      onUserMessage?.(q);

      const userMsg: ChatMessage = { id: nextId(), role: "user", content: q };
      const assistantId = nextId();
      setMessages((prev) => [
        ...prev,
        userMsg,
        { id: assistantId, role: "assistant", content: "", streaming: true },
      ]);

      if (prefs.stream) {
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
      } else {
        try {
          const res = await chatJson(q);
          patch(assistantId, {
            content: res.answer,
            streaming: false,
            refused: res.refused,
            confidence: res.confidence,
            confidenceLabel: res.confidence_label,
            citations: res.citations,
            retrievedChunks: res.retrieved_chunks,
            trace: res.trace,
          });
        } catch (err) {
          patch(assistantId, { streaming: false, error: `Request failed: ${String(err)}` });
        }
      }

      busyRef.current = false;
      setBusy(false);
    },
    [onUserMessage, patch, prefs.stream]
  );

  useEffect(() => {
    if (seed && seed.question) void send(seed.question);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [seed?.nonce]);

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
      <div className={`messages ${empty ? "is-empty" : ""}`} ref={scrollRef}>
        {empty ? (
          <div className="hero">
            <h1 className="hero-greeting">
              How can I help you today? <span className="wave">👋</span>
            </h1>
            <p className="hero-sub">Ask anything about your documentation — answers are cited.</p>
            <div className="suggestion-grid">
              {suggestions.map(({ icon, title, question }) => {
                const Icon = ICONS[icon] ?? IconMessage;
                return (
                  <button
                    key={question}
                    className="suggestion-card"
                    onClick={() => void send(question)}
                  >
                    <span className="suggestion-icon">
                      <Icon size={20} />
                    </span>
                    <span className="suggestion-card-title">{title}</span>
                    <span className="suggestion-card-q">{question}</span>
                  </button>
                );
              })}
            </div>
          </div>
        ) : (
          messages.map((m) => (
            <Message
              key={m.id}
              message={m}
              showCitations={prefs.showCitations}
              showTrace={prefs.showTrace}
            />
          ))
        )}
      </div>

      <form className="composer" onSubmit={onSubmit}>
        <span className="composer-plus">
          <IconPlus size={18} />
        </span>
        <textarea
          className="composer-input"
          value={input}
          placeholder={config.placeholder}
          rows={1}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKeyDown}
          disabled={busy}
        />
        <button
          className="composer-send"
          type="submit"
          aria-label="Send"
          disabled={busy || !input.trim()}
        >
          {busy ? <span className="dot-pulse" /> : <IconArrowUp size={18} />}
        </button>
      </form>
    </div>
  );
}
