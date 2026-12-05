import { useEffect, useState } from "react";
import { useNavigate, useOutletContext, useParams } from "react-router-dom";
import { getDirectoryStructure, listDirectory } from "../api/directories";
import type { DirectoryNode, ProjectItem } from "../api/types";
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
  const { projects } = useOutletContext<{ projects: ProjectItem[] | null }>();
  const navigate = useNavigate();

  const project = projects?.find((p) => p.name === projectName) ?? null;

  const [tree, setTree] = useState<DirectoryNode | null>(null);
  const [selectedDir, setSelectedDir] = useState("/");
  const [notes, setNotes] = useState<DirectoryNode[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!project) return;
    setTree(null);
    setSelectedDir("/");
    setError(null);
    getDirectoryStructure(project.external_id)
      .then(setTree)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load folders"));
  }, [project?.external_id]);

  useEffect(() => {
    if (!project) return;
    setNotes(null);
    listDirectory(project.external_id, selectedDir)
      .then((page) => setNotes(page.nodes.filter((n) => n.type === "file")))
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load notes"));
  }, [project?.external_id, selectedDir]);

  if (projects && !project) {
    return <div style={{ padding: 28, color: "var(--danger)" }}>Project not found: {projectName}</div>;
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%", overflow: "hidden" }}>
      <header style={{ padding: "16px 24px 12px", borderBottom: "1px solid var(--border)" }}>
        <div style={{ color: "var(--text-dim)", fontSize: 12.5 }}>Home › {projectName}</div>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <h1 style={{ fontSize: 20, fontWeight: 650 }}>{projectName}</h1>
          <div style={{ flex: 1 }} />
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
          {notes === null && <div style={{ padding: 16, color: "var(--text-dim)" }}>Loading…</div>}
          {notes?.length === 0 && (
            <div style={{ padding: 16, color: "var(--text-dim)" }}>No notes in this folder.</div>
          )}
          {(notes ?? []).map((note) => (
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
