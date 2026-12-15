import type { CSSProperties } from "react";

export const input: CSSProperties = {
  height: 32, padding: "0 10px", background: "var(--surface-2)", color: "var(--text)",
  border: "1px solid var(--border-strong)", borderRadius: "var(--radius-sm)", fontSize: "var(--fs-sm)",
  minWidth: 0,
};
export const primary: CSSProperties = {
  height: 32, padding: "0 16px", background: "var(--accent)", color: "var(--on-accent)", border: "none",
  borderRadius: "var(--radius-sm)", fontWeight: 600, fontSize: "var(--fs-sm)", cursor: "pointer",
};
export const outline: CSSProperties = {
  ...primary, background: "transparent", color: "var(--text-2)", fontWeight: 500,
  border: "1px solid var(--border-strong)",
};
export const cell: CSSProperties = { padding: "8px 12px 8px 0", textAlign: "left", verticalAlign: "top" };
