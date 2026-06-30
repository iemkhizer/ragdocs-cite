import { config } from "./config";
import type { ChatResponse } from "./types";

export interface StreamHandlers {
  onToken: (text: string) => void;
  onDone: (response: ChatResponse) => void;
  onError: (detail: string) => void;
  signal?: AbortSignal;
}

interface ChatRequestBody {
  question: string;
  top_k?: number;
  source_types?: string[];
}

/**
 * Stream a grounded answer from POST /chat over Server-Sent Events.
 *
 * EventSource only supports GET, so we POST and parse the text/event-stream
 * body manually: frames are separated by a blank line, with `event:` and
 * `data:` lines inside each frame.
 */
export async function streamChat(question: string, handlers: StreamHandlers): Promise<void> {
  const body: ChatRequestBody = { question };
  let response: Response;
  try {
    response = await fetch(`${config.apiBaseUrl}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify(body),
      signal: handlers.signal,
    });
  } catch (err) {
    handlers.onError(`Network error: ${String(err)}`);
    return;
  }

  if (!response.ok || !response.body) {
    handlers.onError(`Server error: HTTP ${response.status}`);
    return;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  const handleFrame = (frame: string) => {
    let event = "message";
    const dataLines: string[] = [];
    for (const line of frame.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
    }
    if (dataLines.length === 0) return;
    let payload: unknown;
    try {
      payload = JSON.parse(dataLines.join("\n"));
    } catch {
      return;
    }
    if (event === "token") {
      handlers.onToken((payload as { text: string }).text ?? "");
    } else if (event === "done") {
      handlers.onDone(payload as ChatResponse);
    } else if (event === "error") {
      handlers.onError((payload as { detail: string }).detail ?? "Unknown error");
    }
  };

  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let sep: number;
      while ((sep = buffer.indexOf("\n\n")) !== -1) {
        const frame = buffer.slice(0, sep);
        buffer = buffer.slice(sep + 2);
        if (frame.trim()) handleFrame(frame);
      }
    }
    if (buffer.trim()) handleFrame(buffer);
  } catch (err) {
    if ((err as Error).name !== "AbortError") {
      handlers.onError(`Stream error: ${String(err)}`);
    }
  }
}

/** Non-streaming JSON chat (mirrors the public /api/chat contract). */
export async function chatJson(question: string): Promise<ChatResponse> {
  const res = await fetch(`${config.apiBaseUrl}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return (await res.json()) as ChatResponse;
}
