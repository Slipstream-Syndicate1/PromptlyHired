import { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";
import BrandLogo from "../components/BrandLogo.jsx";
import "../components/DemoBanner.css";

export default function Login() {
  const { login, startDemo } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await login(email, password);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const tryDemo = async () => {
    setBusy(true);
    setError("");
    try {
      await startDemo();
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  };

  return (
    <div className="auth">
      <form className="auth-card" onSubmit={submit}>
        <BrandLogo />
        <h1>Welcome back</h1>
        <p className="sub">Tailor your resume to any job in minutes.</p>

        {error && <div className="alert error">{error}</div>}

        <label className="field">
          <span>Email</span>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
            required
          />
        </label>

        <label className="field">
          <span>Password</span>
          <input
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />
        </label>

        <p className="fine-print" style={{ marginTop: -4, textAlign: 'right' }}>
          <Link to="/forgot-password">Forgot password?</Link>
        </p>

        <button className="btn primary block" type="submit" disabled={busy}>
          {busy ? "Signing in…" : "Sign in"}
        </button>

        <button className="btn block auth-demo" type="button" onClick={tryDemo} disabled={busy}>
          Look around first
        </button>
        <p className="fine-print" style={{ textAlign: "center" }}>
          Opens a sample account with a resume and applications already in it. No sign-up needed.
        </p>

        <p className="sub" style={{ marginTop: 16, marginBottom: 0 }}>
          No account? <Link to="/signup">Create one</Link>
        </p>
      </form>
    </div>
  );
}
