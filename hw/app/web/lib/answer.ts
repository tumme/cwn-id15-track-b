export type ParsedAnswer = { label: string; conf_pct: number; raw: { text: string; logprobs: Array<{ token: string; logprob: number }>; completion_tokens: number | null } };
type Completion = {
  choices?: Array<{
    message?: { content?: unknown };
    logprobs?: { content?: Array<{ token?: unknown; logprob?: unknown }> | null } | null;
  }>;
  usage?: { completion_tokens?: unknown };
};

function firstJsonObject(text: string): string | null {
  const start = text.indexOf("{");
  if (start < 0) return null;
  let depth = 0;
  let quoted = false;
  let escaped = false;
  for (let i = start; i < text.length; i += 1) {
    const char = text[i];
    if (quoted) {
      if (escaped) escaped = false;
      else if (char === "\\") escaped = true;
      else if (char === '"') quoted = false;
      continue;
    }
    if (char === '"') quoted = true;
    else if (char === "{") depth += 1;
    else if (char === "}" && --depth === 0) return text.slice(start, i + 1);
  }
  return null;
}

export function parseAnswer(completion: Completion): ParsedAnswer | null {
  const choice = completion.choices?.[0];
  if (typeof choice?.message?.content !== "string") return null;
  const text = choice.message.content.trim();
  const json = firstJsonObject(text);
  if (!json) return null;

  let parsed: unknown;
  try { parsed = JSON.parse(json); } catch { return null; }
  if (!parsed || typeof parsed !== "object" || typeof (parsed as { label?: unknown }).label !== "string") return null;
  const label = (parsed as { label: string }).label.trim().toLowerCase();
  const logTokens = choice.logprobs?.content;
  if (!Array.isArray(logTokens) || logTokens.length === 0) return null;

  const joined = logTokens.map((part) => typeof part.token === "string" ? part.token : "").join("");
  const match = /"label"\s*:\s*"([^"]*)"/.exec(joined);
  if (!match || match[1].length === 0) return null;
  const valueStart = match.index + match[0].lastIndexOf(match[1]);
  const valueEnd = valueStart + match[1].length;
  let cursor = 0;
  const selected: Array<{ token: string; logprob: number }> = [];
  for (const part of logTokens) {
    const token = typeof part.token === "string" ? part.token : "";
    const end = cursor + token.length;
    if (end > valueStart && cursor < valueEnd && typeof part.logprob === "number" && Number.isFinite(part.logprob)) {
      selected.push({ token, logprob: part.logprob });
    }
    cursor = end;
  }
  if (selected.length === 0) return null;
  const probability = Math.exp(selected.reduce((sum, part) => sum + part.logprob, 0));
  const conf_pct = Math.max(0, Math.min(100, Math.floor(probability * 100 + 1e-9)));
  return {
    label,
    conf_pct,
    raw: {
      text,
      logprobs: selected,
      completion_tokens: typeof completion.usage?.completion_tokens === "number" ? completion.usage.completion_tokens : null,
    },
  };
}
