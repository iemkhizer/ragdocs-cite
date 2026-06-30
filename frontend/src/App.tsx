import { useCallback, useState } from "react";

import { config } from "./config";
import { AppProvider, useApp } from "./contexts/AppContext";
import type { AppView } from "./types";
import AnalyticsPage from "./components/AnalyticsPage";
import ChatApp from "./components/ChatApp";
import LoginForm from "./components/LoginForm";
import SettingsModal from "./components/SettingsModal";
import Sidebar from "./components/Sidebar";
import SourcesPage from "./components/SourcesPage";

function Shell() {
  const { user, ready } = useApp();
  const [view, setView] = useState<AppView>("chat");
  const [chatKey, setChatKey] = useState(0);
  const [recent, setRecent] = useState<string[]>([]);
  const [seed, setSeed] = useState<{ question: string; nonce: number } | null>(null);
  const [collapsed, setCollapsed] = useState(false);

  const onUserMessage = useCallback((q: string) => {
    setRecent((prev) => [q, ...prev.filter((x) => x !== q)].slice(0, 6));
  }, []);

  const onNewChat = useCallback(() => {
    setSeed(null);
    setChatKey((k) => k + 1);
    setView("chat");
  }, []);

  const onSelectRecent = useCallback((q: string) => {
    setView("chat");
    setChatKey((k) => k + 1);
    setSeed({ question: q, nonce: Date.now() });
  }, []);

  if (!ready) {
    return <div className="boot-screen">Loading…</div>;
  }

  if (!user) {
    return <LoginForm />;
  }

  return (
    <div className={`app ${user.settings.compact_density ? "density-compact" : ""}`}>
      <Sidebar
        view={view}
        onNavigate={setView}
        onNewChat={onNewChat}
        recent={recent}
        onSelectRecent={onSelectRecent}
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((c) => !c)}
      />
      <main className="app-main">
        {view === "chat" && (
          <ChatApp
            key={chatKey}
            seed={seed}
            onUserMessage={onUserMessage}
            prefs={{
              showCitations: user.settings.show_citations,
              showTrace: user.settings.show_trace,
              stream: user.settings.stream_responses,
            }}
          />
        )}
        {view === "analytics" && <AnalyticsPage />}
        {view === "sources" && <SourcesPage productName={config.productName} />}
      </main>
      <SettingsModal />
    </div>
  );
}

export default function App() {
  return (
    <AppProvider>
      <Shell />
    </AppProvider>
  );
}
