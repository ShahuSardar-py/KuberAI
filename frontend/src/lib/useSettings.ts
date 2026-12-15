import { createContext, useContext, useEffect, useState, type ReactNode, createElement } from "react";
import { getSettings, type Settings } from "./api";

const DEFAULTS: Settings = {
  business_name: "My Business", base_currency: "INR", gstin: null, fy_start_month: 4,
  financial_year: "", financial_year_start: "", financial_year_end: "",
};

interface Ctx { settings: Settings; refresh: () => void; }
const SettingsContext = createContext<Ctx>({ settings: DEFAULTS, refresh: () => {} });

// Business settings (currency, name, GSTIN) are app-wide and change rarely. One fetch at mount,
// and a refresh() callback the Settings page calls after it saves.
export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<Settings>(DEFAULTS);
  const refresh = () => { getSettings().then(setSettings).catch(() => {}); };
  useEffect(refresh, []);
  return createElement(SettingsContext.Provider, { value: { settings, refresh } }, children);
}

export const useSettings = () => useContext(SettingsContext);
