import { config } from "./config";
import { parseAnswer } from "./answer";
import { SYSTEM_PROMPT } from "./prompt";
import { measureText } from "./rules";

/** G5: a reply that arrives within 60 s is accepted; at 61 s the call is aborted as a timeout. */
export const AI_TIMEOUT_MS = 60_500;
/** G5: an item gets at most 3 attempts; the 3rd failure is final (ERROR). */
export const MAX_ATTEMPTS = 3;

export type AiCallItem = { id: string; text: string; attempts: number };
export type FetchLike = (input: string, init: RequestInit) => Promise<Response>;
export type AiCallResult = {
  status: number; requestId: string | null; xUpstream: string | null; answer: ReturnType<typeof parseAnswer>;
  rawBody: unknown; error: string | null; sentAt: Date; receivedAt: Date;
};

/** What happens to an item whose attempt `attempts` (1-based) failed. */
export function failureOutcome(attempts: number): "QUEUED" | "ERROR" {
  return attempts >= MAX_ATTEMPTS ? "ERROR" : "QUEUED";
}

export async function callAi(item: AiCallItem, fetchImpl: FetchLike = fetch, timeoutMs = AI_TIMEOUT_MS): Promise<AiCallResult> {
  const sentAt = new Date();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let response: Response | null = null;
  let rawBody: unknown = null;
  let error: string | null = null;
  let status = 0;
  let requestId: string | null = null;
  let xUpstream: string | null = null;
  let answer: ReturnType<typeof parseAnswer> = null;
  try {
    const modelText = config.aiMode === "gpu"
      ? [...measureText(item.text).normalized].slice(0, 500).join("")
      : item.text.trim();
    response = await fetchImpl(`${config.aiBaseUrl.replace(/\/$/, "")}/v1/chat/completions`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${config.aiApiKey}`,
        "Content-Type": "application/json",
        "X-Item-Id": item.id,
        "X-Item-Attempt": String(item.attempts),
      },
      body: JSON.stringify({
        model: config.aiModel,
        messages: [{ role: "system", content: SYSTEM_PROMPT }, { role: "user", content: modelText }],
        temperature: 0,
        max_tokens: 16,
        logprobs: true,
        top_logprobs: 1,
        stream: false,
      }),
      signal: controller.signal,
    });
    status = response.status;
    requestId = response.headers.get("x-request-id");
    xUpstream = response.headers.get("x-upstream");
    if (status === 200) {
      try {
        rawBody = await response.json();
        answer = parseAnswer(rawBody as Parameters<typeof parseAnswer>[0]);
        if (!answer) error = "invalid_model_answer";
      } catch { error = "invalid_model_json"; }
    } else {
      await response.arrayBuffer().catch(() => undefined);
      error = `http_${status}`;
    }
  } catch (cause) {
    error = cause instanceof Error && cause.name === "AbortError" ? "timeout" : "connection_error";
  } finally {
    clearTimeout(timer);
  }
  return { status, requestId, xUpstream, answer, rawBody, error, sentAt, receivedAt: new Date() };
}
