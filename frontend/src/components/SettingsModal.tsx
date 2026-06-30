import { useState } from "react";

import { config } from "../config";
import { useApp } from "../contexts/AppContext";
import type { UserSettings } from "../types";
import { IconClose, IconLogout } from "./icons";

export default function SettingsModal() {
  const { user, settingsOpen, closeSettings, updateUser, logout, theme, setTheme } = useApp();
  const [name, setName] = useState(user?.name ?? "");
  const [plan, setPlan] = useState(user?.plan ?? config.plans[0]);
  const [settings, setSettings] = useState<UserSettings>(
    user?.settings ?? {
      show_citations: true,
      show_trace: true,
      stream_responses: true,
      compact_density: false,
    }
  );
  const [saved, setSaved] = useState(false);

  if (!settingsOpen || !user) return null;

  const toggle = (key: keyof UserSettings) =>
    setSettings((s) => ({ ...s, [key]: !s[key] }));

  const onSave = async () => {
    await updateUser({ name: name.trim() || user.name, plan, settings });
    setSaved(true);
    setTimeout(() => setSaved(false), 1500);
  };

  const TOGGLES: { key: keyof UserSettings; label: string; hint: string }[] = [
    { key: "show_citations", label: "Show citations", hint: "Display inline source markers in answers." },
    { key: "show_trace", label: "Show retrieval trace", hint: "Expose retrieved chunks and scores." },
    { key: "stream_responses", label: "Stream responses", hint: "Type out answers as they generate." },
    { key: "compact_density", label: "Compact density", hint: "Tighter spacing across the UI." },
  ];

  return (
    <div className="modal-overlay" onClick={closeSettings}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <h2 className="modal-title">Settings</h2>
          <button className="icon-btn" onClick={closeSettings} aria-label="Close">
            <IconClose size={18} />
          </button>
        </div>

        <div className="modal-body">
          <section className="settings-section">
            <h3 className="settings-h3">Profile</h3>
            <label className="field">
              <span className="field-label">Display name</span>
              <input
                className="field-input"
                value={name}
                onChange={(e) => setName(e.target.value)}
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
            <div className="field-static">
              <span className="field-label">Email</span>
              <span className="field-readonly">{user.email}</span>
            </div>
          </section>

          <section className="settings-section">
            <h3 className="settings-h3">Appearance</h3>
            <div className="theme-switch">
              <button
                className={`theme-opt ${theme === "light" ? "active" : ""}`}
                onClick={() => setTheme("light")}
              >
                Light
              </button>
              <button
                className={`theme-opt ${theme === "dark" ? "active" : ""}`}
                onClick={() => setTheme("dark")}
              >
                Dark
              </button>
            </div>
          </section>

          <section className="settings-section">
            <h3 className="settings-h3">Preferences</h3>
            {TOGGLES.map((t) => (
              <div className="toggle-row" key={t.key}>
                <div>
                  <div className="toggle-label">{t.label}</div>
                  <div className="toggle-hint">{t.hint}</div>
                </div>
                <button
                  className={`switch ${settings[t.key] ? "on" : ""}`}
                  onClick={() => toggle(t.key)}
                  aria-pressed={settings[t.key]}
                >
                  <span className="switch-knob" />
                </button>
              </div>
            ))}
          </section>
        </div>

        <div className="modal-foot">
          <button className="ghost-btn danger" onClick={logout}>
            <IconLogout size={16} /> Sign out
          </button>
          <div className="modal-foot-right">
            {saved && <span className="saved-note">Saved</span>}
            <button className="primary-btn" onClick={onSave}>
              Save changes
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
