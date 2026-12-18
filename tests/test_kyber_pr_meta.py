"""Tests for skills/kyber/scripts/kyber_pr_meta.py, which gives an open PR the reviewers, labels and milestone its
repo's PR check needs, reports whether that check passed and CI started, and runs the repo's own body validator; and
for the open-pr and fix-bug playbooks that call it."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent
SCRIPTS = REPO_ROOT / "skills" / "kyber" / "scripts"
spec = importlib.util.spec_from_file_location("kyber_pr_meta", SCRIPTS / "kyber_pr_meta.py")
pm = importlib.util.module_from_spec(spec)
sys.modules["kyber_pr_meta"] = pm
spec.loader.exec_module(pm)
kc = pm.kc

OPEN_PR = REPO_ROOT / "skills" / "kyber" / "playbooks" / "open-pr" / "PLAYBOOK.md"
FIX_BUG = REPO_ROOT / "skills" / "kyber" / "playbooks" / "fix-bug" / "PLAYBOOK.md"
REF = pm.PrRef("acme", "app", 7)
XPF = {
    "reviewers": ["lead", "second", "third"],
    "minReviewers": 2,
    "needsLabel": True,
    "needsMilestone": True,
    "typeLabels": {"bug": "Bug"},
    "milestoneLabel": True,
    "milestoneFallback": "N/A",
    "validateCheck": "validate",
    "ciStatus": "ci/all-tests",
}
OPEN_MS = {"N/A": 7, "4.6": 20, "4.4.1": 15, "5.0": 13}


def pr_state(**over) -> pm.PrState:
    values = dict(ref=REF, base="dev", author="ben", draft=False, head_sha="abc", labels=[], milestone=None, people=[], teams=[])
    values.update(over)
    return pm.PrState(**values)


class FakeForge(pm.Forge):
    def __init__(self, pr: pm.PrState, writable: bool = True, labels=("Bug", "5.0", "4.6", "XPF"), recent=("5.0", "5.0", "4.6"), checks=None, fail=()):
        self.state, self.writable, self.repo_labels, self.recent = pr, writable, list(labels), list(recent)
        self.found = checks or {}
        self.fail = set(fail)
        self.ran: list[list[str]] = []
        self.files: dict[str, str] = {}

    def identity(self) -> str:
        return "user ben"

    def permissions(self, slug):
        return {"pull": True, "triage": self.writable, "push": self.writable}

    def pr(self, ref):
        return self.state

    def labels(self, slug):
        return self.repo_labels

    def open_milestones(self, slug):
        return dict(OPEN_MS)

    def recent_milestones(self, slug, base):
        return self.recent

    def checks(self, slug, sha):
        return self.found

    def file(self, slug, path):
        if path not in self.files:
            raise pm.ForgeError("Not Found (HTTP 404)")
        return self.files[path]

    def run(self, command):
        joined = " ".join(command)
        if any(bad in joined for bad in self.fail):
            raise pm.ForgeError("Validation Failed (HTTP 422)")
        self.ran.append(command)
        s = self.state
        if "requested_reviewers" in joined:
            s.people.append(command[-1].split("=", 1)[1])
        elif joined.endswith(f"issues/{REF.number}/labels") or "/labels -f" in joined:
            s.labels += [part.split("=", 1)[1] for part in command if part.startswith("labels[]=")]
        elif "milestone=" in joined:
            number = int(command[-1].split("=")[1])
            s.milestone = next(title for title, n in OPEN_MS.items() if n == number)


def plan(rule=XPF, change_type="bug", fix=(), recent=("5.0", "5.0", "4.6"), **over) -> pm.Plan:
    pr = pr_state(**over)
    return pm.plan_for(rule, pr, ["Bug", "5.0", "4.6", "XPF"], dict(OPEN_MS), list(recent), change_type, list(fix))


# Milestone


def test_dev_gets_the_milestone_most_recent_merged_prs_into_it_carry():
    p = plan()
    assert (p.milestone, p.milestone_number) == ("5.0", 13)
    assert "2 of the last 3 merged PRs into dev" in p.milestone_source


def test_a_configured_milestone_for_the_base_wins_over_everything():
    p = plan(rule={**XPF, "milestones": {"dev": "4.6"}}, fix=["5.0"])
    assert (p.milestone, p.milestone_source) == ("4.6", "pr.repos milestones[dev]")


def test_the_tickets_fix_version_wins_over_recent_prs_and_matches_major_minor():
    assert plan(fix=["v4.6.0"]).milestone == "4.6"
    assert plan(fix=["4.4.1"]).milestone == "4.4.1"


@pytest.mark.parametrize("base, expected", [("release/v4.6.0", "4.6"), ("hotfix/v4.4.1", "4.4.1"), ("release/4.6", "4.6")])
def test_release_and_hotfix_branches_take_their_own_version(base, expected):
    assert plan(base=base, recent=()).milestone == expected


def test_the_fallback_is_used_only_when_nothing_else_is_open():
    p = plan(recent=("9.9",), base="feature/x")
    assert p.milestone == "N/A"
    assert "nothing else matched" in p.milestone_source


def test_no_open_match_and_no_fallback_is_a_problem_when_the_repo_needs_a_milestone():
    p = plan(rule={**XPF, "milestoneFallback": None}, recent=())
    assert p.milestone is None
    assert any("no open milestone" in problem for problem in p.problems)


def test_a_milestone_already_on_the_pr_is_kept():
    p = plan(milestone="4.6")
    assert (p.milestone, p.milestone_number, p.milestone_source) == ("4.6", None, "already on the PR")


# Labels


def test_type_and_milestone_labels_match_the_repos_labels_ignoring_case():
    p = plan(rule={**XPF, "typeLabels": {"bug": "bug"}})
    assert p.labels == ["Bug", "5.0"]


def test_labels_already_on_the_pr_are_not_added_again():
    assert plan(labels=["bug"]).labels == ["5.0"]


def test_a_missing_required_label_is_a_problem_and_a_missing_type_label_a_note():
    p = plan(rule={**XPF, "labels": ["Nope"], "typeLabels": {"bug": "Defect"}})
    assert any("'Nope' doesn't exist" in problem for problem in p.problems)
    assert any("'Defect' doesn't exist" in note for note in p.notes)
    assert not any("Defect" in problem for problem in p.problems)


@pytest.mark.parametrize("given, key", [("Bug", "bug"), ("Story", "feature"), ("Fit & Finish", "fit-finish"), (None, None)])
def test_ticket_types_map_to_type_label_keys(given, key):
    assert pm.type_key(given) == key


# Reviewers


def test_reviewers_fill_up_to_the_minimum_in_order_skipping_the_author_and_those_asked():
    assert plan().reviewers == ["lead", "second"]
    assert plan(author="lead").reviewers == ["second", "third"]
    assert plan(people=["second"]).reviewers == ["lead"]
    assert plan(people=["x", "y"]).reviewers == []


def test_too_few_configured_reviewers_is_a_problem_and_teams_are_noted():
    p = plan(rule={**XPF, "reviewers": ["ben"]}, teams=["approvers"])
    assert p.reviewers == []
    assert any("needs 2 more reviewer(s)" in problem for problem in p.problems)
    assert any("approvers" in note for note in p.notes)


def test_commands_are_one_rest_call_per_reviewer_then_labels_then_milestone():
    pr = pr_state()
    commands = [" ".join(c) for c in pm.commands_for(plan(), pr)]
    assert commands == [
        "gh api -X POST repos/acme/app/pulls/7/requested_reviewers -f reviewers[]=lead",
        "gh api -X POST repos/acme/app/pulls/7/requested_reviewers -f reviewers[]=second",
        "gh api -X POST repos/acme/app/issues/7/labels -f labels[]=Bug -f labels[]=5.0",
        "gh api -X PATCH repos/acme/app/issues/7 -F milestone=13",
    ]


# apply


def test_apply_with_write_access_sets_everything_and_the_pr_then_meets_the_rule():
    forge = FakeForge(pr_state())
    code, report = pm.apply(forge, XPF, REF, "bug", [], dry_run=False)
    assert code == pm.EXIT_OK
    assert len(report["applied"]) == 4 and report["missing"] == []
    assert report["now"] == {"labels": ["Bug", "5.0"], "milestone": "5.0", "reviewers": ["lead", "second"]}


def test_apply_without_write_access_writes_nothing_and_prints_the_exact_commands():
    forge = FakeForge(pr_state(), writable=False)
    code, report = pm.apply(forge, XPF, REF, "bug", [], dry_run=False)
    assert code == pm.EXIT_READ_ONLY
    assert forge.ran == [] and report["canWrite"] is False
    assert report["commands"][0] == "gh api -X POST repos/acme/app/pulls/7/requested_reviewers -f 'reviewers[]=lead'"
    assert "no triage or write permission" in report["why"]


def test_apply_reports_a_call_that_failed_and_keeps_going():
    forge = FakeForge(pr_state(), fail=["reviewers[]=lead"])
    code, report = pm.apply(forge, XPF, REF, "bug", [], dry_run=False)
    assert code == pm.EXIT_MISSING
    assert [f["command"] for f in report["failed"]] == ["gh api -X POST repos/acme/app/pulls/7/requested_reviewers -f 'reviewers[]=lead'"]
    assert report["now"]["milestone"] == "5.0"
    assert report["missing"] == ["reviewers: 1 of 2 individual people"]


def test_dry_run_writes_nothing_and_a_pr_that_already_meets_the_rule_needs_no_commands():
    forge = FakeForge(pr_state())
    code, report = pm.apply(forge, XPF, REF, "bug", [], dry_run=True)
    assert (code, forge.ran, len(report["commands"])) == (pm.EXIT_OK, [], 4)
    done = FakeForge(pr_state(labels=["Bug", "5.0"], milestone="5.0", people=["a", "b"]), writable=False)
    code, report = pm.apply(done, XPF, REF, "bug", [], dry_run=False)
    assert (code, report["commands"]) == (pm.EXIT_OK, [])


# status


def test_status_passes_when_validation_passed_and_ci_started():
    forge = FakeForge(pr_state(labels=["Bug"], milestone="5.0", people=["a", "b"]), checks={"validate": "success", "ci/all-tests": "pending"})
    code, report = pm.status(forge, XPF, REF, wait=0)
    assert code == pm.EXIT_OK
    assert report["validate"]["result"] == "success" and report["ci"]["result"] == "pending"


def test_status_stops_waiting_once_validation_fails_and_names_what_is_missing():
    forge = FakeForge(pr_state(), checks={"validate": "failure"})
    slept = []
    code, report = pm.status(forge, XPF, REF, wait=600, sleep=slept.append)
    assert (code, slept) == (pm.EXIT_MISSING, [])
    assert report["ci"]["result"] == "not started"
    assert "milestone: none" in report["missing"]


def test_status_waits_while_validation_runs():
    forge = FakeForge(pr_state(labels=["Bug"], milestone="5.0", people=["a", "b"]), checks={"validate": "in_progress"})

    def settle(_seconds):
        forge.found = {"validate": "success", "ci/all-tests": "pending"}

    code, _ = pm.status(forge, XPF, REF, wait=600, sleep=settle)
    assert code == pm.EXIT_OK


def test_status_says_a_drafts_checks_wait_for_ready():
    code, report = pm.status(FakeForge(pr_state(draft=True)), XPF, REF, wait=600, sleep=lambda s: pytest.fail("slept"))
    assert code == pm.EXIT_MISSING and "marked ready" in report["note"]


# body-check

FAKE_VALIDATOR = """
module.exports = async function ({ github, context, core }) {
  const { data: pr } = await github.rest.pulls.get({ pull_number: context.payload.pull_request.number });
  const errors = [];
  if (!/AIENG-\\d+/.test(pr.body)) errors.push("Jira ticket: missing");
  if (!/- \\[x\\] Agent/.test(pr.body)) errors.push("Implementation Details: Must select one");
  if (!pr.milestone || pr.labels.length === 0 || pr.requested_reviewers.length < 2) errors.push("fields missing");
  if (errors.length) {
    await github.rest.issues.createComment({ body: "<!-- m -->\\n## Failed\\n\\n" + errors.map((e, i) => `${i + 1}. \\u274c ${e}`).join("\\n") });
    core.setFailed(`PR validation failed with ${errors.length} error(s)`);
  }
};
"""
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


@needs_node
def test_body_check_runs_the_repos_validator_with_fields_stubbed_so_only_body_errors_come_back(tmp_path):
    forge = FakeForge(pr_state())
    forge.files[".github/v.js"] = FAKE_VALIDATOR
    body = tmp_path / "body.md"
    body.write_text("## Jira\n- XF-0000\n")
    code, report = pm.body_check(forge, {"validator": ".github/v.js"}, "acme/app", body, None)
    assert code == pm.EXIT_MISSING
    assert report["errors"] == ["Jira ticket: missing", "Implementation Details: Must select one"]
    body.write_text("AIENG-12\n- [x] Agent (fully autonomous)\n")
    assert pm.body_check(forge, {"validator": ".github/v.js"}, "acme/app", body, None) == (
        pm.EXIT_OK,
        {"repo": "acme/app", "validator": "acme/app default branch", "result": "pass"},
    )


@needs_node
def test_body_check_falls_back_to_the_local_copy_when_the_default_branch_is_unreachable(tmp_path):
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github" / "v.js").write_text(FAKE_VALIDATOR)
    body = tmp_path / "body.md"
    body.write_text("AIENG-12\n- [x] Agent\n")
    code, report = pm.body_check(FakeForge(pr_state()), {"validator": ".github/v.js"}, "acme/app", body, tmp_path)
    assert code == pm.EXIT_OK and "unreachable" in report["validator"]


def test_body_check_without_a_validator_passes_and_an_unreachable_one_is_unverified(tmp_path):
    body = tmp_path / "body.md"
    body.write_text("x")
    assert pm.body_check(FakeForge(pr_state()), {}, "acme/app", body, None)[0] == pm.EXIT_OK
    if shutil.which("node"):
        code, report = pm.body_check(FakeForge(pr_state()), {"validator": "missing.js"}, "acme/app", body, None)
        assert code == pm.EXIT_BAD and report["result"].startswith("UNVERIFIED")


# GhForge through a stub gh

GH_STUB = r"""#!/usr/bin/env python3
import json, os, sys
args = sys.argv[1:]
log = os.environ["GH_LOG"]
with open(log, "a") as f:
    f.write(json.dumps(args) + "\n")
path = args[1] if args[:1] == ["api"] else ""
if args[1:3] == ["-X", "POST"] or args[1:3] == ["-X", "PATCH"]:
    print("{}")
elif path == "user":
    print('{"message":"Resource not accessible by integration"}')
    print("gh: Resource not accessible by integration (HTTP 403)", file=sys.stderr)
    sys.exit(1)
elif path == "repos/acme/app":
    print(json.dumps({"permissions": {"pull": True, "triage": False, "push": False}}))
elif path == "repos/acme/app/pulls/7":
    print(json.dumps({
        "user": {"login": "ben", "type": "User"}, "base": {"ref": "dev"}, "draft": False, "head": {"sha": "abc"},
        "labels": [{"name": "Bug"}], "milestone": None,
        "requested_reviewers": [{"login": "ann", "type": "User"}, {"login": "ben", "type": "User"}],
        "requested_teams": [{"slug": "approvers"}],
    }))
elif path.startswith("repos/acme/app/pulls/7/reviews"):
    print(json.dumps({"login": "codex[bot]", "type": "Bot"}))
    print(json.dumps({"login": "carl", "type": "User"}))
elif path.startswith("repos/acme/app/labels"):
    print("Bug\n5.0")
elif path.startswith("repos/acme/app/milestones"):
    print(json.dumps(["5.0", 13]))
elif path.startswith("repos/acme/app/pulls?"):
    print("5.0")
else:
    print(f"unexpected {args}", file=sys.stderr)
    sys.exit(1)
"""


@pytest.fixture
def stub_gh(tmp_path, monkeypatch):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "gh").write_text(GH_STUB)
    (bin_dir / "gh").chmod(0o755)
    log = tmp_path / "gh.log"
    monkeypatch.setenv("GH_LOG", str(log))
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    return log


@pytest.mark.skipif(os.name == "nt", reason="needs a POSIX shell for the gh stub")
def test_gh_forge_counts_only_people_who_arent_the_author_and_a_read_only_app_token_gets_commands(stub_gh, tmp_path, capsys):
    rules = tmp_path / "rules.json"
    rules.write_text(json.dumps({"*": {"minReviewers": 0}, "Acme/App": {**XPF, "reviewers": ["ann", "dee", "eve"], "minReviewers": 3}}))
    code = pm.main(["--rules", str(rules), "apply", "--pr", "https://github.com/acme/app/pull/7", "--type", "bug"])
    report = json.loads(capsys.readouterr().out)
    assert code == pm.EXIT_READ_ONLY
    assert report["gh"].startswith("a GitHub App installation token")
    assert report["plan"] == {"reviewers": ["dee"], "labels": ["5.0"], "milestone": "5.0", "milestoneSource": "1 of the last 1 merged PRs into dev with a milestone"}
    assert any("approvers" in note for note in report["notes"])
    calls = [json.loads(line) for line in stub_gh.read_text().splitlines()]
    assert not any("-X" in call for call in calls)
    assert any(call[1].startswith("repos/acme/app/pulls?state=closed&base=dev&") for call in calls)


def test_a_bad_pr_reference_exits_2(capsys):
    assert pm.main(["--rules", os.devnull, "apply", "--pr", "not a pr"], forge=FakeForge(pr_state())) == pm.EXIT_BAD


def test_pr_references_parse_as_urls_or_short_form():
    assert pm.parse_pr("https://github.com/acme/app/pull/7/files") == REF
    assert pm.parse_pr("acme/app#7") == REF


# Config


def test_a_repos_rule_merges_over_star_ignoring_case():
    repos = {"*": {"minReviewers": 0, "typeLabels": {"bug": "bug"}}, "Acme/App": {"minReviewers": 2}}
    assert pm.rule_for(repos, "acme/app") == {"minReviewers": 2, "typeLabels": {"bug": "bug"}}
    assert pm.rule_for(repos, "other/repo") == repos["*"]


def test_defaults_carry_what_xperiflow_and_synapse_prs_need():
    repos = json.loads((REPO_ROOT / "config" / "defaults.json").read_text())["pr"]["repos"]
    xpf = pm.rule_for(repos, "datasensesoftware/xperiflow")
    assert xpf["minReviewers"] == 2 and xpf["needsLabel"] and xpf["needsMilestone"]
    assert xpf["validator"] == ".github/scripts/validate-pr.js"
    assert (xpf["validateCheck"], xpf["ciStatus"]) == ("validate", "circleci/all-tests")
    syn = pm.rule_for(repos, "DataSenseSoftware/synapse")
    assert syn["minReviewers"] == 2 and syn["typeLabels"]["bug"] == "bug" and "validator" not in syn


@pytest.mark.parametrize(
    "rule, error",
    [
        ({"minReviewers": -1}, "at least 0"),
        ({"minReviewers": "2"}, "must be a integer"),
        ({"minReviewers": True}, "must be a integer"),
        ({"reviewrs": []}, "not a known key"),
        ({"typeLabels": {"Bug": "Bug"}}, "does not match"),
    ],
)
def test_the_schema_rejects_bad_repo_rules(rule, error):
    schema = json.loads((REPO_ROOT / "config" / "schema.json").read_text())
    errors = kc.validate({"schemaVersion": 1, "pr": {"repos": {"acme/app": rule}}}, schema, schema)
    assert any(error in e for e in errors), errors


def test_the_schema_rejects_a_repo_key_that_isnt_owner_name():
    schema = json.loads((REPO_ROOT / "config" / "schema.json").read_text())
    assert kc.validate({"schemaVersion": 1, "pr": {"repos": {"just-a-name": {}}}}, schema, schema)


def test_the_run_block_lists_the_repos_with_rules(tmp_path):
    run = kc.resolve(REPO_ROOT, tmp_path, None)
    assert "DataSenseSoftware/xperiflow" in run["pr"]["repos"]
    assert "pr.repos: *, DataSenseSoftware/xperiflow, DataSenseSoftware/synapse" in kc.render_text(run)


# Playbooks


def test_open_pr_sets_the_fields_checks_the_body_and_confirms_ci():
    text = OPEN_PR.read_text()
    for needle in ("kyber_pr_meta.py apply --pr", "kyber_pr_meta.py status --pr", "kyber_pr_meta.py body-check", "Exit 3", "word for word"):
        assert needle in text
    assert "what's left for the user (labels, reviewers, milestone" not in text


def test_fix_bug_passes_its_type_to_the_pr_fields():
    assert "`--type bug`" in FIX_BUG.read_text()
