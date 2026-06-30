import type { ComponentType } from "react";

import { config } from "../config";
import { useApp } from "../contexts/AppContext";
import type { AppView } from "../types";
import {
  IconChart,
  IconFolder,
  IconLogo,
  IconMessage,
  IconMoon,
  IconPanelLeft,
  IconPlus,
  IconSettings,
  IconSun,
  IconUser,
} from "./icons";

interface NavItem {
  id: AppView;
  label: string;
  Icon: ComponentType<{ size?: number }>;
}

const NAV: NavItem[] = [
  { id: "chat", label: "Chat", Icon: IconMessage },
  { id: "analytics", label: "Analytics", Icon: IconChart },
  { id: "sources", label: "Sources", Icon: IconFolder },
];

interface SidebarProps {
  view: AppView;
  onNavigate: (view: AppView) => void;
  onNewChat: () => void;
  recent: string[];
  onSelectRecent: (question: string) => void;
  collapsed: boolean;
  onToggleCollapse: () => void;
}

export default function Sidebar({
  view,
  onNavigate,
  onNewChat,
  recent,
  onSelectRecent,
  collapsed,
  onToggleCollapse,
}: SidebarProps) {
  const { user, theme, toggleTheme, openSettings, offline } = useApp();

  return (
    <aside className={`sidebar ${collapsed ? "collapsed" : ""}`}>
      <div className="sidebar-top">
        <div className="sidebar-brand">
          <span className="sidebar-logo">
            <IconLogo size={20} />
          </span>
          <span className="sidebar-brand-name">{config.productName}</span>
          <button
            className="collapse-btn"
            onClick={onToggleCollapse}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            <IconPanelLeft size={18} />
          </button>
        </div>

        <button
          className="sidebar-profile"
          onClick={openSettings}
          title={collapsed ? `${user?.name ?? "Guest"} — settings` : "Edit profile & settings"}
        >
          <span className="avatar">
            <IconUser size={18} />
          </span>
          <div className="profile-meta">
            <span className="profile-name">{user?.name ?? "Guest"}</span>
            <span className="profile-plan">
              {user?.plan ?? "Free"} plan{offline ? " · offline" : ""}
            </span>
          </div>
        </button>

        <button className="new-chat" onClick={onNewChat} title="New chat">
          <IconPlus size={16} />
          <span className="btn-label">New chat</span>
        </button>

        <nav className="sidebar-nav">
          {NAV.map(({ id, label, Icon }) => (
            <button
              key={id}
              className={`nav-item ${view === id ? "active" : ""}`}
              onClick={() => onNavigate(id)}
              title={label}
            >
              <span className="nav-icon">
                <Icon size={18} />
              </span>
              <span className="nav-label">{label}</span>
            </button>
          ))}
        </nav>

        {recent.length > 0 && (
          <div className="sidebar-section">
            <div className="sidebar-section-title">Recent</div>
            <div className="recent-list">
              {recent.map((q, i) => (
                <button
                  key={`${q}-${i}`}
                  className="recent-item"
                  title={q}
                  onClick={() => onSelectRecent(q)}
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="sidebar-bottom">
        <div className="sidebar-actions">
          <button className="action-btn" onClick={toggleTheme} title="Toggle theme">
            {theme === "light" ? <IconMoon size={16} /> : <IconSun size={16} />}
            <span className="btn-label">{theme === "light" ? "Dark mode" : "Light mode"}</span>
          </button>
          <button className="action-btn" onClick={openSettings} title="Settings">
            <IconSettings size={16} />
            <span className="btn-label">Settings</span>
          </button>
        </div>
      </div>
    </aside>
  );
}
