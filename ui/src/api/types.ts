/** Response shapes of the v2 API endpoints the UI consumes. */

export interface ProjectItem {
  id: number;
  external_id: string;
  name: string;
  path: string;
  is_default: boolean;
  display_name?: string | null;
}

export interface ProjectList {
  projects: ProjectItem[];
  default_project: string | null;
}

export interface DirectoryNode {
  name: string;
  file_path?: string;
  directory_path: string;
  type: "directory" | "file";
  children: DirectoryNode[];
  title?: string;
  permalink?: string;
  external_id?: string;
  note_type?: string;
  updated_at?: string;
}

export interface DirectoryListResponse {
  nodes: DirectoryNode[];
  page: number;
  page_size: number;
  total: number;
  has_more: boolean;
}

export interface EntityResponse {
  external_id: string;
  id: number;
  title: string;
  note_type: string;
  content_type: string;
  permalink?: string | null;
  file_path: string;
  content?: string | null;
}

export interface WriteNoteResult {
  // Discriminated union from the server: only created/updated are success;
  // the rest arrive with HTTP 200 and must be surfaced as errors by callers.
  kind: "created" | "updated" | "already_exists" | "locked" | "target_moved" | "revision_conflict";
  entity?: EntityResponse;
}

export interface SearchResult {
  title: string;
  type: string;
  score: number;
  external_id?: string | null;
  permalink?: string | null;
  file_path: string;
  matched_chunk?: string | null;
  updated_at?: string | null;
}

export interface SearchResponse {
  results: SearchResult[];
  current_page: number;
  page_size: number;
  total: number;
  has_more: boolean;
}
