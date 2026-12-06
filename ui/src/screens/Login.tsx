import { useState } from "react";
import { ApiError, setToken, validateToken } from "../api/client";

const styles = {
  wrap: {
    display: "grid",
    placeItems: "center",
    height: "100vh",
  },
  card: {
    width: 360,
    background: "var(--panel)",
    border: "1px solid var(--border)",
    borderRadius: 14,
    padding: "32px 28px",
  },
  logo: { display: "flex", alignItems: "center", gap: 10, marginBottom: 6 },
  mark: {
    width: 30,
    height: 30,
    borderRadius: 8,
    display: "grid",
    placeItems: "center",
    background: "linear-gradient(135deg, var(--accent), #7c5cff)",
    fontWeight: 700,
    color: "#fff",
  },
  sub: { color: "var(--text-dim)", fontSize: 13, marginBottom: 22 },
  label: { display: "block", fontSize: 12, color: "var(--text-dim)", marginBottom: 6 },
  input: {
    width: "100%",
    background: "var(--panel-2)",
    border: "1px solid var(--border)",
    color: "var(--text)",
    borderRadius: "var(--radius)",
    padding: "10px 12px",
    font: '13px ui-monospace, "SF Mono", Menlo, monospace',
    outline: "none",
  },
  error: {
    marginTop: 10,
    padding: "8px 12px",
    borderRadius: 8,
    background: "rgba(229,83,75,.12)",
    color: "var(--danger)",
    fontSize: 12.5,
  },
  button: {
    width: "100%",
    marginTop: 16,
    padding: "10px 12px",
    border: 0,
    background: "var(--accent)",
    color: "#fff",
    borderRadius: "var(--radius)",
    fontSize: 14,
    fontWeight: 600,
  },
  hint: { marginTop: 16, color: "var(--text-dim)", fontSize: 12 },
} as const;

export function Login({ onSuccess }: { onSuccess: () => void }) {
  const [token, setTokenInput] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!token.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      if (await validateToken(token.trim())) {
        setToken(token.trim());
        onSuccess();
      } else {
        setError("Invalid token. Check the value and try again.");
      }
    } catch (err) {
      setError(
        err instanceof ApiError
          ? `Server returned ${err.status}. Check the server logs.`
          : "Could not reach the server. Is basic-memory serve running?",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={styles.wrap}>
      <form style={styles.card} onSubmit={submit}>
        <div style={styles.logo}>
          <div style={styles.mark}>B</div>
          <div style={{ fontWeight: 650, fontSize: 16 }}>Basic Memory</div>
        </div>
        <div style={styles.sub}>Enter the instance access token to continue.</div>
        <label style={styles.label} htmlFor="token">
          Access token
        </label>
        <input
          id="token"
          style={styles.input}
          type="password"
          placeholder="BASIC_MEMORY_AUTH_TOKEN"
          value={token}
          onChange={(e) => setTokenInput(e.target.value)}
          autoFocus
        />
        {error && <div style={styles.error}>{error}</div>}
        <button style={styles.button} type="submit" disabled={busy}>
          {busy ? "Checking…" : "Sign in"}
        </button>
        <div style={styles.hint}>
          The token is stored only in this browser and sent as a Bearer header.
        </div>
      </form>
    </div>
  );
}
