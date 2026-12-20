# GPU end-to-end browser evidence

- Instance: `ta-01MA8GF53M328HHHVCX1R7CF0R`
- Tag: `hw-15b-msa8j5`
- Captured: `2026-12-20T01:33:02.075Z`
- NGINX source: `results/serving/nginx_access.log`

## ORDER items and displayed final status

| ORDER | ID | Item | Status shown | Status changes |
|---:|---|---:|---|---|
| 1 | `2eadddf6` | 1 | OK | QUEUED → OK |
| 2 | `2ea36627` | 2 | OK | QUEUED → OK |
| 3 | `cf96e41f` | 3 | OK | QUEUED → OK |
| 4 | `8ef797b1` | 4 | WARN | QUEUED → WARN |
| 5 | `0f197289` | 5 | OK | QUEUED → OK |
| 6 | `715f5124` | 6 | OK | QUEUED → OK |
| 7 | `d49c8300` | 7 | WARN | QUEUED → WARN |
| 8 | `8ffbb0f7` | 8 | WARN | QUEUED → WARN |
| 9 | `ada248c6` | 9 | OK | QUEUED → OK |
| 10 | `d4663b13` | 10 | WARN | QUEUED → WARN |

## Requests received by NGINX from the web

| request_id | x_upstream | HTTP | `$msec` (UTC) | request_time (s) |
|---|---|---:|---|---:|
| `82fc10bfd4889f266ae500c8c66db7b7` | `127.0.0.1:8001` | 200 | 2026-12-20T01:32:59.348Z | 0.220 |
| `3d3ae0a477d1cf0a264b950804f86656` | `127.0.0.1:8001` | 200 | 2026-12-20T01:32:59.302Z | 0.184 |
| `c6508c0f39895965f1621f493c58f0dc` | `127.0.0.1:8002` | 200 | 2026-12-20T01:32:59.377Z | 0.254 |
| `e8b5b6ec52572958cab42f7d7a47a844` | `127.0.0.1:8002` | 200 | 2026-12-20T01:32:59.352Z | 0.233 |
| `4c0813d9c269c1c2fe61234b35f0a002` | `127.0.0.1:8001` | 200 | 2026-12-20T01:33:00.306Z | 0.206 |
| `f0e3a51e9bd23c62176c9588b325da8c` | `127.0.0.1:8001` | 200 | 2026-12-20T01:33:00.376Z | 0.217 |
| `3ca47645fb48f3d9eeff414288208ad8` | `127.0.0.1:8001` | 200 | 2026-12-20T01:33:00.376Z | 0.204 |
| `84edc7ba624eddac559f9ea5725dd115` | `127.0.0.1:8002` | 200 | 2026-12-20T01:33:00.371Z | 0.181 |
| `46563a804befbfa11c8aa3fc4fdc1358` | `127.0.0.1:8002` | 200 | 2026-12-20T01:33:01.291Z | 0.177 |
| `9ad618a4f09ad777d3c8aedf7301ca87` | `127.0.0.1:8001` | 200 | 2026-12-20T01:33:01.370Z | 0.181 |
