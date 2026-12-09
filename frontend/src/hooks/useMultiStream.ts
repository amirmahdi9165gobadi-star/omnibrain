import { useCallback, useRef, useState } from "react";

export interface StreamTarget {
  provider: string;
  model: string;
  api_key?: string;
}

export interface StreamResult {
  key: string;
  provider: string;
  model: string;
  content: string;
  status: "idle" | "streaming" | "completed" | "error";
  latencyMs?: number;
  tokenCount?: number;
  error?: string;
}

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export function useMultiStream() {
  const [results, setResults] = useState<Record<string, StreamResult>>({});
  const [isStreaming, setIsStreaming] = useState(false);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const abort = useCallback(() => {
    abortRef.current?.abort();
    setIsStreaming(false);
  }, []);

  const startComparison = useCallback(
    async (prompt: string, targets: StreamTarget[], temperature = 0.7) => {
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      const initial: Record<string, StreamResult> = {};
      for (const t of targets) {
        const key = `${t.provider}:${t.model}`;
        initial[key] = {
          key,
          provider: t.provider,
          model: t.model,
          content: "",
          status: "streaming",
        };
      }
      setResults(initial);
      setIsStreaming(true);

      try {
        const response = await fetch(`${API_BASE}/api/compare/stream`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ prompt, targets, temperature }),
          signal: controller.signal,
        });

        if (!response.ok || !response.body) {
          throw new Error(`HTTP ${response.status}: Failed to start stream`);
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n\n");
          buffer = lines.pop() ?? "";

          for (const block of lines) {
            const dataLine = block.split("\n").find((l) => l.startsWith("data: "));
            if (!dataLine) continue;

            const payload = JSON.parse(dataLine.slice(6));
            if (payload.event === "session") {
              setSessionId(payload.session_id);
              continue;
            }

            const key = `${payload.provider}:${payload.model}`;
            setResults((prev) => {
              const current = prev[key];
              if (!current) return prev;
              if (payload.event === "chunk") {
                return {
                  ...prev,
                  [key]: { ...current, content: current.content + payload.delta },
                };
              }
              if (payload.event === "done") {
                return {
                  ...prev,
                  [key]: {
                    ...current,
                    status: "completed",
                    latencyMs: payload.latency_ms,
                    tokenCount: payload.token_count,
                  },
                };
              }
              if (payload.event === "error") {
                return {
                  ...prev,
                  [key]: {
                    ...current,
                    status: "error",
                    latencyMs: payload.latency_ms,
                    error: payload.error,
                  },
                };
              }
              return prev;
            });
          }
        }
      } catch (err) {
        if ((err as Error).name !== "AbortError") {
          setResults((prev) => {
            const next = { ...prev };
            for (const key of Object.keys(next)) {
              if (next[key].status === "streaming") {
                next[key] = {
                  ...next[key],
                  status: "error",
                  error: (err as Error).message,
                };
              }
            }
            return next;
          });
        }
      } finally {
        setIsStreaming(false);
      }
    },
    []
  );

  return { results, isStreaming, sessionId, startComparison, abort };
}
