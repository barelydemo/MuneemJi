"use client";

import { useCallback, useEffect, useState } from "react";
import ResultPanel from "../components/ResultPanel";
import {
  api,
  ApiError,
  type ApprovalOutcome,
  type CaseResult,
  type CaseSummary,
  type CustomerOption,
  type Loaded,
} from "../lib/api";
import styles from "./page.module.css";

const DEMO_CASES = ["c01", "c02", "c03", "c04", "c05"];
const APPROVER = "sagar";

function message(err: unknown): string {
  return err instanceof ApiError || err instanceof Error ? err.message : String(err);
}

export default function Home() {
  const [customers, setCustomers] = useState<CustomerOption[]>([]);
  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [current, setCurrent] = useState<Loaded<CaseResult> | null>(null);
  const [outcome, setOutcome] = useState<ApprovalOutcome | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [customerId, setCustomerId] = useState("");

  const refreshCases = useCallback(async () => {
    try {
      setCases(await api.cases());
    } catch (err) {
      setCases([]);
      setError(message(err));
    }
  }, []);

  useEffect(() => {
    api.customers().then(setCustomers).catch(() => setCustomers([]));
    api.cases().then(setCases).catch((err) => {
      setCases([]);
      setError(message(err));
    });
  }, []);

  async function run(label: string, work: () => Promise<Loaded<CaseResult>>) {
    setBusy(label);
    setError(null);
    setOutcome(null);
    try {
      setCurrent(await work());
      await refreshCases();
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(null);
    }
  }

  async function decideApproval(kind: "approve" | "reject", note = "") {
    if (!current) return;
    const caseId = current.data.caseId;
    setBusy(kind);
    setError(null);
    try {
      const result = kind === "approve" ? await api.approve(caseId, APPROVER) : await api.reject(caseId, APPROVER, note);
      setOutcome(result);
      setCurrent({ ...current, data: { ...current.data, approvalStatus: result?.status ?? null } });
      await refreshCases();
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(null);
    }
  }

  const canProcess = !busy && (file !== null || text.trim().length > 0);

  return (
    <main className={styles.main}>
      <header>
        <h1>Munim</h1>
        <p className={styles.muted}>
          AI order desk for Indian distributors: reads WhatsApp-style orders, matches the catalogue, checks stock
          and credit, replies in the buyer&apos;s language, and waits for your approval before committing money.
        </p>
      </header>

      <section className={styles.panel} aria-label="Demo cases">
        <h2>Demo cases</h2>
        <div className={styles.row}>
          {DEMO_CASES.map((id) => (
            <button key={id} type="button" disabled={busy !== null} onClick={() => run(id, () => api.runDemo(id))}>
              {id}
            </button>
          ))}
        </div>
        <p className={styles.muted}>Photo/voice cases can take up to 2 minutes the first time.</p>
      </section>

      <section className={styles.panel} aria-label="New order">
        <h2>New order</h2>
        <label className={styles.field}>
          Upload a file (txt, pdf, image, audio)
          <input type="file" accept=".txt,.pdf,.png,.jpg,.jpeg,.mp4,.ogg,.wav"
                 onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </label>
        <label className={styles.field}>
          …or paste the order text
          <textarea rows={4} value={text} disabled={file !== null} onChange={(e) => setText(e.target.value)}
                    placeholder="Bhaiya 2 box Maggi 12 wala bhej do - Sharma General Stores" />
        </label>
        <label className={styles.field}>
          Customer (optional; otherwise found from the message)
          <select value={customerId} onChange={(e) => setCustomerId(e.target.value)}>
            <option value="">Find from message</option>
            {customers.map((c) => (
              <option key={c.customerId} value={c.customerId}>{c.customerId} – {c.name}</option>
            ))}
          </select>
        </label>
        <button type="button" disabled={!canProcess}
                onClick={() => run("process", () => api.process({ file, text, customerId }))}>
          {busy === "process" ? "Processing…" : "Process"}
        </button>
      </section>

      {busy && (
        <p className={styles.loading} role="status">
          Working on {busy}… (photo/voice can take up to 2 minutes)
        </p>
      )}
      {error && <div className={styles.error} role="alert">{error}</div>}

      {current && (
        <ResultPanel result={current.data} raw={current.raw} busy={busy !== null} outcome={outcome}
                     onApprove={() => decideApproval("approve")} onReject={(note) => decideApproval("reject", note)} />
      )}

      <section className={styles.panel} aria-label="Cases">
        <h2>Cases</h2>
        {cases.length === 0 ? (
          <p className={styles.muted}>No cases yet.</p>
        ) : (
          <ul className={styles.cases}>
            {cases.map((c) => (
              <li key={c.caseId}>
                <button type="button" className={styles.link} disabled={busy !== null}
                        onClick={() => run(c.caseId, () => api.getCase(c.caseId))}>
                  {c.caseId}
                </button>{" "}
                {c.decision ?? "-"} · {c.customerId ?? "unknown"} · approval: {c.approvalStatus ?? "-"}
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
