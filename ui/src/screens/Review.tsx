import { useEffect, useState } from "react";
import { useNavigate, useOutletContext, useParams } from "react-router-dom";
import { getReviewQueue, markReviewed, type ReviewQueueItem } from "../api/review";
import type { ShellContext } from "./Shell";

/**
 * Review queue (spec/SPEC-memory-trust): notes whose latest write was stamped
 * by an agent. "Mark reviewed" rewrites the note unchanged with human
 * provenance; opening it goes to the normal note screen for real edits.
 */
export function Review() {
  const { projectName } = useParams();
  const { projects } = useOutletContext<ShellContext>();
  const navigate = useNavigate();
  const project = projects?.find((p) => p.name === projectName) ?? null;

  const [items, setItems] = useState<ReviewQueueItem[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  function load() {
    if (!project) return;
    getReviewQueue(project.external_id)
      .then((queue) => setItems(queue.items))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load queue"));
  }

  useEffect(load, [project?.external_id]);

  async function review(item: ReviewQueueItem) {
    if (!project || busy) return;
    setBusy(item.external_id);
    try {
      await markReviewed(project.external_id, item);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Review failed");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div style={{ padding: 28, overflowY: "auto" }}>
      <div style={{ color: "var(--text-dim)", fontSize: 12.5 }}>
        Home › {projectName} › Review
      </div>
      <h1 style={{ fontSize: 20, fontWeight: 650, margin: "4px 0 6px" }}>Review queue</h1>
      <p style={{ color: "var(--text-dim)", fontSize: 13, marginBottom: 20 }}>
        Notes last written by an agent. Open one to edit, or mark it reviewed to
        confirm it as-is.
      </p>
      {error && <div style={{ color: "var(--danger)", marginBottom: 12 }}>{error}</div>}
      {items === null && <div style={{ color: "var(--text-dim)" }}>Loading…</div>}
      {items?.length === 0 && (
        <div style={{ color: "var(--text-dim)" }}>Queue is empty — nothing awaits review.</div>
      )}
      {(items ?? []).map((item) => (
        <div
          key={item.external_id}
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            padding: "12px 0",
            borderBottom: "1px solid var(--border)",
          }}
        >
          <div style={{ flex: 1 }}>
            <div style={{ fontWeight: 600 }}>{item.title}</div>
            <div style={{ color: "var(--text-dim)", fontSize: 12 }}>
              {item.file_path}
              {item.updated_by ? ` · ${item.updated_by}` : ""}
            </div>
          </div>
          <button
            onClick={() =>
              navigate(
                `/p/${encodeURIComponent(projectName!)}/note/${encodeURIComponent(item.external_id)}`,
              )
            }
            style={{
              padding: "6px 12px",
              borderRadius: 8,
              border: "1px solid var(--border)",
              background: "var(--panel-2)",
              color: "var(--text)",
              fontSize: 13,
            }}
          >
            Open
          </button>
          <button
            onClick={() => review(item)}
            disabled={busy === item.external_id}
            style={{
              padding: "6px 12px",
              borderRadius: 8,
              border: 0,
              background: "var(--accent)",
              color: "#fff",
              fontWeight: 600,
              fontSize: 13,
            }}
          >
            {busy === item.external_id ? "…" : "Mark reviewed"}
          </button>
        </div>
      ))}
    </div>
  );
}
