#!/usr/bin/env python3
"""Give an open PR the reviewers, labels and milestone its repo's checks need, and check that they took.

Usage:
  kyber_pr_meta.py apply --pr URL [--type TYPE] [--fix-version V ...] [--dry-run] [--rules FILE]
  kyber_pr_meta.py status --pr URL [--wait SECONDS] [--rules FILE]
  kyber_pr_meta.py body-check --repo OWNER/NAME --body FILE [--repo-dir DIR] [--rules FILE]

The rules are the run block's `pr.repos` (config/defaults.json, layers, your config): the `*` entry merged with the
repo's own entry. --rules names a JSON file holding that map instead.

apply       reads the PR and the repo (labels, open milestones, recent merged PRs into the PR's base) and plans:
            reviewers  people from the rule's `reviewers`, in order, until the PR has `minReviewers` individual people
                       requested or reviewing. Teams (GitHub requests CODEOWNERS teams itself), bots and the author
                       don't count, the way xperiflow's validate-pr.js counts them.
            labels     the rule's `labels`, `typeLabels[TYPE]` and, with `milestoneLabel`, the milestone's name; matched
                       to the repo's labels ignoring case. A label the repo lacks is reported, never created.
            milestone  the PR's own when set, else the first open milestone of: `milestones[<base>]`, the ticket's fix
                       version (--fix-version, also as MAJOR.MINOR), a release/ or hotfix/ base's version (X.Y.Z,
                       then X.Y), the one most recent merged PRs into the base carry, `milestoneFallback`.
            When gh may write to the repo (triage, push, maintain or admin), it requests, adds and sets them through
            the REST API, one call each so one bad login doesn't block the rest, then reads the PR again. When gh is
            read-only (a cloud VM's Cursor GitHub App token without GH_TOKEN), it writes nothing and prints the
            exact gh commands. Prints one JSON report.
            Exit 0: the PR has everything the rule asks. 1: something is still missing (named). 3: gh can't write
            here; run the printed commands with a token that can. 2: bad input or a gh read failed.
status      reads the PR again and the head commit's checks: the fields, the rule's `validateCheck` check run and
            its `ciStatus` (a commit status or check run). --wait polls until validation finished and CI started.
            Exit 0 when the fields are there, validation passed (or the rule names none) and CI started (or the
            rule names none); 1 otherwise; 2 on bad input.
body-check  runs the repo's own PR body validator (the rule's `validator`, an actions/github-script module such as
            xperiflow's .github/scripts/validate-pr.js) on a draft body with node, offline, with labels, a
            milestone and two reviewers stubbed in, so only body errors come back. The validator comes from the
            repo's default branch through gh, the copy CI runs, else from --repo-dir (default: the working
            folder's repo).
            Exit 0 when it passes or the rule names no validator, 1 with its errors, 2 when it can't run.

Standard library only. Prints no secret: gh holds the token, and only logins, labels and milestones are printed.
"""

from __future__ import annotations

import abc
import argparse
import base64
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))

import kyber_config as kc  # noqa: E402

PR_URL = re.compile(r"^(?:https?://github\.com/)?([\w.-]+)/([\w.-]+)(?:/pull/|#)(\d+)(?:[/?#].*)?$")
VERSION_BRANCH = re.compile(r"^(?:release|hotfix)/v?(\d+)\.(\d+)(?:\.(\d+))?")
WRITE_ROLES = ("triage", "push", "maintain", "admin")
RECENT_PRS = 50
EXIT_OK, EXIT_MISSING, EXIT_BAD, EXIT_READ_ONLY = 0, 1, 2, 3


class BadInput(ValueError):
    """Input the command can't use; the message says which."""


class ForgeError(RuntimeError):
    """A forge call failed; the message is the forge's, never a token."""


@dataclass(frozen=True)
class PrRef:
    owner: str
    repo: str
    number: int

    @property
    def slug(self) -> str:
        return f"{self.owner}/{self.repo}"

    @property
    def url(self) -> str:
        return f"https://github.com/{self.slug}/pull/{self.number}"


@dataclass
class PrState:
    ref: PrRef
    base: str
    author: str
    draft: bool
    head_sha: str
    labels: list[str]
    milestone: str | None
    people: list[str]
    teams: list[str]


@dataclass
class Plan:
    reviewers: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)
    milestone: str | None = None
    milestone_number: int | None = None
    milestone_source: str | None = None
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


class Forge(abc.ABC):
    """What this script reads from and writes to the PR's host."""

    @abc.abstractmethod
    def identity(self) -> str: ...

    @abc.abstractmethod
    def permissions(self, slug: str) -> dict[str, bool]: ...

    @abc.abstractmethod
    def pr(self, ref: PrRef) -> PrState: ...

    @abc.abstractmethod
    def labels(self, slug: str) -> list[str]: ...

    @abc.abstractmethod
    def open_milestones(self, slug: str) -> dict[str, int]: ...

    @abc.abstractmethod
    def recent_milestones(self, slug: str, base: str) -> list[str]: ...

    @abc.abstractmethod
    def checks(self, slug: str, sha: str) -> dict[str, str]: ...

    @abc.abstractmethod
    def file(self, slug: str, path: str) -> str: ...

    @abc.abstractmethod
    def run(self, command: list[str]) -> None: ...


class GhForge(Forge):
    """GitHub through the gh CLI, as whatever gh is signed in as (GH_TOKEN wins over gh's stored login)."""

    def __init__(self, gh: str = "gh"):
        self._gh = gh

    def _api(self, *args: str) -> str:
        try:
            done = subprocess.run([self._gh, "api", *args], capture_output=True, text=True, timeout=60)
        except FileNotFoundError:
            raise ForgeError("gh is not installed") from None
        except subprocess.TimeoutExpired:
            raise ForgeError(f"gh api {args[0]} timed out") from None
        if done.returncode:
            said = (done.stderr or done.stdout).strip().splitlines()
            raise ForgeError(said[-1] if said else f"gh api {args[0]} failed")
        return done.stdout

    def _lines(self, *args: str) -> list[str]:
        return [line for line in self._api(*args).splitlines() if line.strip()]

    def identity(self) -> str:
        try:
            who = json.loads(self._api("user"))
        except ForgeError as error:
            if "not accessible by integration" in str(error).lower():
                return "a GitHub App installation token (the Cursor GitHub App on a cloud VM)"
            return f"unknown ({error})"
        return f"{who.get('type', 'User').lower()} {who.get('login')}"

    def permissions(self, slug: str) -> dict[str, bool]:
        return json.loads(self._api(f"repos/{slug}")).get("permissions") or {}

    def pr(self, ref: PrRef) -> PrState:
        data = json.loads(self._api(f"repos/{ref.slug}/pulls/{ref.number}"))
        reviews = [json.loads(line) for line in self._lines(f"repos/{ref.slug}/pulls/{ref.number}/reviews", "--paginate", "--jq", ".[] | .user")]
        author = data["user"]["login"]
        people = []
        for user in [*data.get("requested_reviewers", []), *reviews]:
            if user and user.get("type") == "User" and user["login"] != author and user["login"] not in people:
                people.append(user["login"])
        return PrState(
            ref=ref,
            base=data["base"]["ref"],
            author=author,
            draft=bool(data.get("draft")),
            head_sha=data["head"]["sha"],
            labels=[label["name"] for label in data.get("labels", [])],
            milestone=(data.get("milestone") or {}).get("title"),
            people=people,
            teams=[team["slug"] for team in data.get("requested_teams", [])],
        )

    def labels(self, slug: str) -> list[str]:
        return self._lines(f"repos/{slug}/labels?per_page=100", "--paginate", "--jq", ".[].name")

    def open_milestones(self, slug: str) -> dict[str, int]:
        rows = self._lines(f"repos/{slug}/milestones?state=open&per_page=100", "--paginate", "--jq", ".[] | [.title, .number] | @json")
        return {title: number for title, number in map(json.loads, rows)}

    def recent_milestones(self, slug: str, base: str) -> list[str]:
        query = f"repos/{slug}/pulls?state=closed&base={quote(base, safe='')}&sort=updated&direction=desc&per_page={RECENT_PRS}"
        return self._lines(query, "--jq", ".[] | select(.merged_at != null) | .milestone.title // empty")

    def checks(self, slug: str, sha: str) -> dict[str, str]:
        found: dict[str, str] = {}
        for line in self._lines(f"repos/{slug}/commits/{sha}/check-runs?per_page=100", "--jq", ".check_runs[] | [.name, .status, .conclusion] | @json"):
            name, status, conclusion = json.loads(line)
            found.setdefault(name, conclusion or status)
        for line in self._lines(f"repos/{slug}/commits/{sha}/status", "--jq", ".statuses[] | [.context, .state] | @json"):
            context, state = json.loads(line)
            found.setdefault(context, state)
        return found

    def file(self, slug: str, path: str) -> str:
        return base64.b64decode(json.loads(self._api(f"repos/{slug}/contents/{path}"))["content"]).decode("utf-8")

    def run(self, command: list[str]) -> None:
        if command[:2] != ["gh", "api"]:
            raise BadInput(f"not a gh api command: {shlex.join(command)}")
        self._api(*command[2:])


def parse_pr(text: str) -> PrRef:
    match = PR_URL.match(text.strip())
    if not match:
        raise BadInput(f"{text!r} is not a GitHub PR URL or OWNER/NAME#N")
    return PrRef(match.group(1), match.group(2), int(match.group(3)))


def rule_for(repos: dict, slug: str) -> dict:
    rule = dict(repos.get("*", {}))
    own = next((value for key, value in repos.items() if key.lower() == slug.lower()), {})
    return kc.merge(rule, own)


def type_key(value: str | None) -> str | None:
    if not value:
        return None
    key = re.sub(r"[^a-z]+", "-", value.strip().lower()).strip("-")
    return {"story": "feature", "task": "feature", "new-feature": "feature", "bug-fix": "bug", "defect": "bug", "fit-and-finish": "fit-finish", "documentation": "docs"}.get(key, key)


def version_titles(version: str) -> list[str]:
    bare = version.strip().lstrip("vV")
    parts = bare.split(".")
    titles = [version.strip(), bare]
    if len(parts) >= 2:
        titles.append(".".join(parts[:2]))
    return list(dict.fromkeys(t for t in titles if t))


def choose_milestone(rule: dict, base: str, open_ms: dict[str, int], fix_versions: list[str], recent: list[str]) -> tuple[str | None, str | None]:
    candidates: list[tuple[str, str]] = []
    if base in rule.get("milestones", {}):
        candidates.append((rule["milestones"][base], f"pr.repos milestones[{base}]"))
    for version in fix_versions:
        candidates += [(title, f"ticket fix version {version}") for title in version_titles(version)]
    branch = VERSION_BRANCH.match(base)
    if branch:
        major, minor, patch = branch.groups()
        if patch is not None:
            candidates.append((f"{major}.{minor}.{patch}", f"base branch {base}"))
        candidates.append((f"{major}.{minor}", f"base branch {base}"))
    counts = Counter(title for title in recent if title in open_ms)
    if counts:
        top = max(counts.values())
        title = next(t for t in recent if counts.get(t) == top)
        candidates.append((title, f"{top} of the last {len(recent)} merged PRs into {base} with a milestone"))
    if rule.get("milestoneFallback"):
        candidates.append((rule["milestoneFallback"], "pr.repos milestoneFallback (nothing else matched; check it)"))
    for title, source in candidates:
        if title in open_ms:
            return title, source
    return None, None


def plan_for(rule: dict, pr: PrState, repo_labels: list[str], open_ms: dict[str, int], recent: list[str], change_type: str | None, fix_versions: list[str]) -> Plan:
    plan = Plan()
    if pr.milestone:
        plan.milestone, plan.milestone_source = pr.milestone, "already on the PR"
    else:
        plan.milestone, plan.milestone_source = choose_milestone(rule, pr.base, open_ms, fix_versions, recent)
        if plan.milestone:
            plan.milestone_number = open_ms[plan.milestone]
        elif rule.get("needsMilestone"):
            plan.problems.append(f"no open milestone matches base {pr.base} or the fix version; open milestones: {', '.join(open_ms) or 'none'}")

    by_lower = {name.lower(): name for name in repo_labels}
    key = type_key(change_type)
    wanted = list(rule.get("labels", []))
    if key and key in rule.get("typeLabels", {}):
        wanted.append(rule["typeLabels"][key])
    elif key:
        plan.notes.append(f"no label for change type {key!r} in pr.repos typeLabels")
    if rule.get("milestoneLabel") and plan.milestone:
        if plan.milestone.lower() in by_lower:
            wanted.append(plan.milestone)
        else:
            plan.notes.append(f"the repo has no label named like milestone {plan.milestone!r}")
    have = {label.lower() for label in pr.labels}
    required = set(rule.get("labels", []))
    for label in dict.fromkeys(wanted):
        actual = by_lower.get(label.lower())
        if actual is None:
            message = f"label {label!r} doesn't exist in {pr.ref.slug}; fix pr.repos or create it"
            (plan.problems if label in required else plan.notes).append(message)
        elif actual.lower() not in have and actual not in plan.labels:
            plan.labels.append(actual)
    if rule.get("needsLabel") and not pr.labels and not plan.labels:
        plan.problems.append("no label to add: set pr.repos labels or typeLabels for this repo, or pass --type")

    need = max(0, int(rule.get("minReviewers", 0)) - len(pr.people))
    taken = {login.lower() for login in [*pr.people, pr.author]}
    plan.reviewers = [login for login in rule.get("reviewers", []) if login.lower() not in taken][:need]
    if len(plan.reviewers) < need:
        plan.problems.append(
            f"needs {need} more reviewer(s) but pr.repos {pr.ref.slug} reviewers has only {len(plan.reviewers)} left after the author and those already asked"
        )
    if pr.teams:
        plan.notes.append(f"teams requested ({', '.join(pr.teams)}) don't count as individual reviewers")
    return plan


def commands_for(plan: Plan, pr: PrState) -> list[list[str]]:
    base = f"repos/{pr.ref.slug}"
    commands = [["gh", "api", "-X", "POST", f"{base}/pulls/{pr.ref.number}/requested_reviewers", "-f", f"reviewers[]={login}"] for login in plan.reviewers]
    if plan.labels:
        command = ["gh", "api", "-X", "POST", f"{base}/issues/{pr.ref.number}/labels"]
        for label in plan.labels:
            command += ["-f", f"labels[]={label}"]
        commands.append(command)
    if plan.milestone_number is not None:
        commands.append(["gh", "api", "-X", "PATCH", f"{base}/issues/{pr.ref.number}", "-F", f"milestone={plan.milestone_number}"])
    return commands


def missing(rule: dict, pr: PrState) -> list[str]:
    gaps = []
    if rule.get("needsLabel") and not pr.labels:
        gaps.append("labels: none")
    if rule.get("needsMilestone") and not pr.milestone:
        gaps.append("milestone: none")
    want = int(rule.get("minReviewers", 0))
    if len(pr.people) < want:
        gaps.append(f"reviewers: {len(pr.people)} of {want} individual people")
    return gaps


def can_write(forge: Forge, slug: str) -> tuple[bool, str]:
    try:
        perms = forge.permissions(slug)
    except ForgeError as error:
        return False, f"gh can't read {slug}'s permissions ({error})"
    granted = [role for role in WRITE_ROLES if perms.get(role)]
    if granted:
        return True, f"gh has {granted[-1]} on {slug}"
    return False, f"gh has no triage or write permission on {slug}"


def apply(forge: Forge, rule: dict, ref: PrRef, change_type: str | None, fix_versions: list[str], dry_run: bool) -> tuple[int, dict]:
    pr = forge.pr(ref)
    plan = plan_for(rule, pr, forge.labels(ref.slug), forge.open_milestones(ref.slug), forge.recent_milestones(ref.slug, pr.base), change_type, fix_versions)
    commands = commands_for(plan, pr)
    writable, why = can_write(forge, ref.slug)
    if pr.draft:
        plan.notes.append("the PR is a draft: the repo's PR checks run when it is marked ready")
    report: dict = {
        "pr": ref.url,
        "base": pr.base,
        "author": pr.author,
        "draft": pr.draft,
        "gh": forge.identity(),
        "canWrite": writable,
        "why": why,
        "plan": {"reviewers": plan.reviewers, "labels": plan.labels, "milestone": plan.milestone, "milestoneSource": plan.milestone_source},
        "applied": [],
        "failed": [],
        "commands": [],
        "problems": plan.problems,
        "notes": plan.notes,
    }
    if dry_run or not writable:
        report["commands"] = [shlex.join(c) for c in commands]
        if commands and not dry_run:
            return EXIT_READ_ONLY, report
        return (EXIT_MISSING if plan.problems else EXIT_OK), report
    for command in commands:
        try:
            forge.run(command)
            report["applied"].append(shlex.join(command))
        except ForgeError as error:
            report["failed"].append({"command": shlex.join(command), "error": str(error)})
            report["commands"].append(shlex.join(command))
    after = forge.pr(ref)
    report["missing"] = missing(rule, after)
    report["now"] = {"labels": after.labels, "milestone": after.milestone, "reviewers": after.people}
    return (EXIT_MISSING if report["missing"] or report["failed"] else EXIT_OK), report


def status(forge: Forge, rule: dict, ref: PrRef, wait: int, sleep=time.sleep) -> tuple[int, dict]:
    deadline = time.monotonic() + wait
    while True:
        pr = forge.pr(ref)
        found = forge.checks(ref.slug, pr.head_sha)
        validate = found.get(rule["validateCheck"]) if rule.get("validateCheck") else "not checked"
        ci = found.get(rule["ciStatus"]) if rule.get("ciStatus") else "not checked"
        validated = validate not in (None, "queued", "in_progress", "pending")
        settled = validated and (ci is not None or validate not in ("success", "not checked"))
        if settled or pr.draft or time.monotonic() >= deadline:
            break
        sleep(15)
    gaps = missing(rule, pr)
    report = {
        "pr": ref.url,
        "draft": pr.draft,
        "labels": pr.labels,
        "milestone": pr.milestone,
        "reviewers": pr.people,
        "missing": gaps,
        "validate": {"check": rule.get("validateCheck"), "result": validate or "not run"},
        "ci": {"check": rule.get("ciStatus"), "result": ci or "not started"},
    }
    if pr.draft:
        report["note"] = "draft: the repo's PR checks and CI start when it is marked ready"
    ok = not gaps and validate in ("success", "not checked") and ci is not None
    return (EXIT_OK if ok else EXIT_MISSING), report


HARNESS = r"""
const fs = require("fs");
const [validatorPath, bodyPath] = process.argv.slice(2);
const validate = require(validatorPath);
const body = fs.readFileSync(bodyPath, "utf8");
const pr = {
  number: 1, body, draft: false, user: { login: "kyber-body-check", type: "User" },
  labels: [{ name: "stub" }], milestone: { title: "stub" },
  requested_reviewers: [{ login: "stub-reviewer-1", type: "User" }, { login: "stub-reviewer-2", type: "User" }],
};
let comment = "";
let failed = null;
const github = {
  paginate: async () => [],
  rest: {
    pulls: { get: async () => ({ data: pr }), listReviews: async () => ({ data: [] }) },
    issues: {
      listComments: async () => ({ data: [] }),
      createComment: async (args) => { comment = args.body; return { data: {} }; },
      updateComment: async (args) => { comment = args.body; return { data: {} }; },
      deleteComment: async () => ({ data: {} }),
    },
  },
};
const context = { eventName: "pull_request", payload: { pull_request: { number: 1 } }, repo: { owner: "o", repo: "r" } };
const core = { setFailed: (m) => { failed = m; }, info: () => {}, warning: () => {}, notice: () => {}, getInput: () => "" };
(async () => {
  await (validate.default || validate)({ github, context, core });
  const errors = comment.split("\n").map((l) => l.match(/^\s*\d+\.\s*(?:\u274c\s*)?(.+)$/)).filter(Boolean).map((m) => m[1].trim());
  process.stdout.write(JSON.stringify({ failed, errors }));
})().catch((e) => { process.stderr.write(String(e && e.stack || e)); process.exit(3); });
"""


def body_check(forge: Forge, rule: dict, slug: str, body: Path, repo_dir: Path | None) -> tuple[int, dict]:
    validator = rule.get("validator")
    if not validator:
        return EXIT_OK, {"repo": slug, "validator": None, "result": "no validator configured for this repo"}
    node = shutil.which("node")
    if not node:
        return EXIT_BAD, {"repo": slug, "validator": validator, "result": "UNVERIFIED: node is not installed"}
    if not body.is_file():
        raise BadInput(f"can't read the body {body}")
    with tempfile.TemporaryDirectory(prefix="kyber-body-check-") as tmp:
        local = (repo_dir / validator) if repo_dir else None
        try:
            script = Path(tmp) / "validator.js"
            script.write_text(forge.file(slug, validator), encoding="utf-8")
            source = f"{slug} default branch"
        except ForgeError as error:
            if not (local and local.is_file()):
                return EXIT_BAD, {"repo": slug, "validator": validator, "result": f"UNVERIFIED: can't get the validator ({error})"}
            script, source = local, f"{local} (the default branch's copy was unreachable: {error})"
        harness = Path(tmp) / "harness.js"
        harness.write_text(HARNESS, encoding="utf-8")
        done = subprocess.run([node, str(harness), str(script.resolve()), str(body.resolve())], capture_output=True, text=True, timeout=60)
    if done.returncode:
        return EXIT_BAD, {"repo": slug, "validator": source, "result": f"UNVERIFIED: the validator crashed: {done.stderr.strip()[-400:]}"}
    out = json.loads(done.stdout)
    if out["failed"]:
        return EXIT_MISSING, {"repo": slug, "validator": source, "result": "fail", "errors": out["errors"]}
    return EXIT_OK, {"repo": slug, "validator": source, "result": "pass"}


def load_rules(path: str | None) -> dict:
    if path:
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise BadInput(f"can't read rules from {path}: {error}") from None
        if not isinstance(data, dict):
            raise BadInput(f"{path} must hold a JSON object of owner/name to rule")
        return data
    try:
        return kc.resolve(kc.PLUGIN_ROOT, kc.kyber_home(), None)["pr"]["repos"]
    except kc.ConfigError as error:
        raise BadInput(f"Kyber's config is invalid: {error}") from None


def repo_top() -> Path | None:
    here = Path.cwd().resolve()
    return next((folder for folder in (here, *here.parents) if (folder / ".git").exists()), None)


def main(argv: list[str] | None = None, forge: Forge | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rules", help="JSON file of owner/name to rule, in place of the run block's pr.repos")
    sub = parser.add_subparsers(dest="action", required=True)  # pragma: allowlist secret
    p_apply = sub.add_parser("apply")
    p_apply.add_argument("--pr", required=True)  # pragma: allowlist secret
    p_apply.add_argument("--type", help="change type: bug, feature, fit-finish, docs, or the ticket's type")
    p_apply.add_argument("--fix-version", action="append", default=[], help="the ticket's fix version; repeatable")
    p_apply.add_argument("--dry-run", action="store_true")
    p_status = sub.add_parser("status")
    p_status.add_argument("--pr", required=True)  # pragma: allowlist secret
    p_status.add_argument("--wait", type=int, default=0, help="seconds to wait for validation and CI")
    p_body = sub.add_parser("body-check")
    p_body.add_argument("--repo", required=True)  # pragma: allowlist secret
    p_body.add_argument("--body", required=True, type=Path)  # pragma: allowlist secret
    p_body.add_argument("--repo-dir", type=Path)
    args = parser.parse_args(argv)
    forge = forge or GhForge()
    try:
        repos = load_rules(args.rules)
        if args.action == "body-check":
            code, report = body_check(forge, rule_for(repos, args.repo), args.repo, args.body, args.repo_dir or repo_top())
        else:
            ref = parse_pr(args.pr)
            rule = rule_for(repos, ref.slug)
            if args.action == "apply":
                code, report = apply(forge, rule, ref, args.type, args.fix_version, args.dry_run)
            else:
                code, report = status(forge, rule, ref, args.wait)
    except (BadInput, ForgeError) as error:
        print(f"FAIL {error}", file=sys.stderr)
        return EXIT_BAD
    print(json.dumps(report, indent=2))
    return code


if __name__ == "__main__":
    sys.exit(main())
