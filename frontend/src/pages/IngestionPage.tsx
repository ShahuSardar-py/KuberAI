import { useEffect, useMemo, useState } from "react";
import {
  commitRows, downloadReformatted, downloadTemplate, getIngestionSchema,
  transformRows, uploadFile, type FieldSpec, type Overrides, type RowMapping,
  type CommitResult, type TransformResponse, type UploadResponse,
} from "../lib/api";
import Panel from "../components/Panel";

type Step = "upload" | "map" | "preview" | "done";

const PREVIEW_FIELDS = ["date", "direction", "party", "category", "amount", "account"] as const;

export default function IngestionPage() {
  const [step, setStep] = useState<Step>("upload");
  const [schema, setSchema] = useState<FieldSpec[]>([]);
  const [upload, setUpload] = useState<UploadResponse | null>(null);
  const [mapping, setMapping] = useState<RowMapping>({});
  const [result, setResult] = useState<TransformResponse | null>(null);
  const [overrides, setOverrides] = useState<Overrides>({});
  const [busy, setBusy] = useState(false);
  const [revalidating, setRevalidating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [outcome, setOutcome] = useState<CommitResult | null>(null);
  const [defaultAccount, setDefaultAccount] = useState("");
  const [filename, setFilename] = useState<string | null>(null);
  const [dragOver, setDragOver] = useState(false);

  useEffect(() => { getIngestionSchema().then(setSchema).catch(() => {}); }, []);

  async function handleFile(file: File) {
    setError(null);
    setBusy(true);
    try {
      const res = await uploadFile(file);
      setFilename(file.name);
      setUpload(res);
      setMapping(res.suggested_mapping);
      setStep("map");
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  async function runTransform() {
    if (!upload) return;
    setBusy(true);
    setError(null);
    try {
      const res = await transformRows(upload.rows, mapping, overrides);
      setResult(res);
      setStep("preview");
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  /** A user typed into a bad cell — store it and re-validate just that batch
   * (not the whole upload again) so the row can pass without being skipped. */
  async function setOverrideAndRevalidate(rowIndex: number, field: string, value: string) {
    const next: Overrides = { ...overrides, [rowIndex]: { ...overrides[rowIndex], [field]: value } };
    setOverrides(next);
    if (!upload) return;
    setRevalidating(true);
    try {
      const res = await transformRows(upload.rows, mapping, next);
      setResult(res);
    } catch (e) {
      setError(String(e));
    } finally {
      setRevalidating(false);
    }
  }

  async function ingest() {
    if (!result) return;
    const validRows = result.rows.filter((r) => r.ok).map((r) => ({ data: r.data!, raw: r.raw }));
    setBusy(true);
    setError(null);
    try {
      const res = await commitRows(validRows, defaultAccount.trim(), filename);
      setOutcome(res);
      setStep("done");
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setStep("upload"); setUpload(null); setMapping({}); setResult(null); setOverrides({});
    setError(null); setOutcome(null);
  }

  const requiredUnmapped = useMemo(() => {
    const missing = schema.filter((f) => f.required && !mapping[f.name]).map((f) => f.label);
    // The amount can come from one column, or from separate debit and credit columns.
    if (!mapping.amount && !mapping.debit && !mapping.credit) missing.push("Amount (or Debit / Credit)");
    return missing;
  }, [schema, mapping]);

  return (
    <div style={{ maxWidth: 1100, margin: "0 auto", display: "flex", flexDirection: "column", gap: 20 }}>
      <StepIndicator step={step} />

      {error && (
        <div className="mono" style={{ padding: "10px 14px", background: "var(--neg-weak)",
          color: "var(--neg)", borderRadius: "var(--radius-sm)", fontSize: "var(--fs-sm)" }}>
          ⚠ {error}
        </div>
      )}

      {step === "upload" && (
        <Panel title="1 · Upload a file">
          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            <div style={{ display: "flex", gap: 10 }}>
              <button onClick={() => downloadTemplate("csv")} className="mono" style={btnOutline}>
                ↓ Download CSV template
              </button>
              <button onClick={() => downloadTemplate("xlsx")} className="mono" style={btnOutline}>
                ↓ Download XLSX template
              </button>
            </div>
            <label
              onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
              onDragLeave={() => setDragOver(false)}
              onDrop={(e) => {
                e.preventDefault(); setDragOver(false);
                const f = e.dataTransfer.files?.[0];
                if (f) handleFile(f);
              }}
              style={{
                display: "flex", flexDirection: "column", alignItems: "center", gap: 8,
                padding: "48px 20px", border: `1.5px dashed ${dragOver ? "var(--accent)" : "var(--border-strong)"}`,
                borderRadius: "var(--radius)", background: dragOver ? "var(--accent-weak)" : "var(--surface-2)",
                cursor: "pointer", textAlign: "center",
              }}>
              <span style={{ fontSize: 28 }}>⇪</span>
              <span style={{ color: "var(--text)", fontWeight: 600 }}>
                {busy ? "Reading file…" : "Drop a CSV or XLSX here, or click to choose"}
              </span>
              <span style={{ fontSize: "var(--fs-sm)", color: "var(--text-3)" }}>
                Your KuberAI-format records, or any bank export or spreadsheet. We'll map the columns next.
              </span>
              <input type="file" accept=".csv,.xlsx" style={{ display: "none" }}
                onChange={(e) => e.target.files?.[0] && handleFile(e.target.files[0])} />
            </label>
          </div>
        </Panel>
      )}

      {step === "map" && upload && (
        <Panel title="2 · Map your columns">
          <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
            <p style={{ color: "var(--text-2)", fontSize: "var(--fs-sm)", marginBottom: 8 }}>
              {upload.row_count} row{upload.row_count === 1 ? "" : "s"} found.
              We matched what we could automatically — check and fix the rest.
            </p>
            <p style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)", marginBottom: 8 }}>
              Every row is money in (credit) or out (debit). Give us a credit/debit column with the amount,
              or separate debit and credit columns, or one signed amount (negative = debit).
            </p>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--fs-sm)" }}>
              <thead>
                <tr style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
                  <th style={{ textAlign: "left", padding: "0 10px 8px 0" }}>KuberAI field</th>
                  <th style={{ textAlign: "left", padding: "0 10px 8px 0" }}>Your column</th>
                  <th style={{ textAlign: "left", padding: "0 0 8px" }}>Sample value</th>
                </tr>
              </thead>
              <tbody>
                {schema.map((f) => {
                  const chosen = mapping[f.name] ?? "";
                  const sample = chosen ? upload.rows[0]?.[chosen] : "";
                  return (
                    <tr key={f.name} style={{ borderTop: "1px solid var(--border)" }}>
                      <td style={{ padding: "9px 10px 9px 0", color: "var(--text)" }}>
                        {f.label}{f.required && <span style={{ color: "var(--neg)" }}> *</span>}
                      </td>
                      <td style={{ padding: "9px 10px 9px 0" }}>
                        <select value={chosen}
                          onChange={(e) => setMapping((m) => ({ ...m, [f.name]: e.target.value }))}
                          style={{
                            height: 30, minWidth: 180, padding: "0 8px", borderRadius: "var(--radius-sm)",
                            border: `1px solid ${f.required && !chosen ? "var(--neg)" : "var(--border-strong)"}`,
                            background: "var(--surface)", color: "var(--text)", fontSize: "var(--fs-sm)",
                          }}>
                          <option value="">— not mapped —</option>
                          {upload.headers.map((h) => <option key={h} value={h}>{h}</option>)}
                        </select>
                      </td>
                      <td className="num" style={{ padding: "9px 0", color: "var(--text-3)" }}>{sample || "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <label style={{ display: "flex", flexDirection: "column", gap: 4, marginTop: 14, maxWidth: 320,
            fontSize: "var(--fs-xs)", color: "var(--text-3)" }}>
            Account for rows that don't have one
            <input value={defaultAccount} onChange={(e) => setDefaultAccount(e.target.value)}
              placeholder="e.g. HDFC Current (blank = Unassigned)"
              style={{ height: 32, padding: "0 8px", borderRadius: "var(--radius-sm)",
                border: "1px solid var(--border-strong)", background: "var(--surface)", color: "var(--text)" }} />
          </label>
          <div style={{ display: "flex", gap: 10, marginTop: 18 }}>
            <button onClick={runTransform} disabled={requiredUnmapped.length > 0 || busy} style={btnPrimary}>
              {busy ? "Validating…" : "Continue to preview"}
            </button>
            <button onClick={() => downloadReformatted(upload.rows, mapping)} className="mono" style={btnOutline}>
              ↓ Download reformatted CSV
            </button>
            <button onClick={reset} style={btnGhost}>Start over</button>
          </div>
          {requiredUnmapped.length > 0 && (
            <p style={{ fontSize: "var(--fs-xs)", color: "var(--neg)", marginTop: 8 }}>
              Map these first: {requiredUnmapped.join(", ")}
            </p>
          )}
        </Panel>
      )}

      {step === "preview" && result && (
        <Panel title="3 · Preview & ingest" badge={`${result.valid_count} valid · ${result.error_count} errors`}>
          <p style={{ fontSize: "var(--fs-sm)", color: "var(--text-2)", marginBottom: 10 }}>
            Cells outlined in red failed validation — click one and type a value to fix it.
            A row with no remaining errors is picked up for ingestion automatically.
          </p>
          <div style={{ maxHeight: 420, overflow: "auto", border: "1px solid var(--border)", borderRadius: "var(--radius-sm)" }}>
            <table className="num" style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--fs-xs)" }}>
              <thead style={{ position: "sticky", top: 0, background: "var(--surface-2)" }}>
                <tr>
                  <th style={th}>#</th>
                  {PREVIEW_FIELDS.map((c) => <th key={c} style={th}>{c}</th>)}
                  <th style={th}>issues</th>
                </tr>
              </thead>
              <tbody>
                {result.rows.map((r) => (
                  <tr key={r.index} style={{
                    borderTop: "1px solid var(--border)",
                    background: r.ok ? "transparent" : "var(--neg-weak)",
                  }}>
                    <td style={td}>{r.index + 1}</td>
                    {PREVIEW_FIELDS.map((c) => (
                      <td key={c} style={{ ...td, padding: 2 }}>
                        <EditableCell
                          value={overrides[r.index]?.[c] ?? r.data?.[c] ?? ""}
                          hasError={!!r.errors[c]}
                          errorMessage={r.errors[c]}
                          onCommit={(v) => setOverrideAndRevalidate(r.index, c, v)}
                        />
                      </td>
                    ))}
                    <td style={{ ...td, color: "var(--neg)", fontFamily: "var(--font-sans)" }}>
                      {Object.entries(r.errors).map(([k, v]) => `${k}: ${v}`).join("; ")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginTop: 16 }}>
            <button onClick={ingest} disabled={result.valid_count === 0 || busy} style={btnPrimary}>
              {busy ? "Importing…" : `Import ${result.valid_count} valid row${result.valid_count === 1 ? "" : "s"}`}
            </button>
            <button onClick={() => setStep("map")} style={btnGhost}>← Back to mapping</button>
            <button onClick={reset} style={btnGhost}>Start over</button>
            {revalidating && <span className="mono" style={{ fontSize: "var(--fs-xs)", color: "var(--accent)" }}>revalidating…</span>}
            {result.error_count > 0 && !revalidating && (
              <span style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)" }}>
                Rows still showing errors are skipped on ingest — nothing is dropped silently.
              </span>
            )}
          </div>
        </Panel>
      )}

      {step === "done" && (
        <Panel title="Done">
          <div style={{ display: "flex", flexDirection: "column", gap: 10, alignItems: "flex-start" }}>
            <div style={{ fontSize: "var(--fs-xl)", fontWeight: 600, color: "var(--accent)" }}>
              ✓ {outcome?.added ?? 0} record{outcome?.added === 1 ? "" : "s"} added
            </div>
            <p style={{ color: "var(--text-2)", fontSize: "var(--fs-sm)" }}>
              {outcome && outcome.merged > 0 && `${outcome.merged} matched a record you'd typed by hand and confirmed it. `}
              {outcome && outcome.duplicates > 0 && `${outcome.duplicates} were already imported and skipped. `}
              Balances and the dashboard are updated. Check the Records tab to see them.
            </p>
            <button onClick={reset} style={btnPrimary}>Ingest another file</button>
          </div>
        </Panel>
      )}
    </div>
  );
}

function StepIndicator({ step }: { step: Step }) {
  const steps: { key: Step; label: string }[] = [
    { key: "upload", label: "Upload" }, { key: "map", label: "Map columns" },
    { key: "preview", label: "Preview" }, { key: "done", label: "Ingested" },
  ];
  const idx = steps.findIndex((s) => s.key === step);
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
      {steps.map((s, i) => (
        <div key={s.key} style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <div className="mono" style={{
            display: "flex", alignItems: "center", gap: 7, fontSize: "var(--fs-sm)",
            color: i <= idx ? "var(--accent)" : "var(--text-3)", fontWeight: i === idx ? 700 : 500,
          }}>
            <span style={{ width: 20, height: 20, borderRadius: "50%", display: "grid", placeItems: "center",
              fontSize: "var(--fs-xs)", background: i <= idx ? "var(--accent)" : "var(--surface-sunken)",
              color: i <= idx ? "var(--on-accent)" : "var(--text-3)" }}>{i + 1}</span>
            {s.label}
          </div>
          {i < steps.length - 1 && <div style={{ width: 28, height: 1, background: "var(--border-strong)" }} />}
        </div>
      ))}
    </div>
  );
}

const btnPrimary: React.CSSProperties = {
  height: 36, padding: "0 18px", background: "var(--accent)", color: "var(--on-accent)",
  border: "none", borderRadius: "var(--radius-sm)", fontWeight: 600, fontSize: "var(--fs-md)",
};
const btnOutline: React.CSSProperties = {
  height: 36, padding: "0 14px", background: "transparent", color: "var(--text)",
  border: "1px solid var(--border-strong)", borderRadius: "var(--radius-sm)", fontSize: "var(--fs-sm)",
};
const btnGhost: React.CSSProperties = {
  height: 36, padding: "0 10px", background: "transparent", color: "var(--text-2)",
  border: "none", fontSize: "var(--fs-sm)",
};
const th: React.CSSProperties = { textAlign: "left", padding: "7px 10px", fontWeight: 500, color: "var(--text-3)" };
const td: React.CSSProperties = { padding: "6px 10px", whiteSpace: "nowrap" };

/** A single preview-table cell. Typing is local only (no network per keystroke);
 * the edit commits — and triggers revalidation — on blur or Enter. */
function EditableCell({
  value, hasError, errorMessage, onCommit,
}: { value: string; hasError: boolean; errorMessage?: string; onCommit: (v: string) => void }) {
  const [draft, setDraft] = useState(value);
  useEffect(() => setDraft(value), [value]);

  return (
    <input
      value={draft}
      title={errorMessage ?? ""}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={() => { if (draft !== value) onCommit(draft); }}
      onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }}
      className="num"
      style={{
        width: "100%", minWidth: 80, height: 26, padding: "0 6px", fontSize: "var(--fs-xs)",
        background: hasError ? "var(--surface)" : "transparent",
        border: hasError ? "1px solid var(--neg)" : "1px solid transparent",
        borderRadius: 4, color: hasError ? "var(--neg)" : "var(--text)",
      }}
      onFocus={(e) => (e.currentTarget.style.borderColor = "var(--accent)")}
    />
  );
}
