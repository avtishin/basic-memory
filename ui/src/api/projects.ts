import { apiFetch } from "./client";
import type { ProjectList } from "./types";

export function listProjects(): Promise<ProjectList> {
  return apiFetch<ProjectList>("/v2/projects/");
}

export function createProject(
  name: string,
  path?: string,
): Promise<{ new_project?: { name: string } }> {
  return apiFetch("/v2/projects/", {
    method: "POST",
    body: JSON.stringify({ name, path: path || null, set_default: false }),
  });
}

export function deleteProject(externalId: string): Promise<unknown> {
  return apiFetch(`/v2/projects/${externalId}?delete_notes=false`, { method: "DELETE" });
}

export interface ProjectIndexStatus {
  total_files: number;
  readiness: {
    phase: string;
    last_indexed_at: string | null;
    files_on_disk: number;
    indexed_entities: number;
  };
}

export function getProjectStatus(externalId: string): Promise<ProjectIndexStatus> {
  return apiFetch<ProjectIndexStatus>(`/v2/projects/${externalId}/status`);
}

export interface MaintenanceRunResult {
  day: string;
  is_clean: boolean;
  note_file_path: string;
}

export function runMaintenance(externalId: string): Promise<MaintenanceRunResult> {
  return apiFetch<MaintenanceRunResult>(`/v2/projects/${externalId}/maintenance/run`, {
    method: "POST",
  });
}
