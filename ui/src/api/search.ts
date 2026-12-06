import { apiFetch } from "./client";
import type { SearchResponse } from "./types";

/**
 * Full-text search within one project. The v2 search endpoint uses the HTTP
 * QUERY method (a safe, idempotent request with a body).
 */
export function searchProject(
  projectExternalId: string,
  text: string,
): Promise<SearchResponse> {
  return apiFetch<SearchResponse>(`/v2/projects/${projectExternalId}/search/?page_size=20`, {
    method: "QUERY",
    body: JSON.stringify({ text }),
  });
}
