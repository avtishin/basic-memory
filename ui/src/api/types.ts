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
