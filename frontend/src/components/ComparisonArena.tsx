import React from "react";
import { StreamResult } from "../hooks/useMultiStream";

interface ComparisonArenaProps {
  results: Record<string, StreamResult>;
}

export const ComparisonArena: React.FC<ComparisonArenaProps> = ({ results }) => {
  const entries = Object.values(results);

  if (entries.length === 0) {
    return (
      <div style={{ padding: "2rem", textAlign: "center", color: "#64748b" }}>
        Select one or more AI providers and submit a prompt to compare responses side by side.
      </div>
    );
  }

  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))",
        gap: "1rem",
        marginTop: "1.5rem",
      }}
    >
      {entries.map((item) => (
        <div
          key={item.key}
          style={{
            border: "1px solid #e2e8f0",
            borderRadius: "10px",
            padding: "1rem",
            backgroundColor: "#ffffff",
            display: "flex",
            flexDirection: "column",
            gap: "0.75rem",
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              borderBottom: "1px solid #f1f5f9",
              paddingBottom: "0.5rem",
            }}
          >
            <div>
              <strong style={{ textTransform: "capitalize" }}>{item.provider}</strong>
              <span style={{ marginLeft: "0.5rem", fontSize: "0.85rem", color: "#475569" }}>
                {item.model}
              </span>
            </div>
            <span
              style={{
                fontSize: "0.75rem",
                padding: "0.2rem 0.5rem",
                borderRadius: "999px",
                backgroundColor:
                  item.status === "completed"
                    ? "#dcfce7"
                    : item.status === "error"
                    ? "#fee2e2"
                    : "#dbeafe",
                color:
                  item.status === "completed"
                    ? "#166534"
                    : item.status === "error"
                    ? "#991b1b"
                    : "#1e40af",
              }}
            >
              {item.status}
            </span>
          </div>

          <div
            style={{
              whiteSpace: "pre-wrap",
              lineHeight: 1.6,
              fontSize: "0.95rem",
              minHeight: "140px",
              color: item.status === "error" ? "#b91c1c" : "#0f172a",
            }}
          >
            {item.status === "error"
              ? item.error || "An error occurred."
              : item.content || (item.status === "streaming" ? "Generating..." : "")}
          </div>

          {(item.latencyMs !== undefined || item.tokenCount !== undefined) && (
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                fontSize: "0.75rem",
                color: "#64748b",
                borderTop: "1px solid #f1f5f9",
                paddingTop: "0.5rem",
              }}
            >
              <span>Latency: {item.latencyMs ?? 0} ms</span>
              <span>Tokens: {item.tokenCount ?? 0}</span>
            </div>
          )}
        </div>
      ))}
    </div>
  );
};
