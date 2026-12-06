import { useEffect, useState } from "react";
import { useNavigate, useOutletContext, useParams } from "react-router-dom";
import { getDirectoryStructure } from "../api/directories";
import { saveNote } from "../api/notes";
import type { DirectoryNode, ProjectItem } from "../api/types";

function collectDirectories(node: DirectoryNode, acc: string[] = []): string[] {
  acc.push(node.directory_path);
  for (const child of node.children) {
    if (child.type === "directory") collectDirectories(child, acc);
  }
  return acc;
}

const input: React.CSSProperties = {
  width: "100%",
  background: "var(--panel-2)",
  border: "1px solid var(--border)",
  color: "var(--text)",
  borderRadius: "var(--radius)",
  padding: "10px 12px",
  outline: "none",
};

/** Create a note: title + folder + markdown body, written via the /write endpoint. */
export function NewNote() {
  const { projectName } = useParams();
  const { projects } = useOutletContext<{ projects: ProjectItem[] | null }>();
  const navigate = useNavigate();
  const project = projects?.find((p) => p.name === projectName) ?? null;

  const [folders, setFolders] = useState<string[]>(["/"]);
  const [title, setTitle] = useState("");
  const [folder, setFolder] = useState("/");
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!project) return;
    getDirectoryStructure(project.external_id)
      .then((tree) => setFolders(collectDirectories(tree)))
      .catch(() => setFolders(["/"]));
  }, [project?.external_id]);

  async function create() {
    if (!project || !title.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      const result = await saveNote(
        project.external_id,
        {
          title: title.trim(),
          directory: folder,
          content: body || `# ${title.trim()}\n`,
        },
        false, // create, never overwrite an existing note silently
      );
      if (result.kind !== "created") {
        setError(
          result.kind === "already_exists"
            ? "A note with this title already exists in that folder."
            : `Create did not land: ${result.kind.replace("_", " ")}`,
        );
        setBusy(false);
        return;
      }
      navigate(`/p/${encodeURIComponent(projectName!)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Create failed");
      setBusy(false);
    }
  }

  return (
    <div style={{ padding: 28, maxWidth: 720, overflowY: "auto" }}>
      <div style={{ color: "var(--text-dim)", fontSize: 12.5 }}>Home › {projectName} › New note</div>
      <h1 style={{ fontSize: 20, fontWeight: 650, margin: "4px 0 20px" }}>New note</h1>

      <label htmlFor="nn-title" style={{ display: "block", fontSize: 12, color: "var(--text-dim)", marginBottom: 6 }}>
        Title
      </label>
      <input id="nn-title"
        style={{ ...input, marginBottom: 14 }}
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        autoFocus
      />

      <label htmlFor="nn-folder" style={{ display: "block", fontSize: 12, color: "var(--text-dim)", marginBottom: 6 }}>
        Folder
      </label>
      <select id="nn-folder"
        style={{ ...input, marginBottom: 14 }}
        value={folder}
        onChange={(e) => setFolder(e.target.value)}
      >
        {folders.map((f) => (
          <option key={f} value={f}>
            {f === "/" ? "All notes (root)" : f}
          </option>
        ))}
      </select>

      <label htmlFor="nn-body" style={{ display: "block", fontSize: 12, color: "var(--text-dim)", marginBottom: 6 }}>
        Body (markdown)
      </label>
      <textarea id="nn-body"
        style={{ ...input, minHeight: 240, font: '13px/1.7 ui-monospace, "SF Mono", Menlo, monospace' }}
        value={body}
        onChange={(e) => setBody(e.target.value)}
        spellCheck={false}
      />

      {error && <div style={{ marginTop: 10, color: "var(--danger)" }}>{error}</div>}

      <div style={{ display: "flex", gap: 10, marginTop: 16 }}>
        <button
          onClick={() => navigate(`/p/${encodeURIComponent(projectName!)}`)}
          style={{
            padding: "8px 16px",
            borderRadius: 8,
            border: "1px solid var(--border)",
            background: "var(--panel-2)",
            color: "var(--text)",
          }}
        >
          Cancel
        </button>
        <button
          onClick={create}
          disabled={!title.trim() || busy}
          style={{
            padding: "8px 16px",
            borderRadius: 8,
            border: 0,
            background: "var(--accent)",
            color: "#fff",
            fontWeight: 600,
          }}
        >
          {busy ? "Creating…" : "Create note"}
        </button>
      </div>
    </div>
  );
}
