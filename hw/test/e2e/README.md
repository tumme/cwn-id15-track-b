# Playwright E2E runs

Run from the homework root (`app/` in this workspace) against the standard Compose stack — no override file is needed now that `app/web/Dockerfile` exists. NGINX publishes `${WEB_PORT:-3430}` and routes `/` + `/api/` to `web` and `/v1/` to the mock AI replicas.

```sh
(cd app && docker compose up -d --build)          # http://127.0.0.1:3430
npm --prefix test run e2e                          # defaults to http://127.0.0.1:${WEB_PORT:-3430}
```

The harness reads `BASE_URL` (falls back to `http://127.0.0.1:$WEB_PORT`, default port 3430 = compose default) and `STANDARD_URL` (falls back to `BASE_URL`). If you set `WEB_PORT=3432` in `app/.env`, export the same `WEB_PORT=3432` for the test run.

`e2e/run.mjs` runs the 49 IDs in `test/TEST-PLAN.md`, writes one 960 px GIF per ID to `evidence/gif/`, and writes browser evidence pages to `test/evidence/`. `validate-gifs.mjs` checks 10 fps, width, duration, and size and records its results in `test/evidence/gif-validation.json`. `ONLY_TC=TC-PARSER-01` can rerun a single case without replacing the full report.

Run D5 with `test/e2e/run-bughunt.sh`. The wrapper restarts the same Compose stack with `BUG_MODE=1`, runs the boundary probes, restores `BUG_MODE=0`, and resets the test database on exit. It uses only the local mock credentials from `.env.example`.

`test/docker-compose.override.yml` + `test/Dockerfile.web` are the historical B11 harness (UI on 3433) kept only for reference; they are not used by the scripts.
