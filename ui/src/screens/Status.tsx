import { useEffect, useState } from "react";
import { useOutletContext } from "react-router-dom";
import { getProjectStatus, runMaintenance } from "../api/projects";
import type { ProjectIndexStatus } from "../api/projects";
import type { ProjectItem } from "../api/types";
import type { ShellContext } from "./Shell";

const phaseColor = (phase: string): string =>
  phase === "ready" ? "#4caf7d" : phase === "error" ? "var(--danger)" : "var(--accent)";

/** Per-project index/sync status, one row per project. */
export function Status() {
  const { projects } = useOutletContext<ShellContext>();
  const [statuses, setStatuses] = useState<Record<string, ProjectIndexStatus | string>>({});
  const [maintenanceNote, setMaintenanceNote] = useState<Record<string, string>>({});

  async function runPass(externalId: string) {
    try {
      const result = await runMaintenance(externalId);
      setMaintenanceNote((prev) => ({
        ...prev,
        [externalId]: result.is_clean ? "clean" : `report: ${result.note_file_path}`,
      }));
    } catch (err) {
      setMaintenanceNote((prev) => ({
        ...prev,
        [externalId]: err instanceof Error ? err.message : "failed",
      }));
    }
  }

  useEffect(() => {
    if (!projects) return;
    for (const project of projects) {
      getProjectStatus(project.external_id)
        .then((status) => setStatuses((prev) => ({ ...prev, [project.external_id]: status })))
        .catch((err) =>
          setStatuses((prev) => ({
            ...prev,
            [project.external_id]: err instanceof Error ? err.message : "unavailable",
          })),
        );
    }
  }, [projects]);

  const cell: React.CSSProperties = { padding: "10px 14px", fontSize: 13 };

  return (
    <div style={{ padding: 28, overflowY: "auto" }}>
      <div style={{ color: "var(--text-dim)", fontSize: 12.5 }}>Home › Status</div>
      <h1 style={{ fontSize: 20, fontWeight: 650, margin: "4px 0 20px" }}>Index status</h1>
      <table style={{ borderCollapse: "collapse", minWidth: 640 }}>
        <thead>
          <tr style={{ color: "var(--text-dim)", fontSize: 12, textAlign: "left" }}>
            <th style={cell}>Project</th>
            <th style={cell}>Phase</th>
            <th style={cell}>Files on disk</th>
            <th style={cell}>Indexed entities</th>
            <th style={cell}>Last indexed</th>
            <th style={cell}>Maintenance</th>
          </tr>
        </thead>
        <tbody>
          {(projects ?? []).map((project: ProjectItem) => {
            const status = statuses[project.external_id];
            const loaded = status && typeof status !== "string";
            return (
              <tr key={project.external_id} style={{ borderTop: "1px solid var(--border)" }}>
                <td style={cell}>{project.name}</td>
                {typeof status === "string" ? (
                  <td style={{ ...cell, color: "var(--danger)" }} colSpan={5}>
                    {status}
                  </td>
                ) : (
                  <>
                    <td style={cell}>
                      <span
                        style={{
                          color: loaded ? phaseColor(status.readiness.phase) : "var(--text-dim)",
                          fontWeight: 600,
                        }}
                      >
                        {loaded ? status.readiness.phase : "…"}
                      </span>
                    </td>
                    <td style={cell}>{loaded ? status.readiness.files_on_disk : "…"}</td>
                    <td style={cell}>{loaded ? status.readiness.indexed_entities : "…"}</td>
                    <td style={{ ...cell, color: "var(--text-dim)" }}>
                      {loaded && status.readiness.last_indexed_at
                        ? new Date(status.readiness.last_indexed_at).toLocaleString()
                        : "—"}
                    </td>
                    <td style={cell}>
                      <button
                        onClick={() => runPass(project.external_id)}
                        style={{
                          padding: "4px 10px",
                          borderRadius: 7,
                          border: "1px solid var(--border)",
                          background: "var(--panel-2)",
                          color: "var(--text)",
                          fontSize: 12,
                        }}
                      >
                        Run pass
                      </button>
                      {maintenanceNote[project.external_id] && (
                        <span style={{ marginLeft: 8, fontSize: 11.5, color: "var(--text-dim)" }}>
                          {maintenanceNote[project.external_id]}
                        </span>
                      )}
                    </td>
                  </>
                )}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
