import { useEffect } from "react";

import ChatApp from "../components/ChatApp";
import { applyTheme, config } from "../config";

// Compact chat UI intended to be embedded (via iframe) on a client site.
export default function Widget() {
  useEffect(() => {
    applyTheme();
  }, []);

  return (
    <div className="widget-root">
      <div className="widget-header">
        <span className="brand-logo">{config.logoEmoji}</span>
        <h1 className="brand-title">{config.title}</h1>
      </div>
      <ChatApp compact />
    </div>
  );
}
