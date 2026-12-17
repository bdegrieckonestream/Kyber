"""os-test-ui run folder, ledger, and Run Auditor.

  init         create the run folder and snapshot the PR (gh) into sources/
  freeze       record the plan's hash; after this, plan.json must not change
  fingerprint  record commits, dirty files, and backend identity (call with --label start, then --label end)
  note         record why a results file was moved to results/superseded/ (or any other event the report must show)
  audit        read plan.json, the Playwright JSON results, specs, request logs, and the ledger;
               write results.json and report.md. Only this command can mark a claim Pass.

The ledger (ledger.jsonl) is append-only: every command adds one line and never rewrites one.
Standard library only (Python 3.10+).
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# Tracked files the stack edits locally on purpose; the fingerprint ignores them (references/synapse-stack.md).
LOCAL_EDITS = {"dev-fixtures/application-backend-mapping.json"}
FORCED_STATE = re.compile(r"\b(page|context)\.route\(|addInitScript\(|\.evaluate\(|waitForTimeout\(")
MIN_CLIP_SECONDS = float(os.environ.get("OS_TEST_UI_MIN_CLIP_SECONDS", "8"))
RANK = ["pass", "needs-human", "unproven", "flaky", "fail", "blocked", "not-run", "unverified"]
CASE_ID = re.compile(r"\b([CF])(\d+)(?:-\1?(\d+))?\b")


def case_ids(text: str) -> list[str]:
    """Claim and finding ids in a coverage entry; a range such as `C21-C25` stands for every id in it."""
    ids = []
    for prefix, first, last in CASE_ID.findall(text):
        ids += [f"{prefix}{n}" for n in range(int(first), int(last or first) + 1)]
    return ids


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def append(run: Path, entry: dict) -> None:
    with (run / "ledger.jsonl").open("a", encoding="utf-8") as ledger:
        ledger.write(json.dumps({"at": now(), **entry}) + "\n")


def ledger(run: Path) -> list[dict]:
    path = run / "ledger.jsonl"
    # utf-8-sig: a line appended by Windows PowerShell 5.1 (`-Encoding utf8`) starts with a BOM.
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()] if path.exists() else []


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sh(args: list[str], cwd: Path | None = None) -> str:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", check=True).stdout # pragma: allowlist secret


# ---- init ----

def cmd_init(a: argparse.Namespace) -> None:
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M")
    run = Path(a.home) / "harness" / "runs" / f"{a.repo.split('/')[-1]}-pr{a.pr}-{stamp}"
    for sub in ("sources", "specs", "evidence", "results", "requests"):
        (run / sub).mkdir(parents=True, exist_ok=True) # pragma: allowlist secret
    view = sh(["gh", "pr", "view", str(a.pr), "--repo", a.repo, "--json",
               "number,title,body,url,headRefName,headRefOid,baseRefName,files"])
    (run / "sources" / "pr.json").write_text(view, encoding="utf-8")
    pr = json.loads(view)
    (run / "sources" / "pr-body.md").write_text(f"# {pr['title']}\n\n{pr['body']}\n", encoding="utf-8")
    try:
        diff = sh(["gh", "pr", "diff", str(a.pr), "--repo", a.repo])
    except subprocess.CalledProcessError:
        # GitHub refuses diffs over 300 files (HTTP 406). Build it from the main checkout after step 3's fetch:
        # git -C $main diff <merge-base> <head> -- src e2e > sources/pr.diff
        diff = ""
        print("gh pr diff failed (likely over 300 files); write sources/pr.diff from git after the fetch in step 3")
    (run / "sources" / "pr.diff").write_text(diff, encoding="utf-8")
    append(run, {"event": "init", "repo": a.repo, "pr": a.pr, "head": pr["headRefOid"], "url": pr["url"],
                 "diff": "gh" if diff else "pending-local"})
    print(run)


# ---- freeze ----

def cmd_freeze(a: argparse.Namespace) -> None:
    run = Path(a.run)
    plan = json.loads((run / "plan.json").read_text(encoding="utf-8"))
    problems = check_plan(run, plan)
    if problems:
        sys.exit("plan.json is not ready:\n- " + "\n- ".join(problems))
    allow = run / "guard-allowlist.json"
    append(run, {"event": "freeze", "plan_sha256": sha256(run / "plan.json"), "claims": [c["id"] for c in plan["claims"]],
                 "allowlist_sha256": sha256(allow) if allow.exists() else None})
    print(f"frozen {len(plan['claims'])} claims")


def check_plan(run: Path, plan: dict) -> list[str]:
    problems = []
    required = ("id", "kind", "statement", "source", "route", "state", "expected", "control")
    for claim in plan.get("claims", []):
        cid = claim.get("id", "?")
        problems += [f"{cid}: missing {key}" for key in required if key not in claim]
        if claim.get("kind") not in {"feature", "bug", "visual", "regression", "refactor"}:
            problems.append(f"{cid}: kind must be feature, bug, visual, regression, or refactor")
        control = claim.get("control", {})
        if control.get("type") not in {"base-build", "none"}:
            problems.append(f"{cid}: control.type must be base-build or none")
        if control.get("type") == "none" and not control.get("reason"):
            problems.append(f"{cid}: control none needs a reason")
        backend = claim.get("state", {}).get("backend")
        if backend not in {"live", "impossible"}:
            problems.append(f"{cid}: state.backend must be live or impossible; a mock-backed claim is never accepted "
                            "(build the state on the real engine, or mark it impossible with the reason)")
        if backend == "impossible" and not claim.get("state", {}).get("why"):
            problems.append(f"{cid}: backend impossible needs state.why (what the engine or data cannot do)")
        source = claim.get("source", {})
        if not source.get("inferred") and not (run / source.get("file", "missing")).exists():
            problems.append(f"{cid}: source file {source.get('file')} not in the run folder")
    coverage = plan.get("coverage")
    if not isinstance(coverage, dict) or not coverage:
        problems.append("coverage: map every feature and interaction the diff adds to its cases (references/coverage-matrix.md)")
    else:
        listed = {cid for cases in coverage.values() for case in cases for cid in case_ids(case)}
        problems += [f"{c.get('id')}: not listed under any coverage feature" for c in plan.get("claims", [])
                     if c.get("id") not in listed]
        problems += [f"coverage '{feature}': no cases; write 'gap: <why>' if it cannot be covered"
                     for feature, cases in coverage.items() if not cases]
    return problems


# ---- fingerprint ----

def cmd_fingerprint(a: argparse.Namespace) -> None:
    run = Path(a.run)
    entry: dict = {"event": "fingerprint", "label": a.label, "worktrees": {}, "backend": {}}
    for pair in a.worktree:
        name, path = pair.split("=", 1)
        dirty = [line[3:] for line in sh(["git", "status", "--porcelain"], Path(path)).splitlines()]
        entry["worktrees"][name] = {"head": sh(["git", "rev-parse", "HEAD"], Path(path)).strip(),
                                    "dirty": sorted(f for f in dirty if f not in LOCAL_EDITS)}
    for container in a.container:
        try:
            entry["backend"][container] = sh(["docker", "inspect", container, "--format", "{{.Image}} {{.State.StartedAt}}"]).strip()
        except (subprocess.CalledProcessError, FileNotFoundError):
            entry["backend"][container] = "not found"
    append(run, entry)
    print(json.dumps(entry, indent=2))


def cmd_note(a: argparse.Namespace) -> None:
    append(Path(a.run), {"event": "note", "text": a.text})


# ---- audit ----

def walk_tests(suite: dict, file: str = ""):
    file = suite.get("file", file)
    for spec in suite.get("specs", []):
        for test in spec.get("tests", []):
            yield spec["title"], file, test
    for child in suite.get("suites", []):
        yield from walk_tests(child, file)


def attempts(run: Path, label: str) -> dict[str, list[dict]]:
    """Every attempt per claim id, from results/<label>.json."""
    path = run / "results" / f"{label}.json"
    if not path.exists():
        return {}
    report = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, list[dict]] = {}
    for suite in report.get("suites", []):
        for title, file, test in walk_tests(suite):
            for result in test.get("results", []):
                out.setdefault(title.split(":")[0].strip(), []).append(
                    {"title": title, "file": file, "status": result["status"], "failed_at": failed_step(result),
                     "error": first_error(result), "started": result.get("startTime"),
                     "attachments": [x.get("path") for x in result.get("attachments", []) if x.get("path")]})
    return out


def failed_step(result: dict) -> str | None:
    def dig(steps: list[dict]) -> str | None:
        for step in steps:
            if step.get("error"):
                return dig(step.get("steps", [])) or step["title"]
        return None
    if result["status"] == "passed":
        return None
    found = dig(result.get("steps", []))
    if found:
        return found
    return "guards" if "guards:" in first_error(result) else "outside any step"


def first_error(result: dict) -> str:
    errors = result.get("errors") or ([result["error"]] if result.get("error") else [])
    if not errors:
        return ""
    message = re.sub(r"\x1b\[[0-9;]*m", "", errors[0].get("message", ""))
    return " ".join(message.split())[:400]  # one line, so it fits a markdown bullet


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def request_log(run: Path, cid: str, project: str) -> dict | None:
    path = run / "requests" / f"{cid}-{project}-r0.json"
    if not path.exists():
        return None
    records = json.loads(path.read_text(encoding="utf-8"))["requests"]
    return {"signatures": sorted(r["signature"] for r in records),
            "exact": sorted(f"{r['method']} {r['path']}" for r in records),
            "errors": sorted({f"{r['status']} {r['signature']}" for r in records
                              if r["status"] == "failed" or (isinstance(r["status"], int) and r["status"] >= 400)})}


def clip_seconds(path: Path) -> float | None:
    """Length of a clip, read with ffprobe (Playwright's webm has no duration header, so decode with ffmpeg as a fallback)."""
    for cmd in (["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],):
        try:
            out = sh(cmd).strip()
            if out and out != "N/A":
                return float(out)
        except (subprocess.CalledProcessError, FileNotFoundError, ValueError):
            pass
    try:
        text = subprocess.run(["ffmpeg", "-i", str(path), "-f", "null", "-"], capture_output=True, text=True).stderr # pragma: allowlist secret
        stamps = re.findall(r"time=(\d+):(\d+):([\d.]+)", text)
        if stamps:
            h, m, sec = stamps[-1]
            return int(h) * 3600 + int(m) * 60 + float(sec)
    except FileNotFoundError:
        pass
    return None


def judge(run: Path, claim: dict, pr: list[dict], base: list[dict], forced: set[str], frozen_at: str | None) -> dict:
    cid, reasons = claim["id"], []
    verdict = "pass"
    if claim["state"].get("backend") == "impossible":
        return {"id": cid, "verdict": "blocked", "reasons": [f"no real data can reach this state: {claim['state'].get('why', '')}"],
                "kind": claim["kind"], "statement": claim["statement"], "state": claim["state"],
                "attempts": {"pr": len(pr), "base": len(base)}, "evidence": [], "clips": [],
                "requests": {"pr": None, "base": None}}

    def cap(level: str, why: str) -> None:
        nonlocal verdict
        reasons.append(why)
        if RANK.index(level) > RANK.index(verdict):
            verdict = level

    if not pr:
        cap("not-run", "no attempt on the PR build")
    else:
        passed = [x for x in pr if x["status"] == "passed"]
        if passed and len(passed) < len(pr):
            cap("flaky", f"passed {len(passed)} of {len(pr)} attempts")
        elif not passed:
            at = pr[0]["failed_at"] or ""
            if at.startswith("expect:") or at == "guards":
                cap("fail", f"failed at '{at}': {pr[0]['error'][:200]}")
            else:
                cap("blocked", f"failed {at} (not at an expect: step), so the claim was not checked: {pr[0]['error'][:200]}")
        elif len(pr) < 3:
            cap("unproven", f"only {len(pr)} replay(s); Pass needs 3 of 3")
        if frozen_at and any(x["started"] and x["started"] < frozen_at for x in pr):
            cap("unverified", "an attempt started before the plan was frozen")
    if any(x["file"] in forced for x in pr) and claim["state"].get("backend") == "live":
        cap("unverified", "the spec forces state or waits on time (route, addInitScript, evaluate, waitForTimeout) against a live backend")

    control = claim["control"]
    if control["type"] == "none":
        cap("needs-human", f"no control: {control['reason']}")
    elif not base:
        cap("unproven", "control not run on the base build")
    elif any(x["status"] == "passed" for x in base):
        cap("unproven", "the check also passes on the base build, so it cannot tell the PR apart")
    elif not all((x["failed_at"] or "").startswith("expect:") for x in base):
        cap("unproven", f"base failed at '{base[0]['failed_at']}', not at an expect: step")

    own = sorted((run / "evidence" / "clips").glob(f"{cid.lower()}-*-pr.webm"))
    combined = [run / "evidence" / "clips" / name for name in claim.get("combined_clips", [])]
    lengths = {p.name: clip_seconds(p) for p in own + combined}
    if pr and not any(n is not None and n >= MIN_CLIP_SECONDS for n in lengths.values()):
        shown = ", ".join(f"{k} {v:.1f}s" if v is not None else f"{k} unreadable" for k, v in lengths.items()) or "no clip"
        cap("unproven", f"no clip of at least {MIN_CLIP_SECONDS:g} s shows this claim ({shown}); pace the steps or list a combined clip in the claim's combined_clips")

    source = claim["source"]
    if source.get("inferred"):
        cap("needs-human", "expected result is inferred, not quoted from a source")
    else:
        text = (run / source["file"]).read_text(encoding="utf-8")
        if normalize(source.get("quote", "")) not in normalize(text):
            cap("needs-human", f"quote not found verbatim in {source['file']}")
    if claim["kind"] == "visual":
        cap("needs-human", "visual change: a human approves before and after")

    return {"id": cid, "verdict": verdict, "reasons": reasons, "kind": claim["kind"], "statement": claim["statement"],
            "state": claim["state"], "attempts": {"pr": len(pr), "base": len(base)},
            "evidence": sorted(p.name for p in (run / "evidence").glob(f"{cid}-*.png")),
            "clips": sorted(p.name for p in (run / "evidence" / "clips").glob(f"{cid.lower()}-*.webm")),
            "requests": {"pr": request_log(run, cid, "pr"), "base": request_log(run, cid, "base")}}


def cmd_audit(a: argparse.Namespace) -> None:
    run = Path(a.run)
    plan_path = run / "plan.json"
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    entries = ledger(run)
    freezes = [e for e in entries if e["event"] == "freeze"]
    prints = {e["label"]: e for e in entries if e["event"] == "fingerprint"}
    global_issues = []
    if not freezes:
        global_issues.append("the plan was never frozen")
    elif freezes[-1]["plan_sha256"] != sha256(plan_path) or len(freezes) > 1:
        global_issues.append("plan.json changed after it was frozen")
    else:
        allow = run / "guard-allowlist.json"
        if freezes[-1].get("allowlist_sha256") != (sha256(allow) if allow.exists() else None):
            global_issues.append("guard-allowlist.json changed after the plan was frozen")
    if "start" not in prints or "end" not in prints:
        global_issues.append("missing start or end fingerprint")
    else:
        for part in ("worktrees", "backend"):
            if prints["start"][part] != prints["end"][part]:
                global_issues.append(f"{part} changed during the run: {prints['start'][part]} -> {prints['end'][part]}")
    for name, tree in prints.get("start", {}).get("worktrees", {}).items():
        if tree["dirty"]:
            global_issues.append(f"{name} worktree had uncommitted changes: {', '.join(tree['dirty'][:5])}")
    frozen_at = freezes[0]["at"] if freezes else None
    # Every .ts in the run's specs counts, helpers included: a run-local helper cannot hide a banned call.
    # The harness's support/walk.ts is the one sanctioned place for presentation pacing (references/specs.md).
    local_ts = list((run / "specs").glob("*.ts"))
    tainted = {p.stem for p in local_ts if FORCED_STATE.search(p.read_text(encoding="utf-8"))}
    forced = {p.name for p in (run / "specs").glob("*.spec.ts")
              if p.stem.removesuffix(".spec") in tainted
              or any(re.search(rf"from '\./{t}'", p.read_text(encoding="utf-8")) for t in tainted)}

    pr_attempts, base_attempts = attempts(run, "pr"), attempts(run, "base")
    claims = [judge(run, c, pr_attempts.get(c["id"], []), base_attempts.get(c["id"], []), forced, frozen_at)
              for c in plan["claims"]]
    for claim in claims:
        for issue in global_issues:
            claim["reasons"].append(issue)
            claim["verdict"] = "unverified"
    planned = {c["id"] for c in plan["claims"]}
    unplanned = sorted(set(pr_attempts) - planned)
    findings = []
    for fid, tries in sorted(attempts(run, "findings").items()):
        failed = [x for x in tries if x["status"] != "passed"]
        outcome = ("reproducible" if len(failed) == len(tries) >= 3 else "intermittent" if failed else "not reproduced")
        findings.append({"id": fid, "title": tries[0]["title"], "failed": len(failed), "of": len(tries), "outcome": outcome,
                         "error": failed[0]["error"][:200] if failed else ""})
    allow = run / "guard-allowlist.json"
    results = {"pr": plan.get("pr", {}), "audited_at": now(), "global_issues": global_issues, "claims": claims,
               "findings": findings, "notes": [e["text"] for e in entries if e["event"] == "note"],
               "unplanned_specs": unplanned, "fingerprint": prints.get("start"),
               "guard_allowlist": json.loads(allow.read_text(encoding="utf-8")) if allow.exists() else [],
               "not_covered": plan.get("not_covered", []),
               "walk_misses": jsonl(run / "walk-misses.jsonl", "pr"), "tooltips": jsonl(run / "tooltips.jsonl", "pr")}
    (run / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    (run / "report.md").write_text(render(run, plan, results), encoding="utf-8")
    append(run, {"event": "audit", "verdicts": {c["id"]: c["verdict"] for c in claims}})
    print((run / "report.md").read_text(encoding="utf-8"))


def jsonl(path: Path, label: str) -> list[dict]:
    """Rows of a walkthrough log (support/walk.ts) written by the given label's run."""
    if not path.exists():
        return []
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [r for r in rows if r.get("label") == label]


def render_walk(results: dict) -> list[str]:
    """Skipped interactions and tooltip coverage from walkthrough specs, so a silent miss is visible."""
    lines = []
    misses = results.get("walk_misses", [])
    if misses:
        lines += ["", f"### Walkthrough steps that did not happen ({len(misses)})", ""]
        lines += [f"- **{m['claim']}** {m['step']}: {m['error']}" for m in misses]
    tips = results.get("tooltips", [])
    if tips:
        none = [t for t in tips if t["kind"] == "none"]
        lines += ["", f"<details><summary>Tooltips: {len(tips) - len(none)} of {len(tips)} hovered buttons show one</summary>", "",
                  "| Claim | Button | Tooltip |", "|---|---|---|"]
        lines += [f"| {t['claim']} | {t['button']} | {t['tooltip'] if t['tooltip'] else '**none**'}"
                  f"{' (native title)' if t['kind'] == 'title' else ''} |" for t in tips]
        lines += ["", "</details>"]
    return lines


def render_coverage(plan: dict, results: dict) -> list[str]:
    """One row per feature the diff adds, with each case's result, so a feature with no case or only gaps stands out."""
    coverage = plan.get("coverage") or {}
    if not coverage:
        return ["", "**Coverage:** the plan has no coverage map, so features without a case cannot be seen"]
    outcome = {c["id"]: c["verdict"] for c in results["claims"]} | {f["id"]: f["outcome"] for f in results["findings"]}
    mocked = {c["id"] for c in results["claims"] if c["state"].get("backend") == "mock"}
    lines = ["", "### Coverage of what the diff adds", "", "| Feature or interaction | Cases |", "|---|---|"]
    for feature, cases in coverage.items():
        cells = []
        for case in cases:
            if case.lower().startswith("gap"):
                cells.append(f"**{case}**")
                continue
            ids = [cid for cid in case_ids(case) if cid in outcome]
            tags = [f"{outcome[cid]}{' (mock)' if cid in mocked else ''}" for cid in ids]
            cells.append(f"{case}: {', '.join(tags)}" if tags else f"{case} (earlier run)")
        lines.append(f"| {feature} | {'<br>'.join(cells)} |")
    return lines


def render(run: Path, plan: dict, results: dict) -> str:
    claims = results["claims"]
    counts: dict[str, int] = {}
    for c in claims:
        counts[c["verdict"]] = counts.get(c["verdict"], 0) + 1
    pr = plan.get("pr", {})
    lines = [f"## Verification (agent-run with os-test-ui, not a merge gate)", "",
             f"**{len(claims)} claims: " + ", ".join(f"{n} {v}" for v, n in sorted(counts.items(), key=lambda kv: RANK.index(kv[0]))) + "**"
             + f" · PR head `{pr.get('head', '?')[:7]}` vs base `{pr.get('base', '?')[:7]}`", ""]
    needs = [c for c in claims if c["verdict"] != "pass"]
    if needs:
        lines += ["### Needs you", ""] + [f"- **{c['id']} {c['verdict']}**: {c['reasons'][0]}" for c in needs] + [""]
    lines += ["| # | Claim | Kind | State | Result | Evidence |", "|---|---|---|---|---|---|"]
    for c in claims:
        state = c["state"]
        where = f"{state.get('backend', '?')} {state.get('project') or ''} {state.get('mode') or ''}".strip()
        lines.append(f"| {c['id']} | {c['statement']} | {c['kind']} | {where} | {c['verdict']} | "
                     + (", ".join([f"[{e}](evidence/clips/{e})" for e in c.get("clips", [])]
                                  + [f"[{e}](evidence/{e})" for e in c["evidence"]]) or "—") + " |")
    lines += render_coverage(plan, results)
    lines += render_walk(results)
    if results["findings"]:
        lines += ["", "**Findings from exploration** (not claims; each replayed by the runner):", ""]
        lines += [f"- **{f['id']}** {f['title']}: {f['outcome']} ({f['failed']} of {f['of']} replays failed)"
                  + (f" — {f['error']}" if f["error"] else "") for f in results["findings"]]
    lines += ["", "<details><summary>Why each verdict</summary>", ""]
    for c in claims:
        lines.append(f"- **{c['id']}** ({c['attempts']['pr']} PR attempts, {c['attempts']['base']} base): "
                     + ("; ".join(c["reasons"]) or "all checks held"))
    lines += ["", "</details>", "", "<details><summary>Request diff (/api/xperiflow/*, first repeat)</summary>", "",
              "Requests that finished while the test ran; one still in flight at the end is not counted.", ""]
    for c in claims:
        before, after = c["requests"]["base"], c["requests"]["pr"]
        if after is None:
            continue
        line = f"- **{c['id']}**: {len(after['signatures'])} PR requests"
        if before is None:
            line += " (not run on base)"
        else:
            added = sorted(set(after["signatures"]) - set(before["signatures"]))
            removed = sorted(set(before["signatures"]) - set(after["signatures"]))
            line += (f", {len(before['signatures'])} on base" + (f"; added {', '.join(added)}" if added else "")
                     + (f"; removed {', '.join(removed)}" if removed else ""))
        # Same method and exact path more than once in one page load (request bodies are not compared).
        counts = {s: after["exact"].count(s) for s in after["exact"]}
        repeated = [f"{s} x{n}" for s, n in sorted(counts.items()) if n > 1]
        if repeated:
            line += f"; same request repeated on the PR: {', '.join(repeated)}"
        if after["errors"]:
            line += f"; PR error responses: {', '.join(after['errors'])}"
        lines.append(line)
    lines += ["", "</details>", "", "<details><summary>Environment and rerun</summary>", ""]
    fp = results.get("fingerprint") or {}
    for name, tree in fp.get("worktrees", {}).items():
        lines.append(f"- {name}: `{tree['head'][:12]}`")
    for container, image in fp.get("backend", {}).items():
        lines.append(f"- {container}: {image}")
    if results["guard_allowlist"]:
        lines.append(f"- Guard allowlist: {', '.join(f'`{p}`' for p in results['guard_allowlist'])}")
    for note in results["notes"]:
        lines.append(f"- Note: {note}")
    if results["unplanned_specs"]:
        lines.append(f"- Specs not in the plan (ignored): {', '.join(results['unplanned_specs'])}")
    lines.append(f"- Run folder: `{run}`; traces stay local (`npx playwright show-trace <trace.zip>`)")
    lines.append("- Rerun: see `rerun.txt` in the run folder")
    if results["not_covered"]:
        lines += ["", "**Not covered:** " + "; ".join(results["not_covered"])]
    lines += ["", "</details>", ""]
    return "\n".join(lines)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252; the report has arrows and dashes
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True) # pragma: allowlist secret
    p = sub.add_parser("init")
    p.add_argument("--repo", default="DataSenseSoftware/synapse")
    p.add_argument("--pr", type=int, required=True) # pragma: allowlist secret
    p.add_argument("--home", required=True, help="OS_TEST_UI_HOME; the harness lives in <home>/harness") # pragma: allowlist secret
    p.set_defaults(fn=cmd_init)
    for name, fn in (("freeze", cmd_freeze), ("audit", cmd_audit)):
        p = sub.add_parser(name)
        p.add_argument("--run", required=True) # pragma: allowlist secret
        p.set_defaults(fn=fn)
    p = sub.add_parser("note")
    p.add_argument("--run", required=True) # pragma: allowlist secret
    p.add_argument("--text", required=True) # pragma: allowlist secret
    p.set_defaults(fn=cmd_note)
    p = sub.add_parser("fingerprint")
    p.add_argument("--run", required=True) # pragma: allowlist secret
    p.add_argument("--label", choices=("start", "end"), required=True) # pragma: allowlist secret
    p.add_argument("--worktree", action="append", default=[], help="name=path, e.g. pr=C:/.../pr-107")
    p.add_argument("--container", action="append", default=[], help="Docker container to fingerprint")
    p.set_defaults(fn=cmd_fingerprint)
    args = parser.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
