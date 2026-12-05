// Client for the MuneemJi FastAPI backend. The base URL is public config, never a secret.
import { keysToCamel, keysToSnake } from "./caseConvert";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Decision = "accept" | "partial" | "hold" | "ask" | "out_of_stock";

export interface CaseItem {
  rawText?: string | null;
  itemCode: string | null;
  name?: string | null;
  qty: number;
  matchConfidence: number;
  matchStatus?: "matched" | "ambiguous" | "not_found" | null;
}

export interface CaseResult {
  caseId: string;
  customerId?: string | null;
  inputFormat?: string | null;
  inputLanguage?: string | null;
  items: CaseItem[];
  decision: Decision;
  reason: string;
  replyLanguage: string;
  needsApproval: boolean;
  replyMessage?: string | null;
  guardPassed?: boolean | null;
  orderValue?: number | null;
  timingsMs?: Record<string, number>;
  approvalStatus?: string | null;
  replyViolations?: string[];
}

export interface CaseSummary {
  caseId: string;
  decision?: Decision | null;
  customerId?: string | null;
  approvalStatus?: string | null;
}

export interface CustomerOption {
  customerId: string;
  name: string;
}

export interface CommittedOrder {
  caseId: string;
  customerId?: string | null;
  items: { itemCode: string | null; qty: number }[];
  orderValue?: number | null;
  approver: string;
  timestamp: string;
}

export interface ApprovalOutcome {
  caseId: string;
  status: string;
  committedOrder?: CommittedOrder | null;
  note?: string | null;
}

/** A case result together with the untouched API JSON (for the raw viewer). */
export interface Loaded<T> {
  data: T;
  raw: unknown;
}

export class ApiError extends Error {}

async function call<T>(path: string, init?: RequestInit): Promise<Loaded<T>> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new ApiError(`Cannot reach the API at ${API_URL}. Is uvicorn running?`);
  }
  const raw: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const message = (raw as { error?: string } | null)?.error ?? `HTTP ${response.status}`;
    throw new ApiError(message);
  }
  return { data: keysToCamel<T>(raw), raw };
}

function jsonPost(body: object): RequestInit {
  return { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(keysToSnake(body)) };
}

export const api = {
  customers: async () => (await call<CustomerOption[]>("/customers")).data ?? [],
  cases: async () => (await call<CaseSummary[]>("/cases")).data ?? [],
  getCase: (caseId: string) => call<CaseResult>(`/cases/${encodeURIComponent(caseId)}`),
  runDemo: (caseId: string) => call<CaseResult>(`/demo/${encodeURIComponent(caseId)}`, { method: "POST" }),
  process: (input: { file?: File | null; text?: string; customerId?: string }) => {
    const form = new FormData();
    if (input.file) form.append("file", input.file);
    else form.append("text", input.text ?? "");
    if (input.customerId) form.append("customer_id", input.customerId); // multipart field, not JSON
    return call<CaseResult>("/process", { method: "POST", body: form });
  },
  approve: async (caseId: string, approver: string) =>
    (await call<ApprovalOutcome>(`/approve/${encodeURIComponent(caseId)}`, jsonPost({ approver }))).data,
  reject: async (caseId: string, approver: string, note: string) =>
    (await call<ApprovalOutcome>(`/reject/${encodeURIComponent(caseId)}`, jsonPost({ approver, note }))).data,
};
