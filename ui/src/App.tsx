import { useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { getToken, onAuthFailure } from "./api/client";
import { Login } from "./screens/Login";
import { NewNote } from "./screens/NewNote";
import { Note } from "./screens/Note";
import { Project } from "./screens/Project";
import { Shell } from "./screens/Shell";

/**
 * App root: token gate first, router behind it. Any 401 from the API client
 * clears the token and drops the user back to the login screen.
 */
export function App() {
  const [authed, setAuthed] = useState(() => getToken() !== null);

  useEffect(() => onAuthFailure(() => setAuthed(false)), []);

  if (!authed) {
    return <Login onSuccess={() => setAuthed(true)} />;
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Shell />}>
          <Route path="/" element={null} />
          <Route path="/p/:projectName" element={<Project />} />
          <Route path="/p/:projectName/note/:entityId" element={<Note />} />
          <Route path="/p/:projectName/new" element={<NewNote />} />
          <Route
            path="/status"
            element={<div style={{ padding: 28, color: "var(--text-dim)" }}>Status — Task 16</div>}
          />
          <Route
            path="/projects/new"
            element={<div style={{ padding: 28, color: "var(--text-dim)" }}>New project — Task 15</div>}
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
