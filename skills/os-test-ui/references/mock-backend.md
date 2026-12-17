# Mock backend (debugging aid only)

**A mock-backed claim is never accepted.** `verify_run.py freeze` rejects `"backend": "mock"`, and the report never counts one. Use the mock to look at a page in a state while you work out what real data to seed (SKILL.md step 4), then seed it and replace the claim. Everything below describes the tool, not a way to pass a claim.

The local engine gives real data, but only the states its projects happen to be in, and a check may not write to it. The mock answers a few routes from memory and forwards everything else, so the rest of the page stays live. From the os-react-rollover Locations run (2026-10-14) and brainstorm PV3's "a recording with one response changed".

## When

- The state needs a write to reach (a populated list, a refused save or delete).
- The state is transient or rare (pipeline running or queued, a load error, an empty response).
- The data the claim needs is not on any local project (several projects each with several forecast versions).
- A coverage-matrix case ([coverage-matrix.md](coverage-matrix.md)) needs a cardinality the engine lacks: more versions, more working challengers, rows past a layout threshold. **Mock it; do not list it as not covered.**

Prefer live whenever a live project is in the state: a mock only proves the UI given those responses, not that the backend sends them. Claims against the mock are labeled `mock` in the report.

## Fabricating data

Derive each fabricated response from a real response of the same route, so its shape and row conventions are the engine's. PR #107's follow-up gave project 7 versions #2 to #6 as the real Forecast #1 rows scaled (0.92 to 1.12), and gave projects 2 and 8 (a hierarchy but no versions) project 1's real rows scaled. Two lessons from that run:

- **Keep the engine's row conventions.** Its timeseries tags actuals-only rows `prediction_call_id: -1`. The first mock copied every row per fabricated version, which duplicated the actuals. Read one real response row by row before writing the copy.
- **Use readable names.** Never a generated or random string (`[Qhv%XqlvS`): a hierarchy node is `North Region`, a store `Store 0042`. Keep them the same on every build and list them in `states.md`.
- **Name fabricated things `(mock)`** (`Forecast #2 (mock)`), so every screenshot labels itself and a reviewer cannot mistake it for engine data.

- **Fetch engine data once per process, not on every mode switch.** `reset` runs on every `/__mock/set`. A fetch there makes each switch as slow as the engine and loads its DB pool; with the PR and base mocks switching at the same time, PR #119's 15 s client timeout fired. The template's `engine_once(path)` caches at module level; fabricate from it, and keep `reset` cheap.

Use two modes: `live` answers nothing (every request is forwarded untouched) and `mocked` changes only what the cases need. Then live and mocked cases can share one server, and each spec picks its mode.

## How

1. Copy [`scripts/routes_template.py`](../scripts/routes_template.py) to `<run>\routes.py` and edit `MODES`, `reset`, and `handle`. Take response shapes from one real response of the same route (scout it in step 4) or from `src/lib/xperiflow/generated/types.gen.ts`; take error `detail` texts from the xperiflow route handler.
2. Start it in a background shell:

   ```powershell
   python $skill\scripts\mock_xperiflow.py --routes "$run\routes.py" --port 3299 --upstream http://127.0.0.1:11177 [--forward-writes "/analytics/timeseries$"]
   ```

   Every GET it does not answer goes to the engine. A non-GET goes upstream only if it matches `--forward-writes`; anything else is refused with 405, so a spec cannot write to the engine through the mock.
3. Start the stack with `-Backend http://127.0.0.1:3299`. Running the PR and base builds in parallel? Give each **its own mock** (PR on 3299, base on 3298, same routes file): the mode is global to a mock, so two runs sharing one flip each other's state mid-test.
4. Switch modes with `GET http://127.0.0.1:3299/__mock/set?mode=<mode>` (it resets the state), then reload the page in full; client-side navigation reuses the query cache. A spec that switches modes does it with `request.get(...)` before `openAuthed`, never with `page.route`. Pass the mock's URL as `$env:MOCK_URL` for each run, and set the mode at the top of **every** spec, live ones included, so test order does not matter:

   ```ts
   const response = await request.get(`${process.env.MOCK_URL}/__mock/set?mode=mocked`);
   expect(response.ok()).toBe(true); // pragma: allowlist secret
   ```
5. Record in `states.md` which claims ran against the mock and what the mock changed. Stop it in teardown.
