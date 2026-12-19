import { BUG_MODE as bugModeEnabled } from "./config";

export type Label = "pos" | "neu" | "neg" | "q" | string;
export type FinalStatus = "OK" | "WARN" | "ALERT" | "INVALID";
export type RuleInput = { label: string; conf_pct: number; L: number };

const VALID_LABELS = new Set(["pos", "neu", "neg", "q"]);
const PRIORITY: Record<FinalStatus, number> = { OK: 0, WARN: 1, ALERT: 2, INVALID: 3 };

export function computeStatus(input: RuleInput, bugMode = bugModeEnabled): FinalStatus {
  const { label, conf_pct, L } = input;
  const hits: FinalStatus[] = [];

  if (L < 3 || !VALID_LABELS.has(label)) hits.push("INVALID");
  if (label === "neg") {
    const alert = bugMode ? conf_pct > 80 : conf_pct >= 80;
    hits.push(alert ? "ALERT" : "WARN");
  }
  if (label === "q") hits.push("WARN");
  if (label === "pos" || label === "neu") {
    const unsure = bugMode ? conf_pct <= 50 : conf_pct < 50;
    hits.push(unsure ? "WARN" : "OK");
  }

  return hits.reduce<FinalStatus>((best, current) => PRIORITY[current] > PRIORITY[best] ? current : best, "OK");
}

export function countCodePoints(value: string): number {
  return [...value].length;
}

export function measureText(text: string): { normalized: string; charLen: number } {
  let normalized = text.trim();
  normalized = normalized.replace(/^\[\[([^:\]]*):(\d{1,3})\]\] ?/, "").trim();
  return { normalized, charLen: countCodePoints(normalized) };
}

export function computeItemStatus(label: string, conf_pct: number, charLen: number, bugMode = bugModeEnabled): FinalStatus {
  return computeStatus({ label, conf_pct, L: charLen }, bugMode);
}
