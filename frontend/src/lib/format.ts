// Indian numbering (lakh/crore) — the target market is Indian MSMEs.
const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

export function money(n: number, opts: { sign?: boolean } = {}): string {
  const s = opts.sign && n > 0 ? "+" : "";
  const neg = n < 0 ? "-" : "";
  return `${neg}${s}₹${inr.format(Math.abs(Math.round(n)))}`;
}

/** Compact: ₹1.2Cr, ₹3.4L, ₹5.6K */
export function moneyCompact(n: number, opts: { sign?: boolean } = {}): string {
  const neg = n < 0 ? "-" : "";
  const s = opts.sign && n > 0 ? "+" : "";
  const a = Math.abs(n);
  const body =
    a >= 1e7 ? `${(a / 1e7).toFixed(a >= 1e8 ? 0 : 1)}Cr`
    : a >= 1e5 ? `${(a / 1e5).toFixed(a >= 1e6 ? 0 : 1)}L`
    : a >= 1e3 ? `${(a / 1e3).toFixed(0)}K`
    : `${Math.round(a)}`;
  return `${neg}${s}₹${body}`;
}

export function pct(n: number, opts: { sign?: boolean } = {}): string {
  const s = opts.sign && n > 0 ? "+" : "";
  return `${s}${n.toFixed(1)}%`;
}

export type Dir = "up" | "down" | "flat";
export function dirOf(n: number): Dir {
  return n > 0 ? "up" : n < 0 ? "down" : "flat";
}
export const arrow: Record<Dir, string> = { up: "▲", down: "▼", flat: "■" };
