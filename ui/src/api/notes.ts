import { apiFetch, apiFetchText } from "./client";
import type { EntityResponse, WriteNoteResult } from "./types";

export function getEntity(projectExternalId: string, entityId: string): Promise<EntityResponse> {
  return apiFetch<EntityResponse>(`/v2/projects/${projectExternalId}/knowledge/entities/${entityId}`);
}

/** Raw accepted markdown of a note (the canonical bytes). */
export function getNoteContent(projectExternalId: string, entityId: string): Promise<string> {
  return apiFetchText(`/v2/projects/${projectExternalId}/resource/${entityId}`);
}

/**
 * Save a note's raw markdown. Last-writer-wins (overwrite without a checksum
 * precondition): the UI is a single-owner surface, and the canonical write
 * path still guards the file bytes server-side. `file_name` is omitted to let
 * the server derive it from the title (an empty string is a 422).
 */
export function saveNote(
  projectExternalId: string,
  note: { title: string; directory: string; file_name?: string; content: string },
  overwrite = true,
): Promise<WriteNoteResult> {
  return apiFetch<WriteNoteResult>(`/v2/projects/${projectExternalId}/knowledge/write`, {
    method: "POST",
    body: JSON.stringify({ note: { ...note, note_type: "note" }, overwrite }),
  });
}

export function deleteNote(projectExternalId: string, entityId: string): Promise<unknown> {
  return apiFetch(`/v2/projects/${projectExternalId}/knowledge/entities/${entityId}`, {
    method: "DELETE",
  });
}
