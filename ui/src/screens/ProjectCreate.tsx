import { useState } from "react";
import { useNavigate, useOutletContext } from "react-router-dom";
import { createProject } from "../api/projects";
import type { ShellContext } from "./Shell";

const input: React.CSSProperties = {
  width: "100%",
  background: "var(--panel-2)",
  border: "1px solid var(--border)",
  color: "var(--text)",
  borderRadius: "var(--radius)",
  padding: "10px 12px",
  outline: "none",
};

/**
 * Create a project. Path is optional: the server defaults it to
 * <BASIC_MEMORY_PROJECT_ROOT>/<slug> on hosted instances.
 */
export function ProjectCreate() {
  const { refreshProjects } = useOutletContext<ShellContext>();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [path, setPath] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!name.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      await createProject(name.trim(), path.trim() || undefined);
      refreshProjects();
      navigate(`/p/${encodeURIComponent(name.trim())}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Create failed");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} style={{ padding: 28, maxWidth: 560 }}>
      <div style={{ color: "var(--text-dim)", fontSize: 12.5 }}>Home › New project</div>
      <h1 style={{ fontSize: 20, fontWeight: 650, margin: "4px 0 20px" }}>New project</h1>

      <label htmlFor="pc-name" style={{ display: "block", fontSize: 12, color: "var(--text-dim)", marginBottom: 6 }}>
        Name
      </label>
      <input id="pc-name"
        style={{ ...input, marginBottom: 14 }}
        value={name}
        onChange={(e) => setName(e.target.value)}
        autoFocus
      />

      <label htmlFor="pc-path" style={{ display: "block", fontSize: 12, color: "var(--text-dim)", marginBottom: 6 }}>
        Path (optional)
      </label>
      <input id="pc-path"
        style={{ ...input, marginBottom: 6 }}
        value={path}
        onChange={(e) => setPath(e.target.value)}
        placeholder="Defaults to the instance data volume"
      />
      <div style={{ fontSize: 12, color: "var(--text-dim)", marginBottom: 14 }}>
        On a hosted instance leave this empty — the project is created under the data volume.
      </div>

      {error && <div style={{ marginBottom: 10, color: "var(--danger)" }}>{error}</div>}

      <button
        type="submit"
        disabled={!name.trim() || busy}
        style={{
          padding: "8px 16px",
          borderRadius: 8,
          border: 0,
          background: "var(--accent)",
          color: "#fff",
          fontWeight: 600,
        }}
      >
        {busy ? "Creating…" : "Create project"}
      </button>
    </form>
  );
}
