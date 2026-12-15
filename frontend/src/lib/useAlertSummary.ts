import { useCallback, useEffect, useState } from "react";
import { getAlertSummary, type AlertSummary } from "./api";

const EMPTY: AlertSummary = { open: 0, high: 0, analysing: 0 };

// Open-alert count for the sidebar and the bell. Records can change from several pages and the
// LLM finishes analyses later, so poll gently rather than wire events through every page.
export function useAlertSummary(everyMs = 10_000) {
  const [summary, setSummary] = useState<AlertSummary>(EMPTY);
  const refresh = useCallback(() => { getAlertSummary().then(setSummary).catch(() => {}); }, []);
  useEffect(() => {
    refresh();
    const t = setInterval(refresh, everyMs);
    return () => clearInterval(t);
  }, [refresh, everyMs]);
  return { summary, refresh };
}
