import { useEffect, useMemo, useState } from "react";
import { useNavigate, useOutletContext, useParams } from "react-router-dom";
import DOMPurify from "dompurify";
import { marked } from "marked";
import { getEntity, getNoteContent, saveNote, deleteNote } from "../api/notes";
import type { ProjectItem } from "../api/types";

/** Render markdown with Basic Memory's [[wikilinks]] styled inline. */
function renderMarkdown(source: string): string {
  // Frontmatter is metadata, not prose — hide it in preview (edit mode still
  // shows the raw bytes, frontmatter included).
  const body = source.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n?/, "");
  const html = marked.parse(body, { async: false }) as string;
  const withWikilinks = html.replace(
    /\[\[([^\]]+)\]\]/g,
    '<a class="wiki" href="#" onclick="return false">$1</a>',
  );
  // Notes can be written by agents and importers from untrusted sources, and
  // the bearer token lives in localStorage — unsanitized HTML here would be
  // instance compromise, not just defacement. Sanitize the final HTML.
  return DOMPurify.sanitize(withWikilinks);
}

const styles = {
  header: {
    display: "flex",
    alignItems: "center",
    gap: 12,
    padding: "14px 28px",
    borderBottom: "1px solid var(--border)",
  },
  crumbs: { color: "var(--text-dim)", fontSize: 12.5 },
  toggle: {
    display: "flex",
    background: "var(--panel)",
    border: "1px solid var(--border)",
    borderRadius: 8,
    overflow: "hidden",
  },
  body: { flex: 1, overflowY: "auto", padding: "28px 40px", maxWidth: 860 },
  textarea: {
    width: "100%",
    height: "100%",
    resize: "none",
    border: 0,
    outline: "none",
    background: "var(--panel)",
    color: "var(--text)",
    padding: "24px 28px",
    font: '13px/1.7 ui-monospace, "SF Mono", Menlo, monospace',
  },
  savebar: {
    display: "flex",
    gap: 10,
    padding: "12px 28px",
    borderTop: "1px solid var(--border)",
    background: "var(--sidebar)",
    alignItems: "center",
  },
} as const;

function btn(primary = false): React.CSSProperties {
  return {
    padding: "7px 14px",
    borderRadius: 8,
    fontSize: 13,
    border: primary ? "1px solid var(--accent)" : "1px solid var(--border)",
    background: primary ? "var(--accent)" : "var(--panel-2)",
    color: primary ? "#fff" : "var(--text)",
    fontWeight: primary ? 600 : 400,
  };
}

/**
 * Note screen: rendered markdown + raw edit with live preview. Saving writes
 * through the canonical /write endpoint and re-renders from the response.
 */
export function Note() {
  const { projectName, entityId } = useParams();
  const { projects } = useOutletContext<{ projects: ProjectItem[] | null }>();
  const navigate = useNavigate();
  const project = projects?.find((p) => p.name === projectName) ?? null;

  const [title, setTitle] = useState("");
  const [filePath, setFilePath] = useState("");
  const [content, setContent] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!project || !entityId) return;
    let cancelled = false;
    setContent(null);
    setError(null);
    Promise.all([getEntity(project.external_id, entityId), getNoteContent(project.external_id, entityId)])
      .then(([entity, raw]) => {
        if (cancelled) return;
        setTitle(entity.title);
        setFilePath(entity.file_path);
        setContent(raw);
        setDraft(raw);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load note");
      });
    return () => {
      cancelled = true;
    };
  }, [project?.external_id, entityId]);

  const rendered = useMemo(() => (content !== null ? renderMarkdown(content) : ""), [content]);
  // Parse the draft only while editing — a full re-parse per keystroke on a
  // large note is visibly janky, and view mode never shows it.
  const draftRendered = useMemo(
    () => (editing ? renderMarkdown(draft) : ""),
    [editing, draft],
  );
  const dirty = content !== null && draft !== content;

  async function save() {
    if (!project || saving || !dirty) return;
    setSaving(true);
    setError(null);
    const directory = filePath.split("/").slice(0, -1).join("/") || "/";
    const fileName = filePath.split("/").pop() ?? `${title}.md`;
    try {
      const result = await saveNote(project.external_id, {
        title,
        directory,
        file_name: fileName,
        content: draft,
      });
      if (result.kind !== "created" && result.kind !== "updated") {
        setError(`Save did not land: ${result.kind.replace("_", " ")}`);
        return;
      }
      setContent(draft);
      setEditing(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed");
    } finally {
      setSaving(false);
    }
  }

  async function remove() {
    if (!project || !entityId) return;
    if (!window.confirm(`Delete "${title}"? This removes the note and its file.`)) return;
    try {
      await deleteNote(project.external_id, entityId);
      navigate(`/p/${encodeURIComponent(projectName!)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  const toggleItem = (active: boolean): React.CSSProperties => ({
    padding: "6px 14px",
    fontSize: 12.5,
    cursor: "pointer",
    background: active ? "var(--accent-soft)" : "transparent",
    color: active ? "var(--text)" : "var(--text-dim)",
    border: 0,
  });

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%", overflow: "hidden" }}>
      <header style={styles.header}>
        <div style={styles.crumbs}>
          <button
            onClick={() => navigate(`/p/${encodeURIComponent(projectName!)}`)}
            style={{
              color: "inherit",
              background: "none",
              border: 0,
              padding: 0,
              fontSize: "inherit",
            }}
          >
            ← {projectName}
          </button>
          &nbsp;›&nbsp; {filePath}
        </div>
        <div style={{ flex: 1 }} />
        <div style={styles.toggle}>
          <button style={toggleItem(!editing)} onClick={() => setEditing(false)}>
            Preview
          </button>
          <button style={toggleItem(editing)} onClick={() => setEditing(true)}>
            Edit
          </button>
        </div>
        <button
          style={{ ...btn(), color: "var(--danger)" }}
          onClick={remove}
        >
          Delete
        </button>
        <button style={btn(true)} onClick={save} disabled={!dirty || saving}>
          {saving ? "Saving…" : "Save"}
        </button>
      </header>

      {error && <div style={{ padding: "10px 28px", color: "var(--danger)" }}>{error}</div>}

      {content === null && !error && (
        <div style={{ padding: 28, color: "var(--text-dim)" }}>Loading note…</div>
      )}

      {content !== null && !editing && (
        <div style={styles.body}>
          <h1 style={{ fontSize: 24, fontWeight: 700, marginBottom: 6 }}>{title}</h1>
          <div style={{ color: "var(--text-dim)", fontSize: 12.5, marginBottom: 24 }}>
            {filePath}
          </div>
          {/* Canonical markdown rendered locally; content is the owner's own note. */}
          <div className="markdown" dangerouslySetInnerHTML={{ __html: rendered }} />
        </div>
      )}

      {content !== null && editing && (
        <div style={{ flex: 1, display: "grid", gridTemplateColumns: "1fr 1fr", overflow: "hidden" }}>
          <textarea
            style={{ ...styles.textarea, borderRight: "1px solid var(--border)" }}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            spellCheck={false}
          />
          <div style={{ overflowY: "auto", padding: "24px 32px" }}>
            <div className="markdown" dangerouslySetInnerHTML={{ __html: draftRendered }} />
          </div>
        </div>
      )}

      {dirty && (
        <div style={styles.savebar}>
          <span style={{ color: "var(--text-dim)", fontSize: 12.5, marginRight: "auto" }}>
            Unsaved changes · saving writes via POST /v2/write
          </span>
          <button
            style={btn()}
            onClick={() => {
              setDraft(content ?? "");
              setEditing(false);
            }}
          >
            Discard
          </button>
          <button style={btn(true)} onClick={save} disabled={saving}>
            {saving ? "Saving…" : "Save"}
          </button>
        </div>
      )}
    </div>
  );
}
