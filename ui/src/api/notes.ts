import { apiFetch, getToken } from "./client";
import type { EntityResponse, WriteNoteResult } from "./types";

export function getEntity(projectExternalId: string, entityId: string): Promise<EntityResponse> {
  return apiFetch<EntityResponse>(`/v2/projects/${projectExternalId}/knowledge/entities/${entityId}`);
}

/** Raw accepted markdown of a note (the canonical bytes). */
export async function getNoteContent(
  projectExternalId: string,
  entityId: string,
): Promise<string> {
  const token = getToken();
  const response = await fetch(`/v2/projects/${projectExternalId}/resource/${entityId}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
  });
  if (!response.ok) {
    throw new Error(`Failed to load note content (HTTP ${response.status})`);
  }
  return response.text();
}

/**
 * Save a note's raw markdown. Last-writer-wins (overwrite without a checksum
 * precondition): the UI is a single-owner surface, and the canonical write
 * path still guards the file bytes server-side.
 */
export function saveNote(
  projectExternalId: string,
  note: { title: string; directory: string; file_name: string; content: string },
): Promise<WriteNoteResult> {
  return apiFetch<WriteNoteResult>(`/v2/projects/${projectExternalId}/knowledge/write`, {
    method: "POST",
    body: JSON.stringify({ note: { ...note, note_type: "note" }, overwrite: true }),
  });
}

export function deleteNote(projectExternalId: string, entityId: string): Promise<unknown> {
  return apiFetch(`/v2/projects/${projectExternalId}/knowledge/entities/${entityId}`, {
    method: "DELETE",
  });
}
