import { useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate, useParams } from "react-router-dom";
import { listProjects } from "../api/projects";
import type { ProjectItem } from "../api/types";

const ACTIVE_PROJECT_KEY = "bm_active_project";

export function getActiveProjectName(): string | null {
  return localStorage.getItem(ACTIVE_PROJECT_KEY);
}

export function setActiveProjectName(name: string): void {
  localStorage.setItem(ACTIVE_PROJECT_KEY, name);
}

/** Deterministic badge color per project, from the mockup palette. */
const BADGE_COLORS = ["#3a7d44", "#6b4fbb", "#a3522f", "#2f6fa3", "#8a5a2b", "#5b6770"];
function badgeColor(name: string): string {
  let hash = 0;
  for (const ch of name) hash = (hash * 31 + ch.charCodeAt(0)) | 0;
  return BADGE_COLORS[Math.abs(hash) % BADGE_COLORS.length];
}

function initials(name: string): string {
  return name
    .split(/[\s-_]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]!.toUpperCase())
    .join("");
}

const s = {
  layout: { display: "grid", gridTemplateColumns: "240px 1fr", height: "100vh" },
  sidebar: {
    background: "var(--sidebar)",
    borderRight: "1px solid var(--border)",
    display: "flex",
    flexDirection: "column",
    padding: "14px 10px",
    gap: 2,
    overflowY: "auto",
  },
  brand: { display: "flex", alignItems: "center", gap: 9, padding: "4px 8px 14px" },
  mark: {
    width: 26,
    height: 26,
    borderRadius: 7,
    display: "grid",
    placeItems: "center",
    background: "linear-gradient(135deg, var(--accent), #7c5cff)",
    fontWeight: 700,
    color: "#fff",
    fontSize: 13,
  },
  sectionLabel: {
    fontSize: 11,
    textTransform: "uppercase",
    letterSpacing: ".06em",
    color: "var(--text-dim)",
    padding: "16px 10px 6px",
  },
  footer: { marginTop: "auto", padding: 10 },
  newProject: {
    display: "block",
    width: "100%",
    textAlign: "center",
    padding: 7,
    borderRadius: 8,
    fontSize: 12.5,
    border: "1px dashed var(--border)",
    color: "var(--text-dim)",
    background: "none",
  },
} as const;

function navLinkStyle({ isActive }: { isActive: boolean }): React.CSSProperties {
  return {
    display: "flex",
    alignItems: "center",
    gap: 9,
    padding: "7px 10px",
    borderRadius: 8,
    fontSize: 13.5,
    textDecoration: "none",
    color: isActive ? "var(--text)" : "var(--text-dim)",
    background: isActive ? "var(--panel-2)" : "transparent",
  };
}

/**
 * App shell behind the token gate: project sidebar + routed content.
 * The active project survives reloads via localStorage.
 */
export interface ShellContext {
  projects: ProjectItem[] | null;
  refreshProjects: () => void;
}

export function Shell() {
  const [projects, setProjects] = useState<ProjectItem[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const { projectName } = useParams();
  const navigate = useNavigate();

  function refreshProjects() {
    listProjects()
      .then((list) => setProjects(list.projects))
      .catch((err) => setLoadError(err instanceof Error ? err.message : "Failed to load projects"));
  }

  useEffect(refreshProjects, []);

  useEffect(() => {
    if (projectName) setActiveProjectName(projectName);
  }, [projectName]);

  // Landing on / with no project selected: go to the remembered or first project.
  useEffect(() => {
    if (projectName || !projects || projects.length === 0) return;
    const remembered = getActiveProjectName();
    const target =
      (remembered && projects.find((p) => p.name === remembered)?.name) ?? projects[0]!.name;
    navigate(`/p/${encodeURIComponent(target)}`, { replace: true });
  }, [projectName, projects, navigate]);

  return (
    <div style={s.layout}>
      <aside style={s.sidebar}>
        <div style={s.brand}>
          <div style={s.mark}>B</div>
          <div style={{ fontWeight: 650 }}>Basic Memory</div>
        </div>
        <NavLink to="/" end style={navLinkStyle}>
          ⌂&nbsp; Home
        </NavLink>
        <NavLink to="/status" style={navLinkStyle}>
          ◔&nbsp; Status
        </NavLink>
        <div style={s.sectionLabel}>Projects</div>
        {loadError && (
          <div style={{ color: "var(--danger)", fontSize: 12.5, padding: "4px 10px" }}>
            {loadError}
          </div>
        )}
        {(projects ?? []).map((p) => (
          <NavLink
            key={p.external_id}
            to={`/p/${encodeURIComponent(p.name)}`}
            style={navLinkStyle}
          >
            <span
              style={{
                width: 20,
                height: 20,
                borderRadius: 6,
                fontSize: 10,
                fontWeight: 700,
                display: "grid",
                placeItems: "center",
                color: "#fff",
                background: badgeColor(p.name),
                flexShrink: 0,
              }}
            >
              {initials(p.display_name ?? p.name)}
            </span>
            {p.display_name ?? p.name}
          </NavLink>
        ))}
        {projects && projects.length === 0 && (
          <div style={{ color: "var(--text-dim)", fontSize: 12.5, padding: "4px 10px" }}>
            No projects yet
          </div>
        )}
        <div style={s.footer}>
          <button style={s.newProject} onClick={() => navigate("/projects/new")}>
            + New project
          </button>
        </div>
      </aside>
      <main style={{ overflow: "hidden", display: "flex", flexDirection: "column" }}>
        <Outlet context={{ projects, refreshProjects } satisfies ShellContext} />
      </main>
    </div>
  );
}
