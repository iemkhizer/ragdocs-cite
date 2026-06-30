import { useEffect } from "react";

import ChatApp from "../components/ChatApp";
import { IconLogo } from "../components/icons";
import { config } from "../config";
import { applyThemeMode, getInitialTheme } from "../theme";

// Compact chat UI intended to be embedded (via iframe) on a client site.
export default function Widget() {
  useEffect(() => {
    applyThemeMode(getInitialTheme());
  }, []);

  return (
    <div className="widget-root">
      <div className="widget-header">
        <span className="brand-logo">
          <IconLogo size={18} />
        </span>
        <h1 className="brand-title">{config.title}</h1>
      </div>
      <ChatApp compact />
    </div>
  );
}
