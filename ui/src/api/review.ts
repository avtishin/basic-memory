import { apiFetch } from "./client";
import { getNoteContent, saveNote } from "./notes";

export interface ReviewQueueItem {
  external_id: string;
  title: string;
  file_path: string;
  updated_by?: string | null;
}

export function getReviewQueue(projectExternalId: string): Promise<{
  items: ReviewQueueItem[];
  total: number;
}> {
  return apiFetch(`/v2/projects/${projectExternalId}/review/queue`);
}

/**
 * Mark a note reviewed: rewrite it unchanged. The client stamps human
 * provenance on every request, so updated_by flips to human:web-ui and the
 * note leaves the agent queue. No separate review state exists to drift.
 */
export async function markReviewed(
  projectExternalId: string,
  item: ReviewQueueItem,
): Promise<void> {
  const content = await getNoteContent(projectExternalId, item.external_id);
  const directory = item.file_path.split("/").slice(0, -1).join("/") || "/";
  const fileName = item.file_path.split("/").pop() ?? `${item.title}.md`;
  await saveNote(projectExternalId, {
    title: item.title,
    directory,
    file_name: fileName,
    content,
  });
}
