# Test Plan · P02 VoiceOfCustomer (Track B)

- **Examinee:** 15 (เกียรติบรรจง ชาวน่าน · 33562)
- **Scope:** 30 test cases covering R1–R4 (3-point boundary values), G1–G12, RBAC, Outbox concurrency, NGINX failover, and `BUG_MODE=1` (V17).

| ID | Rule | Test Case | Expected |
|---|---|---|---|
| TC-01 | V1 | Login & submit 1 normal OK Thai review ([[pos:92]] ส่งไวมาก) | `OK` |
| TC-02 | R1 | neg conf_pct=79 (boundary) → WARN | `WARN` |
| TC-03 | R1 | neg conf_pct=80 (boundary) → ALERT | `ALERT` |
| TC-04 | R1 | neg conf_pct=81 → ALERT | `ALERT` |
| TC-05 | R2 | q conf_pct=79 → WARN | `WARN` |
| TC-06 | R2 | q conf_pct=80 → WARN | `WARN` |
| TC-07 | R3 | pos conf_pct=49 (boundary) → WARN | `WARN` |
| TC-08 | R3 | pos conf_pct=50 (boundary) → OK | `OK` |
| TC-09 | R3 | neu conf_pct=49 (boundary) → WARN | `WARN` |
| TC-10 | R3 | neu conf_pct=50 (boundary) → OK | `OK` |
| TC-11 | R4 | L=2 ('ดี') → INVALID | `INVALID` |
| TC-12 | R4 | L=3 ('ดีๆ', boundary) → OK | `OK` |
| TC-13 | R4 | L=4 ('ดีนะ') → OK | `OK` |
| TC-14 | R4 | L=500 (boundary) → OK | `OK` |
| TC-15 | R4 | L=501 (boundary) → INVALID | `INVALID` |
| TC-16 | R4 | Unknown label ('other') → INVALID | `INVALID` |
| TC-17 | G7 | R4 + R1 conflict (L=2) → INVALID wins | `INVALID` |
| TC-18 | G7 | R1 ALERT + R2 WARN → ALERT wins | `ALERT` |
| TC-19 | G1 | Batch size 0 → 400 | `400` |
| TC-20 | G1 | Batch size 30 (boundary) → 201 | `201` |
| TC-21 | G1 | Batch size 31 (boundary) → 400 | `400` |
| TC-22 | G2 | Upload .txt file multi-line split into items | `201` |
| TC-23 | G3 | Urgent batch 5 texts (boundary) → 201 | `201` |
| TC-24 | G3 | Urgent batch 6 texts (boundary) → 400 | `400` |
| TC-25 | G3 | Urgent 4:1 scheduling fairness over normal queue | `4:1` |
| TC-26 | G8 | Staff2 cannot view Staff1 items; Reviewer sees all | `Isolated` |
| TC-27 | G9 | Reviewer override with reason >= 5 chars updates status + audit | `200` |
| TC-28 | G9 | Reviewer override with reason < 5 chars rejected | `400` |
| TC-29 | G10 | Daily report OK rate < 60.0% highlighted red + CSV export | `Red + CSV` |
| TC-30 | G12 | Admin /telemetry visible only to admin1; NGINX upstream round-robin | `200/403` |
