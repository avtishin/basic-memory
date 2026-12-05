import { apiFetch } from "./client";
import type { DirectoryListResponse, DirectoryNode } from "./types";

/** Folder-only tree for navigation (no files). */
export function getDirectoryStructure(projectExternalId: string): Promise<DirectoryNode> {
  return apiFetch<DirectoryNode>(`/v2/projects/${projectExternalId}/directory/structure`);
}

/** One directory's contents (folders first, then files). */
export function listDirectory(
  projectExternalId: string,
  dirName: string,
): Promise<DirectoryListResponse> {
  const params = new URLSearchParams({ dir_name: dirName, depth: "1", page_size: "200" });
  return apiFetch<DirectoryListResponse>(
    `/v2/projects/${projectExternalId}/directory/list?${params}`,
  );
}
