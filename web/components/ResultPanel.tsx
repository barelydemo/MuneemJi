"use client";

import { useState } from "react";
import type { ApprovalOutcome, CaseResult } from "../lib/api";
import styles from "../app/page.module.css";

const NO_APPROVAL = ["hold", "ask", "out_of_stock"];

interface Props {
  result: CaseResult;
  raw: unknown;
  busy: boolean;
  outcome: ApprovalOutcome | null;
  onApprove: () => void;
  onReject: (note: string) => void;
}

export default function ResultPanel({ result, raw, busy, outcome, onApprove, onReject }: Props) {
  const [note, setNote] = useState("");
  const items = result.items ?? [];
  const status = outcome?.status ?? result.approvalStatus ?? null;

  return (
    <section className={styles.panel} aria-label="Result">
      <div className={styles.resultHeader}>
        <h2>Case {result.caseId}</h2>
        <span className={`${styles.badge} ${styles[`badge_${result.decision}`] ?? ""}`}>{result.decision}</span>
      </div>

      <p className={styles.reason}>{result.reason}</p>

      <dl className={styles.facts}>
        <dt>Customer</dt><dd>{result.customerId ?? "unknown"}</dd>
        <dt>Input</dt><dd>{result.inputFormat ?? "-"} / {result.inputLanguage ?? "-"}</dd>
        <dt>Reply language</dt><dd>{result.replyLanguage}</dd>
        <dt>needs_approval</dt><dd>{String(result.needsApproval)}</dd>
        <dt>guard_passed</dt><dd>{String(result.guardPassed ?? false)}</dd>
        <dt>Order value</dt><dd>{result.orderValue ?? "-"}</dd>
      </dl>

      <table className={styles.table}>
        <thead>
          <tr><th>Buyer wrote</th><th>item_code</th><th>Name</th><th>qty</th><th>match_status</th><th>confidence</th></tr>
        </thead>
        <tbody>
          {items.length === 0 && (
            <tr><td colSpan={6}>No items</td></tr>
          )}
          {items.map((item, i) => (
            <tr key={i}>
              <td>{item.rawText ?? "-"}</td>
              <td>{item.itemCode ?? "—"}</td>
              <td>{item.name ?? "—"}</td>
              <td>{item.qty}</td>
              <td>{item.matchStatus ?? "-"}</td>
              <td>{(item.matchConfidence ?? 0).toFixed(2)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h3>Message to the buyer</h3>
      {result.replyMessage ? (
        <div className={styles.bubble}>{result.replyMessage}</div>
      ) : (
        <div className={styles.withheld}>
          No message sent (withheld by the guard or business checks, or a step failed).
          {(result.replyViolations ?? []).length > 0 && <ul>{result.replyViolations?.map((v) => <li key={v}>{v}</li>)}</ul>}
        </div>
      )}

      <h3>Approval</h3>
      {NO_APPROVAL.includes(result.decision) ? (
        <p className={styles.muted}>Needs a human to follow up, nothing to approve.</p>
      ) : status === "pending" ? (
        <div className={styles.approval}>
          <button type="button" disabled={busy} onClick={onApprove}>Approve</button>
          <input aria-label="Reject note" placeholder="Reject note (optional)" value={note}
                 onChange={(e) => setNote(e.target.value)} />
          <button type="button" disabled={busy} className={styles.secondary} onClick={() => onReject(note)}>
            Reject
          </button>
        </div>
      ) : (
        <p>Status: <strong>{status ?? "not registered"}</strong></p>
      )}
      {outcome?.committedOrder && (
        <pre className={styles.committed}>{JSON.stringify(outcome.committedOrder, null, 2)}</pre>
      )}

      <details className={styles.raw}>
        <summary>Raw JSON</summary>
        <pre>{JSON.stringify(raw, null, 2)}</pre>
      </details>
    </section>
  );
}
