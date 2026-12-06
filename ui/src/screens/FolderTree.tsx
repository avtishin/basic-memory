import { useState } from "react";
import type { DirectoryNode } from "../api/types";

const rowStyle = (active: boolean): React.CSSProperties => ({
  display: "flex",
  alignItems: "center",
  gap: 8,
  padding: "6px 8px",
  borderRadius: 7,
  fontSize: 13,
  cursor: "pointer",
  border: 0,
  width: "100%",
  textAlign: "left",
  background: active ? "var(--accent-soft)" : "transparent",
  color: active ? "var(--text)" : "var(--text-dim)",
});

function FolderRow({
  node,
  depth,
  selectedPath,
  onSelect,
}: {
  node: DirectoryNode;
  depth: number;
  selectedPath: string;
  onSelect: (path: string) => void;
}) {
  const [open, setOpen] = useState(depth < 1);
  const path = node.directory_path;
  const active = selectedPath === path;
  const hasChildren = node.children.some((c) => c.type === "directory");

  return (
    <>
      <button
        style={{ ...rowStyle(active), paddingLeft: 8 + depth * 16 }}
        aria-expanded={hasChildren ? open : undefined}
        onClick={() => {
          onSelect(path);
          if (hasChildren) setOpen(!open);
        }}
      >
        <span style={{ width: 12, flexShrink: 0 }}>
          {hasChildren ? (open ? "▾" : "▸") : ""}
        </span>
        {node.name === "/" ? "All notes" : node.name}
      </button>
      {open &&
        node.children
          .filter((c) => c.type === "directory")
          .map((child) => (
            <FolderRow
              key={child.directory_path}
              node={child}
              depth={depth + 1}
              selectedPath={selectedPath}
              onSelect={onSelect}
            />
          ))}
    </>
  );
}

/** Folder tree mirroring the on-disk layout; folders only, per the mockup. */
export function FolderTree({
  root,
  selectedPath,
  onSelect,
}: {
  root: DirectoryNode;
  selectedPath: string;
  onSelect: (path: string) => void;
}) {
  return (
    <div
      style={{
        borderRight: "1px solid var(--border)",
        padding: "14px 10px",
        overflowY: "auto",
      }}
    >
      <div
        style={{
          fontSize: 11,
          textTransform: "uppercase",
          letterSpacing: ".06em",
          color: "var(--text-dim)",
          padding: "0 8px 8px",
        }}
      >
        Folders
      </div>
      <FolderRow node={root} depth={0} selectedPath={selectedPath} onSelect={onSelect} />
    </div>
  );
}
