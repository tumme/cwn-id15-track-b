export const MAX_FILE_BYTES = 5 * 1024 * 1024;
export const MAX_BATCH_SIZE = 30;
export const MAX_NORMAL_PENDING = 200;
export const OK_RATE_RED_THRESHOLD = 60.0; // G10 for RoadCount (< 70.0 -> red)

export function isBugMode() {
  return process.env.BUG_MODE === "1";
}

export function imageInfo(buf) {
  if (!buf || buf.length < 24) return null;
  // PNG
  if (buf[0] === 0x89 && buf[1] === 0x50 && buf[2] === 0x4e && buf[3] === 0x47) {
    return { type: "png", width: buf.readUInt32BE(16), height: buf.readUInt32BE(20) };
  }
  // JPEG
  if (buf[0] === 0xff && buf[1] === 0xd8) {
    let i = 2;
    while (i + 9 < buf.length) {
      if (buf[i] !== 0xff) {
        i++;
        continue;
      }
      const marker = buf[i + 1];
      if (marker === 0xd8 || marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) {
        i += 2;
        continue;
      }
      const len = buf.readUInt16BE(i + 2);
      if (marker >= 0xc0 && marker <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(marker)) {
        return { type: "jpeg", height: buf.readUInt16BE(i + 5), width: buf.readUInt16BE(i + 7) };
      }
      i += 2 + len;
    }
    return { type: "jpeg", width: 0, height: 0 };
  }
  return null;
}

export function validateBatchMeta(count, urgent, bugMode = isBugMode()) {
  if (count < 1 || count > MAX_BATCH_SIZE) {
    return `ขนาดชุดต้องอยู่ระหว่าง 1–${MAX_BATCH_SIZE} รายการ (G1)`;
  }
  // G3: urgent max 5 (BUG-03 when BUG_MODE=1: allows 6)
  const urgentLimit = bugMode ? 6 : 5;
  if (urgent && count > urgentLimit) {
    return `ชุดด่วนส่งได้ไม่เกิน 5 รายการ (G3)`;
  }
  return null;
}

export function evaluateRoadCount(answer, _shortSide, bugMode = isBugMode()) {
  const label = String(answer?.label || "");
  const conf = Number(answer?.conf_pct ?? 0);
  const L = Number(answer?.text_len ?? 0);
  const validLabels = new Set(["pos", "neu", "neg", "q"]);
  // R4: L < 3 || invalid label -> INVALID (BUG-02: L <= 3)
  if ((bugMode ? L <= 3 : L < 3) || !validLabels.has(label)) return "INVALID";
  // R1: neg & conf >= 80 -> ALERT (BUG-01: > 80), else WARN
  if (label === "neg") return (bugMode ? conf > 80 : conf >= 80) ? "ALERT" : "WARN";
  // R2: q -> WARN
  if (label === "q") return "WARN";
  // R3: pos/neu & conf < 50 -> WARN, else OK
  return conf < 50 ? "WARN" : "OK";
}

export function unicodeLength(str) {
  return Array.from(String(str || "").trim()).length;
}

// G2 cap: the "[[label:conf]] " lead-in is not counted (problem 02 §4)
export function messageLength(str) {
  return unicodeLength(String(str || "").trim().replace(/^\[\[[^:\]]+:\d+\]\]\s?/, ""));
}

export function computeOkRate(ok, warn, alert) {
  const denom = ok + warn + alert;
  if (denom === 0) return "NA";
  // Half-up rounding to 1 decimal place
  const scaled = Math.floor((ok * 1000) / denom + 0.5);
  return (scaled / 10).toFixed(1);
}

export function isReportRed(okRateStr) {
  if (okRateStr === "NA") return false;
  // Compare as integer tenths to avoid float drift (70.0 -> 700)
  const tenths = Math.round(Number(okRateStr) * 10);
  return tenths < Math.round(OK_RATE_RED_THRESHOLD * 10);
}

export function bangkokToday() {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Bangkok",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

// Which R1–R4 rules this answer triggers, for the results page. Mirrors evaluateRoadCount (without BUG_MODE).
export function explainStatus(answer) {
  const label = String(answer?.label || "");
  const conf = Number(answer?.conf_pct ?? 0);
  const L = Number(answer?.text_len ?? 0);
  if (L < 3) return [{ rule: "R4", level: "INVALID", text: `ข้อความยาว ${L} < 3 ตัวอักษร` }];
  if (!["pos", "neu", "neg", "q"].includes(label)) return [{ rule: "R4", level: "INVALID", text: `label "${label}" ไม่อยู่ใน 4 ค่า` }];
  if (label === "neg") return [{ rule: "R1", level: conf >= 80 ? "ALERT" : "WARN", text: `เชิงลบ conf ${conf}% ${conf >= 80 ? "≥" : "<"} 80` }];
  if (label === "q") return [{ rule: "R2", level: "WARN", text: "เป็นคำถาม" }];
  return conf < 50 ? [{ rule: "R3", level: "WARN", text: `${label} conf ${conf}% < 50` }] : [];
}
