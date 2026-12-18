# Running Synapse for a verification run

What `stack.ps1` does, why, and what to do when it fails. Facts from Synapse `dev` (`d72da09`, 2026-10-14) and brainstorm PV2.

## What `stack.ps1 up` sets up

| Piece | Value | Why |
| --- | --- | --- |
| `.env` | Copied from the main checkout if the worktree has none | A fresh worktree has none; it is gitignored (`.env*`) |
| `.env.local` | `USE_DEV_AUTH=true`, `NEXTAUTH_URL=http://localhost:<port>/api/auth`, `BACKEND_URL`, `DASH_BASE_URL`, empty `NEXT_PUBLIC_ASSET_PREFIX` | Overrides `.env` without editing it. Dev auth skips OIS and the platform token step | <!-- pragma: allowlist secret -->
| Mapping | `dev-fixtures/application-backend-mapping.json`: the application's `backendUrl` set to `-Backend` | Forecast pages route by application through this file, not `BACKEND_URL`. The committed entry points at `127.0.0.1:8000`; Docker FastAPI is on `11177`. There is no env override, so the tracked file is edited locally and restored by `down`; the fingerprint ignores that one path |
| Server | `npx next dev -p <port>` (plain HTTP) | `npm run dev` adds `--experimental-https`, which does not match an `http://` `NEXTAUTH_URL` |

**Why not a production build:** `src/lib/storage/application-backend-mapping-validation.ts` throws "HTTPS required in production" for an `http` backend, and local engines are HTTP (brainstorm PV-OQ-13, open). Functional claims are fine on `next dev`; timings are not, so the report shows only the request diff.

**The application segment:** use `OneStream_AISDevelopment_v930` (the mapping's dev application) in routes: `/OneStream_AISDevelopment_v930/forecast/...`. Another application has to be added to the mapping first; `stack.ps1 -Application <name>` does that. <!-- pragma: allowlist secret -->

## Installs

`npm ci --userconfig <main>\.npmrc` reads the main checkout's feed credential in place, so nothing is copied. The main `.npmrc` scopes only `@onestack` to the Azure Artifacts feed. `postinstall` runs `patch-package` and `prepare` runs husky; both are harmless in a detached worktree. Measured 2026-10-14: about 4.5 minutes per worktree.

## Which engine

Port `11177` is served by Docker Xperiflow (`docker ps`: `xperiflow-fastapi`, `xperiflow-dash`, `xperiflow-proxy`, `sql-server`) or by IIS. Each has its own Framework database and its own projects. With onestream_db: Docker SQL is `local/localhost,14330`; IIS uses the Windows instance. Never read one setup's database as a stand-in for the other's. A 400 "ProjectID N is not found in Framework Database" means the request reached the other engine.

Local engines accept requests without a bearer token, so scouting GETs can go straight to `http://localhost:11177/tsf/v1/...`. Every list response wraps rows as `data.datatable.data` (or `data.filterable_data.datatable` as a JSON string). <!-- pragma: allowlist secret -->

## Linux cloud VM (`scripts/stack.sh`)

`scripts/stack.sh up <name> <worktree> <port> <run-dir> [backend]` and `down` are the Linux counterpart of `stack.ps1`: plain-HTTP `next dev` in a tmux session `os-<name>`. What the Linux VM needs that the Windows machine does not:

- **Node 24 first on `PATH`** (`~/.nvm/versions/node/v24.*/bin`); the VM default is older and Synapse's tests and `next dev` need 24.
- **Unset `AZURE_STORAGE_CONNECTION_STRING`, `AZURE_STORAGE_ACCOUNT_NAME` and `AZURE_STORAGE_CONTAINER`, and set `BACKEND_URL`, `NEXTAUTH_URL`, `USE_DEV_AUTH` and `DASH_BASE_URL` explicitly.** The VM injects those variables and they beat `.env.local`; a Synapse started with them set talks to the wrong backend or storage.
- **A local `AUTH_SECRET`.** With no `.env` copied in, nothing else sets it, and every page 500s with `Missing required environment variable: AUTH_SECRET`. `stack.sh up` writes a 64-hex value to `.env.local` (kept across ups of the same worktree, never printed) and exports it to `next dev`, so a VM-injected value can't win either.
- **The first `next dev` start can exit on an upgrade nudge.** The script wraps it in an `until npx next dev ...; do sleep 2; done` loop so the server comes up on the retry.
- **`next dev` regenerates `AGENTS.md` in the worktree**, which would make the PR worktree look dirty at the end fingerprint. `stack.sh up` runs `git update-index --skip-worktree AGENTS.md`; `down` leaves that flag set so the worktree reports clean.
- **Clear `.next` on every `up`** (the script does). A `.next` left by an earlier run made `/login` reload forever on the next run: blank page, "Fast Refresh rebuilding" repeating in the console, `openAuthed` timing out, with `AUTH_SECRET` and the rest of the environment correct.
- **A claim's error state must come from the real engine, never a mock.** The guard fails any `/api/xperiflow` 5xx, so pick a real error that is not a 5xx (Synapse PR 261: a project row without an IAM scope makes the real engine answer its builds request with HTTP 400 and a message) and allowlist only that request in `guard-allowlist.json` (the console text `[xperiflow-sdk] GET <path> -> <status>`, or `<status> <METHOD> <path>` for a 5xx). If the engine cannot produce the state, mark the claim `impossible` with the reason.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `stack.ps1`: port in use | Another server (maybe the user's) | Pick another port. Never stop it |
| Every `[application]` page 500s with "Unexpected token ... is not valid JSON" in `local-mapping-store.ts` | The mapping file was written with a UTF-8 BOM (Windows PowerShell 5.1 `Set-Content -Encoding utf8` does that) | `stack.ps1` now writes it without a BOM and checks it with Node; if you edit the file by hand, do the same. `/api/health` does not read the mapping, so a healthy server can still 500 here |
| First page 500s: `Missing required environment variable: AUTH_SECRET` | Synapse started without `stack.sh` (or an older one), so no `AUTH_SECRET` | `stack.sh down`, then `up`: it writes one to `.env.local` and exports it. Starting by hand: put a 32+ character value in `.env.local` and the shell, unset `AZURE_STORAGE_CONNECTION_STRING`, `AZURE_STORAGE_ACCOUNT_NAME` and `AZURE_STORAGE_CONTAINER`, and put Node 24 first on `PATH` |
| `next dev exited` | Missing `node_modules`, a syntax error on that commit, or a lock in `.next` | Read `<run>\stack\<name>.log` |
| Model Build or analytics routes 404 right after start (the first request) | Next 16 dev cache or watcher glitch | `down`, delete `<worktree>\.next\dev`, `up`. If it still 404s, delete the **whole** `<worktree>\.next` (PR #119: `.next\dev` alone was not enough on one worktree), then `up` again. Cost: a cold compile |
| Requests time out; `docker logs --since 10m xperiflow-fastapi` shows "QueuePool limit of size 5 overflow 10 reached" | Engine database pool exhausted | Ask the user before `docker restart xperiflow-fastapi` (about 50 s). Never restart SQL or other containers. Move the spoiled results to `superseded/` (SKILL step 8) |
| Every test fails the guard with the same console error (a Dash iframe's `Framing '...' violates the following Content Security Policy directive`) | The allowlist froze without it | New run folder with the entry in `guard-allowlist.json` before freeze (SKILL step 5) |
| `/login` reloads forever: blank page, `openAuthed` times out, console shows `[Fast Refresh] rebuilding` repeatedly | A stale `.next` from an earlier run | `down`, delete `<worktree>/.next`, `up` (the script now does this on `up`) |
| Every test "blocked" at `openAuthed` | `NEXTAUTH_URL` port does not match, or `USE_DEV_AUTH` not true | Check `.env.local`; restart the server | <!-- pragma: allowlist secret -->
| First test times out on navigation | Route compile on first visit | The harness allows 90 s; if still short, open the route once before the run |
| Hydration warning in the console | Browser-tool attributes (Cursor's browser adds `data-cursor-ref`) | Not a page defect when it only appears under the Cursor browser; Playwright runs do not add them |

## When the engine or Docker is unhealthy

Seen in PR #119: the local engine's SQLAlchemy pool (size 5, overflow 10) ran out at about 56 of 159 replays, then `docker restart xperiflow-fastapi` blocked for 8+ minutes (`docker ps` still healthy, the proxy answering 502, `xpd up` logging "timed out dialing Hyper-V socket": Docker or Rancher itself was wedged).

1. **Prevent it.** Run the PR and base labels sequentially with one worker, and between labels run `docker logs xperiflow-fastapi --tail 20` and look for `QueuePool`. Stop before the pool is exhausted, not after (SKILL step 8).
2. **A pool error:** ask the user before `docker restart xperiflow-fastapi` (table above). Record the question in `questions.md`.
3. **Docker itself is wedged** (the restart hangs, `docker ps` stalls, Hyper-V socket timeouts): do not retry the restart or escalate to `xpd down`. Write a question to `questions.md` with what you saw and three options: (a) the user restarts Rancher Desktop, (b) the user approves `xpd down` then `xpd up -NoCaller` (restarts every Xperiflow container; the SQL data volume stays), (c) stop here. Then stop. The chat links the file (SKILL guardrails). Do not stop the hung client PIDs by name; stop only a PID you started and recorded.
4. Move spoiled results to `results\superseded\` with a `note` and rerun that label after the engine is back (SKILL step 8).
