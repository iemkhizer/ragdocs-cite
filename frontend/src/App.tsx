import { useEffect } from "react";

import ChatApp from "./components/ChatApp";
import { applyTheme, config } from "./config";

export default function App() {
  useEffect(() => {
    applyTheme();
  }, []);

  return (
    <div className="page">
      <header className="page-header">
        <div className="brand">
          <span className="brand-logo">{config.logoEmoji}</span>
          <div>
            <h1 className="brand-title">{config.title}</h1>
            <p className="brand-subtitle">{config.subtitle}</p>
          </div>
        </div>
      </header>
      <main className="page-main">
        <ChatApp />
      </main>
    </div>
  );
}
