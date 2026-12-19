import { measureText } from "./rules";

export type ValidatedLine = { text: string; charLen: number; modelText: string };
export type BatchValidation =
  | { ok: true; lines: ValidatedLine[] }
  | { ok: false; code: "G1" | "G2"; message: string; line?: number };

export function splitBatchText(text: unknown): string[] {
  if (typeof text !== "string" || text.length === 0) return [];
  const normalized = text.replace(/\r\n?/g, "\n");
  const withoutOneTrailingNewline = normalized.endsWith("\n") ? normalized.slice(0, -1) : normalized;
  return withoutOneTrailingNewline.split("\n");
}

export function validateBatch(text: unknown): BatchValidation {
  const lines = splitBatchText(text);
  if (lines.length < 1 || lines.length > 30) {
    return { ok: false, code: "G1", message: "ส่งได้ครั้งละ 1–30 ข้อความ กรุณาแบ่งชุดแล้วส่งใหม่" };
  }

  const validated: ValidatedLine[] = [];
  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    const { normalized, charLen } = measureText(line);
    if (charLen < 1 || charLen > 500) {
      const message = charLen === 0
        ? `มีบรรทัดว่างที่บรรทัด ${index + 1} กรุณาลบบรรทัดว่างแล้วส่งใหม่`
        : `ข้อความบรรทัด ${index + 1} ยาวเกิน 500 ตัวอักษร กรุณาย่อข้อความแล้วส่งใหม่`;
      return { ok: false, code: "G2", message, line: index + 1 };
    }
    validated.push({ text: line, charLen, modelText: normalized });
  }

  return { ok: true, lines: validated };
}
