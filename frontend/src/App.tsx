import { useEffect, useState } from "react";
import Sidebar from "./components/Sidebar";
import TopBar from "./components/TopBar";
import CommandBar from "./components/CommandBar";
import StatusBar from "./StatusBar";
import HomePage from "./pages/HomePage";
import IngestionPage from "./pages/IngestionPage";
import RecordsPage from "./pages/RecordsPage";
import ReceivablesPage from "./pages/ReceivablesPage";
import SettingsPage from "./pages/SettingsPage";
import AlertsPage from "./pages/AlertsPage";
import { useAlertSummary } from "./lib/useAlertSummary";

export type View = "home" | "ingestion" | "records" | "alerts" | "receivables" | "settings";

const CMD_VIEWS: View[] = ["home", "records"];

export default function App() {
  const [cmd, setCmd] = useState(false);
  const initialView = (new URLSearchParams(location.search).get("view") as View) || "home";
  const [view, setView] = useState<View>(initialView);
  const { summary, refresh } = useAlertSummary();

  const cmdAllowed = CMD_VIEWS.includes(view);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (cmdAllowed) setCmd((c) => !c);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [cmdAllowed]);

  return (
    <div style={{ height: "100%", display: "flex", background: "var(--bg)" }}>
      <Sidebar view={view} onNavigate={setView} alertCount={summary.open} />

      <div style={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0 }}>
        <TopBar onOpenCmd={cmdAllowed ? () => setCmd(true) : undefined}
          alertCount={summary.open} onOpenAlerts={() => setView("alerts")} />

        <main style={{ flex: 1, overflow: "auto", padding: "22px 24px" }}>
          {view === "home" && <HomePage />}
          {view === "ingestion" && <IngestionPage />}
          {view === "records" && <RecordsPage />}
          {view === "alerts" && <AlertsPage onChange={refresh} />}
          {view === "receivables" && <ReceivablesPage />}
          {view === "settings" && <SettingsPage />}
        </main>

        <StatusBar />
      </div>

      <CommandBar open={cmd} onClose={() => setCmd(false)} />
    </div>
  );
}
