import { useEffect, useState } from "react";
import { useNavigate, useOutletContext, useParams } from "react-router-dom";
import { getDirectoryStructure, listDirectory } from "../api/directories";
import { deleteProject } from "../api/projects";
import { getReviewQueue } from "../api/review";
import { searchProject } from "../api/search";
import type { DirectoryNode, SearchResult } from "../api/types";
import type { ShellContext } from "./Shell";
import { FolderTree } from "./FolderTree";

function formatDate(iso?: string): string {
  if (!iso) return "";
  const date = new Date(iso);
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

/**
 * Project view: folder tree (on-disk layout) + note list for the selected
 * folder. Note rows navigate to the note screen (Task 12).
 */
export function Project() {
  const { projectName } = useParams();
  const { projects, refreshProjects } = useOutletContext<ShellContext>();
  const navigate = useNavigate();

  const project = projects?.find((p) => p.name === projectName) ?? null;

  const [tree, setTree] = useState<DirectoryNode | null>(null);
  const [selectedDir, setSelectedDir] = useState("/");
  const [notes, setNotes] = useState<DirectoryNode[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [reviewCount, setReviewCount] = useState<number | null>(null);
  const [results, setResults] = useState<SearchResult[] | null>(null);
  const [searching, setSearching] = useState(false);

  useEffect(() => {
    if (!project) return;
    let cancelled = false;
    setTree(null);
    setSelectedDir("/");
    setError(null);
    // Search belongs to the project it ran in — stale results would navigate
    // to entity ids that 404 under the new project.
    setQuery("");
    setResults(null);
    getReviewQueue(project.external_id)
      .then((queue) => {
        if (!cancelled) setReviewCount(queue.total);
      })
      .catch(() => {
        if (!cancelled) setReviewCount(null);
      });
    getDirectoryStructure(project.external_id)
      .then((t) => {
        if (!cancelled) setTree(t);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load folders");
      });
    return () => {
      cancelled = true;
    };
  }, [project?.external_id]);

  useEffect(() => {
    if (!project) return;
    let cancelled = false;
    setNotes(null);
    listDirectory(project.external_id, selectedDir)
      .then((page) => {
        if (cancelled) return;
        // Markdown notes only: binary file entities (pdf, images) have no
        // editor here and would 422 on save.
        setNotes(
          page.nodes.filter(
            (n) =>
              n.type === "file" &&
              (n.file_path?.endsWith(".md") || n.file_path?.endsWith(".markdown")),
          ),
        );
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Failed to load notes");
      });
    return () => {
      cancelled = true;
    };
  }, [project?.external_id, selectedDir]);

  if (projects && !project) {
    return <div style={{ padding: 28, color: "var(--danger)" }}>Project not found: {projectName}</div>;
  }

  async function runSearch(event: React.FormEvent) {
    event.preventDefault();
    if (!project || !query.trim()) {
      setResults(null);
      return;
    }
    setSearching(true);
    setError(null);
    try {
      const response = await searchProject(project.external_id, query.trim());
      setResults(response.results);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed");
    } finally {
      setSearching(false);
    }
  }

  function openNote(externalId: string | null | undefined) {
    if (!externalId) return;
    navigate(`/p/${encodeURIComponent(projectName!)}/note/${encodeURIComponent(externalId)}`);
  }

  async function removeProject() {
    if (!project) return;
    const typed = window.prompt(
      `This removes the project from Basic Memory (files stay on disk).\nType the project name to confirm:`,
    );
    if (typed !== project.name) return;
    try {
      await deleteProject(project.external_id);
      refreshProjects();
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%", overflow: "hidden" }}>
      <header style={{ padding: "16px 24px 12px", borderBottom: "1px solid var(--border)" }}>
        <div style={{ color: "var(--text-dim)", fontSize: 12.5 }}>Home › {projectName}</div>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <h1 style={{ fontSize: 20, fontWeight: 650 }}>{projectName}</h1>
          <div style={{ flex: 1 }} />
          <form onSubmit={runSearch}>
            <input
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                if (!e.target.value) setResults(null);
              }}
              onKeyDown={(e) => {
                if (e.key === "Escape") {
                  setQuery("");
                  setResults(null);
                }
              }}
              placeholder="⌕  Search this project…"
              style={{
                width: 300,
                background: "var(--panel)",
                border: "1px solid var(--border)",
                color: "var(--text)",
                borderRadius: "var(--radius)",
                padding: "8px 12px",
                fontSize: 13,
                outline: "none",
              }}
            />
          </form>
          <button
            onClick={() => navigate(`/p/${encodeURIComponent(projectName!)}/new`)}
            style={{
              padding: "7px 14px",
              borderRadius: 8,
              border: 0,
              background: "var(--accent)",
              color: "#fff",
              fontWeight: 600,
              fontSize: 13,
            }}
          >
            + New note
          </button>
          <button
            onClick={() => navigate(`/p/${encodeURIComponent(projectName!)}/review`)}
            style={{
              padding: "7px 14px",
              borderRadius: 8,
              border: "1px solid var(--border)",
              background: reviewCount ? "var(--accent-soft)" : "var(--panel-2)",
              color: "var(--text)",
              fontSize: 13,
            }}
          >
            Review{reviewCount ? ` (${reviewCount})` : ""}
          </button>
          <button
            onClick={removeProject}
            title="Delete project"
            style={{
              padding: "7px 14px",
              borderRadius: 8,
              border: "1px solid var(--border)",
              background: "var(--panel-2)",
              color: "var(--danger)",
              fontSize: 13,
            }}
          >
            Delete
          </button>
        </div>
      </header>
      {error && <div style={{ padding: 16, color: "var(--danger)" }}>{error}</div>}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "220px 1fr",
          flex: 1,
          overflow: "hidden",
        }}
      >
        {tree ? (
          <FolderTree root={tree} selectedPath={selectedDir} onSelect={setSelectedDir} />
        ) : (
          <div style={{ padding: 16, color: "var(--text-dim)" }}>Loading folders…</div>
        )}
        <div style={{ overflowY: "auto" }}>
          {results !== null && (
            <>
              <div style={{ padding: "10px 24px", color: "var(--text-dim)", fontSize: 12.5 }}>
                {searching
                  ? "Searching…"
                  : `${results.length} result${results.length === 1 ? "" : "s"} for “${query}” — Esc to clear`}
              </div>
              {results.map((hit, i) => (
                <button
                  key={`${hit.external_id ?? hit.file_path}-${i}`}
                  onClick={() => openNote(hit.external_id)}
                  style={{
                    display: "block",
                    width: "100%",
                    textAlign: "left",
                    padding: "14px 24px",
                    border: 0,
                    borderBottom: "1px solid var(--border)",
                    background: "transparent",
                    color: "var(--text)",
                  }}
                >
                  <div style={{ fontSize: 14.5, fontWeight: 600, marginBottom: 3 }}>
                    {hit.title}
                  </div>
                  {hit.matched_chunk && (
                    <div
                      style={{
                        color: "var(--text-dim)",
                        fontSize: 12.5,
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        whiteSpace: "nowrap",
                      }}
                    >
                      {hit.matched_chunk}
                    </div>
                  )}
                  <div style={{ fontSize: 11.5, color: "var(--text-dim)", marginTop: 4 }}>
                    {hit.file_path}
                  </div>
                </button>
              ))}
            </>
          )}
          {results === null && notes === null && (
            <div style={{ padding: 16, color: "var(--text-dim)" }}>Loading…</div>
          )}
          {results === null && notes?.length === 0 && (
            <div style={{ padding: 16, color: "var(--text-dim)" }}>No notes in this folder.</div>
          )}
          {results === null &&
            (notes ?? []).map((note) => (
            <button
              key={note.external_id ?? note.file_path}
              onClick={() =>
                navigate(
                  `/p/${encodeURIComponent(projectName!)}/note/${encodeURIComponent(note.external_id ?? "")}`,
                )
              }
              style={{
                display: "block",
                width: "100%",
                textAlign: "left",
                padding: "14px 24px",
                border: 0,
                borderBottom: "1px solid var(--border)",
                background: "transparent",
                color: "var(--text)",
              }}
            >
              <div style={{ fontSize: 14.5, fontWeight: 600, marginBottom: 3 }}>
                {note.title ?? note.name}
              </div>
              <div style={{ display: "flex", gap: 10, fontSize: 11.5, color: "var(--text-dim)" }}>
                <span>{note.file_path?.split("/").slice(0, -1).join("/")}</span>
                <span>{formatDate(note.updated_at)}</span>
                {note.note_type && <span style={{ color: "var(--tag)" }}>#{note.note_type}</span>}
              </div>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
