import { useParams } from "react-router-dom";

/**
 * Project view placeholder for Task 10: the folder tree, note list, and
 * search arrive in Tasks 11-14. Renders the routed project name so sidebar
 * switching is verifiable end-to-end.
 */
export function Project() {
  const { projectName } = useParams();
  return (
    <div style={{ padding: 28 }}>
      <div style={{ color: "var(--text-dim)", fontSize: 12.5 }}>Home › {projectName}</div>
      <h1 style={{ fontSize: 20, fontWeight: 650, marginTop: 4 }}>{projectName}</h1>
      <p style={{ color: "var(--text-dim)", marginTop: 12 }}>
        Folder tree and notes arrive in the next tasks.
      </p>
    </div>
  );
}
