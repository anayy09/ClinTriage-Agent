import type { Disposition, ReasoningStep, TriageRequest } from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ?? "http://localhost:8000";

export interface StreamHandlers {
  onStep: (step: ReasoningStep) => void;
  onDisposition: (disposition: Disposition) => void;
  onError: (message: string) => void;
}

/**
 * Stream a triage run over SSE. Parses the text/event-stream body from a POST
 * (a browser EventSource cannot send the intake body, so we read the stream
 * manually). Resolves when the stream closes.
 */
export async function streamTriage(
  req: TriageRequest,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  let resp: Response;
  try {
    resp = await fetch(`${API_BASE}/triage/stream`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req),
      signal,
    });
  } catch {
    handlers.onError("Could not reach the triage API. Is the backend running on port 8000?");
    return;
  }

  if (!resp.ok || !resp.body) {
    handlers.onError(`Triage request failed (HTTP ${resp.status}).`);
    return;
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  const dispatch = (raw: string) => {
    // One SSE event block: lines of "event:" / "data:".
    let event = "message";
    const dataLines: string[] = [];
    for (const line of raw.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) dataLines.push(line.slice(5).replace(/^ /, ""));
    }
    const data = dataLines.join("\n");
    if (!data) return;
    if (event === "step") {
      handlers.onStep(JSON.parse(data) as ReasoningStep);
    } else if (event === "disposition") {
      handlers.onDisposition(JSON.parse(data) as Disposition);
    } else if (event === "error") {
      handlers.onError(data);
    }
  };

  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      // Normalize CRLF: SSE (and sse-starlette) frames events with "\r\n",
      // separating events by a blank line ("\r\n\r\n"). Normalizing to "\n"
      // lets us split on the standard "\n\n" event boundary.
      buffer += decoder.decode(value, { stream: true });
      buffer = buffer.replace(/\r\n/g, "\n");
      let idx: number;
      while ((idx = buffer.indexOf("\n\n")) !== -1) {
        const block = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        dispatch(block);
      }
    }
    if (buffer.trim()) dispatch(buffer);
  } catch {
    // Abort or network drop: surface only if not user-initiated.
    if (!signal?.aborted) handlers.onError("The trace stream ended unexpectedly.");
  }
}
