# Bug Hunt Report (`BUG_MODE=1`) · P02 VoiceOfCustomer

| Bug ID | Rule | Boundary Input | Expected (`BUG_MODE=0`) | Observed (`BUG_MODE=1`) | Detection |
|---|---|---|---|---|---|
| BUG-01 | R1 (neg conf_pct = 80 boundary) | `[[neg:80]] ส่งช้ามากครับ` | `ALERT` | `WARN` | Caught by Playwright V17 |
| BUG-02 | R4 (text length L = 3 boundary) | `ดีๆ (3 Unicode chars)` | `OK` | `INVALID` | Caught by Playwright V17 |
| BUG-03 | G3 (urgent batch = 5 boundary) | `5 urgent texts submitted` | `201 Accepted` | `400/422 Reject` | Caught by Playwright V17 |
