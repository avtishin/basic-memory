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
