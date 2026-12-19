#!/usr/bin/env python3
"""Build and self-check the VoiceOfCustomer test data (docs/TEST-DATA.md).

Writes docs/test-data/cases.json and docs/test-data/batches.json, then checks
every expected value against a small reference implementation of the rules
(R1-R4, G1-G3, G6, G7, G8, G9, G10, conf_pct, label parsing). It also checks
that every case id and every R-rule input line appears in TEST-DATA.md.

Run:  python3 docs/test-data/make_test_data.py      (stdlib only, exit 1 on any mismatch)
"""
import json
import math
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
DOC = HERE.parent / "TEST-DATA.md"

LABELS = {"pos", "neu", "neg", "q"}
PREFIX = re.compile(r"^\[\[([^:\]]*):(\d{1,3})\]\] ?")
RANK = {"OK": 0, "WARN": 1, "ALERT": 2, "INVALID": 3}


# ---------------- reference implementation (mirrors REQUIREMENTS.md) ----------------
def split_lines(text):
    """ASM-01: normalise newlines, drop exactly one trailing newline."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if text == "":
        return []
    if text.endswith("\n"):
        text = text[:-1]
    return text.split("\n")


def body_and_mock(line):
    """ASM-03: returns (body, mock_label, mock_conf). No prefix -> neu 90."""
    s = line.strip()
    m = PREFIX.match(s)
    if m:
        return s[m.end():].strip(), m.group(1).strip().lower(), int(m.group(2))
    return s, "neu", 90


def L(line):
    return len(body_and_mock(line)[0])  # Python len() == Unicode code points


def status(line, label=None, conf=None):
    body, ml, mc = body_and_mock(line)
    label = ml if label is None else label.strip().lower()
    conf = mc if conf is None else conf
    hits = []
    if len(body) < 3 or label not in LABELS:
        hits.append("INVALID")
    if label == "neg":
        hits.append("ALERT" if conf >= 80 else "WARN")
    if label == "q":
        hits.append("WARN")
    if label in ("pos", "neu"):
        hits.append("WARN" if conf < 50 else "OK")
    return max(hits, key=RANK.get)  # G7


def check_batch(text, urgent, pending_normal=0):
    """G1 -> G2 -> G3 -> G6. Returns (accepted, reason, retry_after)."""
    lines = split_lines(text)
    n = len(lines)
    if n < 1 or n > 30:
        return False, "G1", None
    for ln in lines:
        if not 1 <= L(ln) <= 500:
            return False, "G2", None
    if urgent and n > 5:
        return False, "G3", None
    if not urgent and pending_normal + n > 200:
        over = pending_normal + n - 200
        return False, "G6", max(60, math.ceil(over / 8) * 60)
    return True, None, None


def conf_pct(logprobs):
    """ASM-05."""
    return max(0, min(100, math.floor(math.exp(sum(logprobs)) * 100 + 1e-9)))


def parse_answer(raw):
    """FR-07 / ASM-06: first '{' .. last '}' parsed as JSON."""
    i, j = raw.find("{"), raw.rfind("}")
    if i < 0 or j < i:
        return None
    try:
        obj = json.loads(raw[i:j + 1])
    except ValueError:
        return None
    if not isinstance(obj, dict) or not isinstance(obj.get("label"), str):
        return None
    return obj["label"].strip().lower()


def ok_rate(ok, warn, alert):
    d = ok + warn + alert
    if d == 0:
        return "NA"
    tenths = (2000 * ok + d) // (2 * d)  # round half up, integers only
    return f"{tenths // 10}.{tenths % 10}"


def red(rate):
    if rate == "NA":
        return "none"
    whole, frac = rate.split(".")
    return "red" if int(whole) * 10 + int(frac) < 600 else "none"


def bkk_date(utc_iso):
    t = datetime.fromisoformat(utc_iso.replace("Z", "+00:00"))
    return t.astimezone(timezone(timedelta(hours=7))).date().isoformat()


# ---------------- data ----------------
S500 = "น้ำ" * 166 + "ดี"      # 498 + 2 = 500 code points
S499 = "น้ำ" * 166 + "ด"
S501 = "น้ำ" * 166 + "ดีๆ"
E500 = "😡" * 500               # 500 code points, 1000 UTF-16 units
E501 = "😡" * 501

RULE_CASES = [
    # id, rule, line, expected
    ("TC-R1-1", "R1", "[[neg:79]] ส่งช้า", "WARN"),
    ("TC-R1-2", "R1", "[[neg:80]] ส่งช้า", "ALERT"),
    ("TC-R1-3", "R1", "[[neg:81]] ส่งช้า", "ALERT"),
    ("TC-R1-4", "R1", "[[neg:0]] ส่งช้า", "WARN"),
    ("TC-R1-5", "R1", "[[neg:100]] ส่งช้า", "ALERT"),
    ("TC-R2-1", "R2", "[[q:10]] มีสีดำไหม", "WARN"),
    ("TC-R2-2", "R2", "[[q:99]] มีสีดำไหม", "WARN"),
    ("TC-R2-3", "R2", "[[q:0]] ส่งต่างจังหวัดได้ไหม", "WARN"),
    ("TC-R2-4", "R2", "[[q:100]] ส่งต่างจังหวัดได้ไหม", "WARN"),
    ("TC-R3-1", "R3", "[[pos:49]] ใช้ได้", "WARN"),
    ("TC-R3-2", "R3", "[[pos:50]] ใช้ได้", "OK"),
    ("TC-R3-3", "R3", "[[pos:51]] ใช้ได้", "OK"),
    ("TC-R3-4", "R3", "[[neu:49]] ใช้ได้", "WARN"),
    ("TC-R3-5", "R3", "[[neu:50]] ใช้ได้", "OK"),
    ("TC-R3-6", "R3", "[[neu:51]] ใช้ได้", "OK"),
    ("TC-R3-7", "R3", "[[pos:0]] ใช้ได้", "WARN"),
    ("TC-R3-8", "R3", "[[neu:100]] ใช้ได้", "OK"),
    ("TC-R4-1", "R4", "ดี", "INVALID"),
    ("TC-R4-2", "R4", "ดีๆ", "OK"),
    ("TC-R4-3", "R4", "ดีนะ", "OK"),
    ("TC-R4-4", "R4", "[[xx:90]] ส่งช้า", "INVALID"),
    ("TC-R4-5", "R4", "55", "INVALID"),
    ("TC-R4-6", "R4", "[[pos:90]] ดี", "INVALID"),
    ("TC-R4-7", "R4", "[[pos:90]] ดีๆ", "OK"),
    ("TC-R4-8", "R4", "[[pos:90]] ดีนะ", "OK"),
    ("TC-R4-9", "R4", "   ดีๆ   ", "OK"),
    ("TC-R4-10", "R4", "[[neutral:90]] ส่งช้า", "INVALID"),
    ("TC-PRI-1", "G7", "[[neg:95]] แย", "INVALID"),
    ("TC-PRI-2", "G7", "[[q:99]] ดี", "INVALID"),
    ("TC-PRI-3", "G7", "[[xx:10]] ส่งช้ามาก", "INVALID"),
    ("TC-PRI-4", "G7", "[[neg:95]] ดีๆ", "ALERT"),
    ("TC-MOCK-1", "mock", "สินค้าถึงแล้ว", "OK"),
    ("TC-MOCK-2", "mock", "[[neg:85]] " + S500, "ALERT"),
]

G2_CASES = [  # id, lines (or raw text), urgent, expected accept
    ("TD-G2-1", [S499], True),
    ("TD-G2-2", [S500], True),
    ("TD-G2-3", ["ข้อความแรก", S501], False),
    ("TD-G2-4", ["ก"], True),
    ("TD-G2-5", ["กข"], True),
    ("TD-G2-6", "ข้อความแรก\n\nข้อความสาม", False),
    ("TD-G2-7", "ข้อความแรก\n   \nข้อความสาม", False),
    ("TD-G2-8", [E500], True),
    ("TD-G2-9", [E501], False),
    ("TD-G2-10", ["[[neg:85]] " + S500], True),
    ("TD-G2-11", ["   " + S500 + "   "], True),
    ("TD-G2-12", "ข้อความแรก\nข้อความสอง\n", True),
    ("TD-G2-13", "ข้อความแรก\nข้อความสอง\n\n", False),
    ("TD-G2-14", "ข้อความแรก\r\nข้อความสอง", True),
    ("TD-G2-15", ["[[neg:80]]"], False),
]


def lines_n(prefix, n, start=1):
    return [f"{prefix} {i:02d}" for i in range(start, start + n)]


BATCHES = {}
for k in (0, 1, 2, 29, 30, 31):
    BATCHES[f"g1_{k}"] = {"urgent": False, "lines": lines_n("ข้อความทดสอบชุด G1 ลำดับ", k)}
for k in (4, 5, 6):
    BATCHES[f"g3_urgent_{k}"] = {"urgent": True, "lines": lines_n("[[neg:90]] โพสต์กระแส ด่วน", k)}
BATCHES["g4_normal_10"] = {"urgent": False, "lines": [f"งานปกติ N{i:02d}" for i in range(1, 11)]}
BATCHES["g4_urgent_a"] = {"urgent": True, "lines": [f"งานด่วน U{i:02d}" for i in range(1, 6)]}
BATCHES["g4_urgent_b"] = {"urgent": True, "lines": [f"งานด่วน U{i:02d}" for i in range(6, 11)]}
BATCHES["g5_retry"] = {"urgent": False, "lines": ["[[pos:90]] ของดีมาก good", "[[neg:85]] ส่งช้ามาก fail2", "[[neg:85]] ส่งช้ามาก poison"]}
BATCHES["g6_fill_30"] = {"urgent": False, "lines": lines_n("งานค้าง G6", 30)}
BATCHES["g6_fill_18"] = {"urgent": False, "lines": lines_n("งานค้าง G6 เศษ", 18)}
BATCHES["g6_one"] = {"urgent": False, "lines": ["งานปกติเพิ่ม 1 ข้อความ"]}
BATCHES["g6_urgent_5"] = {"urgent": True, "lines": lines_n("[[neg:90]] ด่วนตอนคิวเต็ม", 5)}
BATCHES["v15_lb_30"] = {"urgent": False, "lines": lines_n("[[pos:90]] กระจายโหลด", 30)}
BATCHES["v16_failover_20"] = {"urgent": False, "lines": lines_n("[[neu:90]] หลังหยุด mock-ai-1", 20)}
for name, lines in {"g2_499": [S499], "g2_500": [S500], "g2_501": ["ข้อความแรก", S501],
                    "g2_emoji_500": [E500], "g2_emoji_501": [E501]}.items():
    BATCHES[name] = {"urgent": False, "lines": lines}
for name, raw in {"g2_blank_middle": "ข้อความแรก\n\nข้อความสาม",
                  "g2_space_line": "ข้อความแรก\n   \nข้อความสาม"}.items():
    BATCHES[name] = {"urgent": False, "text": raw}

G1_EXPECT = {0: False, 1: True, 2: True, 29: True, 30: True, 31: False}
G3_EXPECT = {4: True, 5: True, 6: False}
G6_CASES = [  # id, P (pending normal), n, urgent, expect accept, retry-after
    ("TD-G6-1", 198, 1, False, True, None),
    ("TD-G6-2", 199, 1, False, True, None),
    ("TD-G6-3", 200, 1, False, False, 60),
    ("TD-G6-4", 200, 5, True, True, None),
    ("TD-G6-5", 199, 8, False, False, 60),   # P+n = 207
    ("TD-G6-6", 200, 8, False, False, 60),   # 208
    ("TD-G6-7", 200, 9, False, False, 120),  # 209
    ("TD-G6-8", 200, 30, False, False, 240),  # 230
    ("TD-G6-9", 170, 30, False, True, None),  # 200
    ("TD-G6-10", 171, 30, False, False, 60),  # 201
]
G8_CASES = [("TD-G8-1", "ประชดค่ะ", 8, False), ("TD-G8-2", "ประชดนะคะ", 9, False),
            ("TD-G8-3", "แซวเล่นค่ะ", 10, True), ("TD-G8-4", "ชมแบบประชดๆ", 11, True),
            ("TD-G8-5", "   ประชดนะคะ   ", 9, False)]
G9_CASES = [  # id, ok, warn, alert, expected rate, expected alert colour
    ("TD-G9-1", 0, 0, 0, "NA", "none"),
    ("TD-G9-2", 1, 0, 0, "100.0", "none"),
    ("TD-G9-3", 0, 1, 0, "0.0", "red"),
    ("TD-G9-4", 1, 1, 0, "50.0", "red"),
    ("TD-G9-5", 3, 1, 1, "60.0", "none"),
    ("TD-G9-6", 5994, 4006, 0, "59.9", "red"),
    ("TD-G9-7", 5995, 4005, 0, "60.0", "none"),
    ("TD-G9-8", 5996, 4004, 0, "60.0", "none"),
    ("TD-G9-9", 1201, 799, 0, "60.1", "none"),
    ("TD-G9-10", 1193, 807, 0, "59.7", "red"),
    ("TD-G10-1", 82, 55, 0, "59.9", "red"),
    ("TD-G10-2", 3, 2, 0, "60.0", "none"),
    ("TD-G10-3", 83, 55, 0, "60.1", "none"),
    ("TD-G10-4", 2, 3, 0, "40.0", "red"),
]
DAY_CASES = [("TD-G9-11", "2026-12-19T16:59:59Z", "2026-12-19"),
             ("TD-G9-12", "2026-12-19T17:00:00Z", "2026-12-20"),
             ("TD-G9-13", "2026-12-19T17:00:01Z", "2026-12-20")]
CONF_CASES = [("TD-CONF-1", [math.log(0.79)], 79), ("TD-CONF-2", [math.log(0.80)], 80),
              ("TD-CONF-3", [math.log(0.81)], 81), ("TD-CONF-4", [math.log(0.9), math.log(0.8 / 0.9)], 80),
              ("TD-CONF-5", [math.log(0.57)], 57), ("TD-CONF-6", [math.log(0.7999)], 79),
              ("TD-CONF-7", [0.0], 100), ("TD-CONF-8", [-50.0], 0)]
PARSE_CASES = [("TD-PARSE-1", '{"label": "neg"}', "neg"), ("TD-PARSE-2", '{"label": " NEG "}', "neg"),
               ("TD-PARSE-3", '{"label": "other"}', "other"), ("TD-PARSE-4", "not json", None),
               ("TD-PARSE-5", '{"label": 2}', None), ("TD-PARSE-6", "{}", None),
               ("TD-PARSE-7", '```json\n{"label": "pos"}\n```', "pos"), ("TD-PARSE-8", '{"label": "q"', None)]


def main():
    errors = []

    def expect(cid, got, want):
        if got != want:
            errors.append(f"{cid}: got {got!r}, expected {want!r}")

    rule_out = []
    for cid, rule, line, want in RULE_CASES:
        expect(cid, status(line), want)
        rule_out.append({"id": cid, "rule": rule, "line": line, "L": L(line), "expected": want})
    for cid, data, want in G2_CASES:
        text = data if isinstance(data, str) else "\n".join(data)
        expect(cid, check_batch(text, False)[0], want)
    for k, want in G1_EXPECT.items():
        expect(f"G1 n={k}", check_batch("\n".join(BATCHES[f"g1_{k}"]["lines"]), False)[0], want)
    for k, want in G3_EXPECT.items():
        expect(f"G3 n={k}", check_batch("\n".join(BATCHES[f"g3_urgent_{k}"]["lines"]), True)[0], want)
    for cid, p, n, urg, want, ra in G6_CASES:
        acc, _, got_ra = check_batch("\n".join(["งาน"] * n), urg, p)
        expect(cid, (acc, got_ra), (want, ra))
    for cid, reason, length, want in G8_CASES:
        expect(cid, len(reason.strip()), length)
        expect(cid + " accept", len(reason.strip()) >= 10, want)
    for cid, ok, warn, alert, rate, colour in G9_CASES:
        expect(cid, (ok_rate(ok, warn, alert), red(ok_rate(ok, warn, alert))), (rate, colour))
    for cid, ts, day in DAY_CASES:
        expect(cid, bkk_date(ts), day)
    for cid, lps, want in CONF_CASES:
        expect(cid, conf_pct(lps), want)
    expect("TD-CONF-5 naive floor", math.floor(math.exp(math.log(0.57)) * 100), 56)  # the trap
    for cid, raw, want in PARSE_CASES:
        expect(cid, parse_answer(raw), want)
    # sanity on generated strings
    expect("S500", len(S500), 500); expect("S499", len(S499), 499); expect("S501", len(S501), 501)
    expect("E500 utf16", len(E500.encode("utf-16-le")) // 2, 1000)
    # G4 expected pick order (paused: 10 normal, 5+5 urgent, then resume)
    order, streak = [], 0
    normal = [f"N{i:02d}" for i in range(1, 11)]
    urgent = [f"U{i:02d}" for i in range(1, 11)]
    while normal or urgent:
        if urgent and (streak < 4 or not normal):
            order.append(urgent.pop(0)); streak += 1
        else:
            order.append(normal.pop(0)); streak = 0
    g4_expected = ["U01", "U02", "U03", "U04", "N01", "U05", "U06", "U07", "U08", "N02",
                   "U09", "U10", "N03", "N04", "N05", "N06", "N07", "N08", "N09", "N10"]
    expect("TD-G4-1 order", order, g4_expected)
    expect("TD-G4-1 all urgent before 3rd normal", max(order.index(u) for u in order if u[0] == "U") < order.index("N03"), True)

    # every case id and every R-rule line must appear in TEST-DATA.md
    doc = DOC.read_text(encoding="utf-8") if DOC.exists() else ""
    ids = [c[0] for c in RULE_CASES + G2_CASES + G6_CASES + G8_CASES + G9_CASES + DAY_CASES + CONF_CASES + PARSE_CASES]
    for cid in ids:
        if not re.search(re.escape(cid) + r"(?!\d)", doc):
            errors.append(f"{cid}: missing in TEST-DATA.md")
    for cid, _, line, _ in RULE_CASES:
        if len(line) <= 40 and f"`{line}`" not in doc:
            errors.append(f"{cid}: input `{line}` not written in TEST-DATA.md")

    (HERE / "cases.json").write_text(json.dumps({
        "rules": rule_out,
        "g2": [{"id": c, "text": d if isinstance(d, str) else "\n".join(d), "accept": w} for c, d, w in G2_CASES],
        "g6": [{"id": c, "pending_normal": p, "n": n, "urgent": u, "accept": a, "retry_after": r} for c, p, n, u, a, r in G6_CASES],
        "g8": [{"id": c, "reason": r, "length": n, "accept": a} for c, r, n, a in G8_CASES],
        "g9_g10": [{"id": c, "ok": o, "warn": w, "alert": a, "ok_rate": r, "alert_colour": col} for c, o, w, a, r, col in G9_CASES],
        "day": [{"id": c, "received_utc": t, "report_date": d} for c, t, d in DAY_CASES],
        "conf_pct": [{"id": c, "logprobs": l, "conf_pct": v} for c, l, v in CONF_CASES],
        "parse": [{"id": c, "raw_text": r, "label": v} for c, r, v in PARSE_CASES],
        "g4_expected_order": g4_expected,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (HERE / "batches.json").write_text(json.dumps(BATCHES, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    if errors:
        print("FAIL\n" + "\n".join(errors))
        return 1
    print(f"PASS: {len(ids)} cases + G1/G3/G4 batches checked; wrote cases.json and batches.json ({len(BATCHES)} batches)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
