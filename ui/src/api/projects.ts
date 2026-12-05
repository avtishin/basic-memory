import { apiFetch } from "./client";
import type { ProjectList } from "./types";

export function listProjects(): Promise<ProjectList> {
  return apiFetch<ProjectList>("/v2/projects/");
}
