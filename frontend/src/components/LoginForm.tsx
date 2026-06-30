import { useState } from "react";

import { config } from "../config";
import { useApp } from "../contexts/AppContext";
import { IconLogo } from "./icons";

export default function LoginForm() {
  const { login } = useApp();
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [plan, setPlan] = useState(config.plans[0]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const valid = email.includes("@") && name.trim().length > 0;

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!valid || busy) return;
    setBusy(true);
    setError(null);
    try {
      await login(email.trim(), name.trim(), plan);
    } catch {
      setError("Could not sign in. Please try again.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login-screen">
      <form className="login-card" onSubmit={onSubmit}>
        <div className="login-brand">
          <span className="login-logo">
            <IconLogo size={24} />
          </span>
          <span className="login-product">{config.productName}</span>
        </div>
        <h1 className="login-title">Welcome</h1>
        <p className="login-sub">Sign in to start asking your documentation.</p>

        <label className="field">
          <span className="field-label">Full name</span>
          <input
            className="field-input"
            type="text"
            value={name}
            placeholder="Sam Smith"
            onChange={(e) => setName(e.target.value)}
            autoFocus
          />
        </label>

        <label className="field">
          <span className="field-label">Email</span>
          <input
            className="field-input"
            type="email"
            value={email}
            placeholder="sam@company.com"
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>

        <label className="field">
          <span className="field-label">Plan</span>
          <select className="field-input" value={plan} onChange={(e) => setPlan(e.target.value)}>
            {config.plans.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>
        </label>

        {error && <p className="login-error">{error}</p>}

        <button className="login-btn" type="submit" disabled={!valid || busy}>
          {busy ? "Signing in…" : "Continue"}
        </button>
        <p className="login-foot">No password required — this is a lightweight demo profile.</p>
      </form>
    </div>
  );
}
