import { useEffect, useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { getToken, onAuthFailure } from "./api/client";
import { Login } from "./screens/Login";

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
        <Route
          path="*"
          element={
            <div style={{ padding: 40, color: "var(--text-dim)" }}>
              Signed in. The project shell arrives in Task 10.
            </div>
          }
        />
      </Routes>
    </BrowserRouter>
  );
}
