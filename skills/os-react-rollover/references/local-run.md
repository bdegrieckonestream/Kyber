# Run the page locally (Stages 6 and 7)

How to run the rollover branch against a local xperiflow engine with real data. From Locations run 01 (2026-10-14): `run/incidents.yaml` IN-4, decisions D-43, and the session that followed; Features > Library run 02 (IN-4 there: the shared stack); and AI Services Log run 03 (IN-1 and IN-2 there: a separate branch engine). Screenshots: [browser-capture.md](browser-capture.md).

## Synapse from the rollover worktree

0. **`.npmrc` and `node_modules`.** A new worktree has neither. Copy `.npmrc` (git-ignored; it carries the registry auth for `@onestack/*`) from the user's main Synapse checkout before `npm ci`, and never commit it. Until `npm ci` runs, the husky hooks do not run on commit (run 02's Stage 0 commit went in without them, D-5); say so in the log.
1. **`.env`.** The worktree has none. Copy it from the user's main Synapse checkout. Never commit it.
2. **`.env.local`** in the worktree, with `BACKEND_URL` (the engine, for example `http://localhost:11177`), `DASH_BASE_URL`, `NEXTAUTH_URL=http://localhost:<port>`, and `USE_DEV_AUTH=true`.
3. **Start with `npx next dev -p <port>`, not `npm run dev`.** The `dev` script adds `--experimental-https`, which does not match an `http://` `NEXTAUTH_URL`. Pick a port the user is not using (their own dev servers and other rollovers' may be on 3000, 3100, or 3200; run 02 used 3300; check first and leave them alone).
4. **Application mapping.** Point the page's application at the engine in `dev-fixtures/application-backend-mapping.json`. This edit is local only: stage files by path and never commit it. Docker serves the engine on `11177`, not the `8000` the fixture may name, and canonical `tsf` routes are not under `/ai/v1`. Synapse caches the mapping for 60 seconds (`MAPPING_CACHE_TTL_MS`): after switching engines, wait a minute before trusting which engine answered.
5. **Model Build routes 404 right after start?** Stop the server, delete `.next\dev`, and start again. It is a Next 16 dev-cache or watcher glitch, not a routing bug.

## Which engine is on 11177

Port `11177` is served by either Docker xperiflow (`docker ps` lists `xperiflow-fastapi`) or IIS. Each has its own Framework database and its own projects. Before verifying:

- Check which one is running.
- Check that the project in the route exists on that engine's Framework database (onestream_db: Docker SQL is `local/localhost,14330`; IIS uses the Windows instance). Do not read one setup's framework database as a stand-in for the other's.
- A 400 "ProjectID N is not found in Framework Database" means the request reached the other engine.

**The Docker stack is shared.** Other sessions run sims and recover the stack on the same machine. Read `xpd status` (the user's `ben-datasense-workflows` Docker CLI); start it with `xpd up -NoCaller` only when it is down and no `xpd` or compose process runs, and leave another session's jobs alone (Features > Library IN-4). Verification needs no caller; a write replay that queues a job does ([live-replay.md](live-replay.md#write-replay-stage-1)).

**DB pool exhaustion (Locations IN-4).** Requests time out and `docker logs --since 10m xperiflow-fastapi` shows "QueuePool limit of size 5 overflow 10 reached". Restart only that container, with the user's approval: `docker restart xperiflow-fastapi` (healthy after 47 s in run 01). Never restart the other containers or SQL. Pace requests afterwards.

**Docker API drops on Rancher (AI Services Log IN-1, IN-2).** Under load in the Rancher VM (a FastAPI container starting, a large copy into a volume), the Docker CLI fails with "timed out dialing Hyper-V socket", and new containers stick in `Created`. The shared stack usually keeps serving. Do not restart Rancher Desktop or any shared container. Stop the hung `docker` clients you started, record the affected checks as `not-run` with the incident id, and retry once the API answers; remove what you created (`docker rm -f`, the image, any volume) when it does. Time-box it: at most three attempts about five minutes apart, then record the checks as not verified live and go on (run 03 IN-2 spent 45 minutes on retries that never got past `Created`). List in the incident every container left in `Created` whose `rm` hangs, for clean-up later.

**Read-only fallback on the shared engine.** When the branch engine is down, read-only GETs against the shared engine on 11177 are acceptable for routes that already exist there, at a light pace (one request at a time, no polling). A route only on the unpushed xperiflow branch returns 400 or 404 there; record that state as not verified live on 11177. Before calling a 5xx from the branch engine a product defect, replay the same GET on 11177 when the route exists there (run 03: a tasks 500 was the failing branch engine, not the request).

## A separate engine for the branch

When the page needs an xperiflow route that exists only on the rollover's xperiflow branch, run a second FastAPI container beside the shared stack rather than touching it (AI Services Log IN-1, IN-2):

- **Same image and network as the shared engine**, on another host port (run 03: `xperiflow-fastapi-<key>` on `11178`, network `appnet`). Point the page's application at it in the local mapping.
- **Mount the shared engine cache.** Mount or copy the `docker_xperiflow-cache` volume at `/var/cache/xperiflow` (read-only is enough). `get_engine_config_context` reads the engine config from that disk cache; without it the branch engine runs on another config, and task capacity and Compute Usage differ from legacy (run 03: `max_task_workers` 10, orchestrators 2, callers 1, capacity 12, against legacy's 4). Before comparing any number derived from the engine config, read the config on both engines; if they differ or a read fails, those numbers are not verified live.
- **Getting branch code in.** Windows paths do not bind-mount into the Rancher WSL engine. Use a `/mnt/c/...` path with `--mount type=bind,...,readonly`, or bake the changed files into an image `FROM` the shared image (run 03 copied two files; copy only what the branch changes when the image predates the branch parent). Confirm the files with a `docker create` and `docker cp` read-back before starting it.
- **Rebuild after every xperiflow commit** the live checks cover, and record the xperiflow commit each live check ran on. In run 03 the 7-layer refactor (D-61) landed after the image was built, so the live check had to be redone, and the xperiflow PR was opened with it still pending.
- **Environment.** Copy the shared container's environment through a temporary env file passed with `--env-file` and deleted at once. Never print it, and compare values by hash only.
- **Clean up** the container, image, and any private volume after Stage 7, and record it in the packet.


## Real data only

Live verification and screenshots run against the real local engine with real data, never a fake xperiflow backend. Find a local dev project that already has the data a state needs (for example, Docker project 8, build 1, has Locations). A state that needs a write to set up, or that real data cannot reach, follows the [real-data rule in Stage 7](stages/stage-7-verify-and-qa.md#live-verification-uses-real-data): ask for each write, or record the state as not verified live.

## Tests: mock the generated SDK module

This is test isolation inside Vitest, not live verification, and not a fake backend. Network-level fakes do not work in Vitest today. The generated SDK builds `new Request('/api/xperiflow/...')`, and Node's `Request` in jsdom rejects a relative URL. Mock the SDK modules instead: `vi.mock('@/lib/xperiflow/generated/sdk.gen', ...)` for fetcher tests, and `vi.mock('@/lib/xperiflow/create-application-scoped-sdk', ...)` for component and acceptance tests (Locations `data/locations.test.ts`, `components/location-page.acceptance.test.tsx`). Do not mock the feature's own data modules in an acceptance test.

## Time

- `lint-staged` (husky) runs on every commit: about one minute each. Commit once per green phase, not per file.
- Local wiring took about 5 minutes in run 01, and the engine restart about 1 (`run-log.md`).
