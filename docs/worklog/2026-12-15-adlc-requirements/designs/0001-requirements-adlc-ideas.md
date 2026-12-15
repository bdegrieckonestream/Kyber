# Requirements: Three ADLC Ideas and a Post-PR Readiness Check

**Date:** 2026-12-15
**Status:** Draft, from the settled decisions of [the grill](../brainstorming/0001-grill-adlc-requirements.md)
**Baseline:** Kyber `main`, 0.14.0

## Goal

Close three gaps the ADLC comparison found, without adding a new mechanism to the router:

1. Verify says where an expected value comes from, and says so when it can't be independent.
2. Code review reads a diff through four fixed lenses and says, for each finding, whether a patch or a redesign answers it.
3. A person can ask Kyber to drive an open PR to green, and it fails closed when it can't tell.

A fourth requirement, the readiness check, makes the third work on a cloud VM and says when it can't.

## Scope

In: the four requirements below, each a change to text, an extension or one new skill, plus its tests and CHANGELOG lines.

Out, deliberately:

- A stop-gate or merge-guard hook. Deferred; the hard limits stay prose.
- A sizing hint at the requirements checkpoint. Deferred.
- A premise and rule check, a run signature, worker-run hygiene and a cost lever (ideas 6 to 9). Not taken up.
- Any write to the ticket tracker. The tracker stays read-only in the base; ticket writes go only through a team layer's slots ([ADR-0006](../../../adr/0006-generic-base-with-team-and-personal-layers.md)).
- Copying text from either ADLC plugin. These are ideas, written in Kyber's own words.
- Changing `open-pr`'s default. It still doesn't start a babysit.

## R1. Independent expected values in verify

**Where:** `extensions/base/implement-spec/verify.md`, the Criteria and Live lanes and the report. The `tdd` extension is unchanged.

**Why:** The live lane says to drive the real entry point but not where the expected answer comes from. A verifier that takes it from the test writer's fixtures proves only that the tests agree with themselves.

| ID | Requirement |
| --- | --- |
| R1.1 | In the Criteria and Live lanes, every expected value comes from a source independent of the code and tests under check, in this order: a direct query of the real data store or system; a case worked by hand from the spec's rules; the spec's or ticket's own example. |
| R1.2 | A test writer's fakes, fixtures and helper code, and the implementation's own output, are never a source. A verifier brief still carries no summary of what changed. |
| R1.3 | Each lane result in the report names the source of its expected value (`query`, `hand-worked`, `spec example`) next to its command and result. |
| R1.4 | When no independent source is reachable (no data, no access, no worked case possible), the result is `unverified`, never `pass`. The report says what was missing. |
| R1.5 | Direct queries are read-only. A verifier never writes to a shared system to produce an expected value. |

**Verdict mapping (proposed default):** an `unverified` criterion makes the Criteria lane `inconclusive`, so the verdict can't be `verified`. An `unverified` live check uses the existing `verified, live lane open (<reason>)` verdict, with the reason naming the missing source. Either way it appears in the PR's Evidence and the final report's waiting-on-you list.

**Acceptance criteria**

- `verify.md` states R1.1 to R1.5, and its report template has a column or field for the source.
- A worked example in `verify.md` shows an `unverified` result.
- The lane table's "Passes when" text for Criteria and Live requires a named independent source.
- Version bump and CHANGELOG line for the changed extension; CI's item and SemVer checks pass.

## R2. Four review lenses and finding triage

**Where:** `extensions/base/code-review/SKILL.md`. It still uses `code-review` unchanged: the two axes, the smell baseline, the parallel sub-agents and the evidence rule.

**Why:** The extension is generic, and every finding gets the same fix pass, even one a patch can't fix.

| ID | Requirement |
| --- | --- |
| R2.1 | Each review sub-agent also reads the diff through four lenses, added to the existing axes and baseline, not replacing them: **rules**, **wiring**, **edges**, **deletion**. |
| R2.2 | **Rules:** does the diff break a documented rule of the repo (`AGENTS.md`, `.cursor/rules`, lint config, `CONTRIBUTING.md`)? Quote the rule. |
| R2.3 | **Wiring:** for each value the change passes between layers, name the test that fails if the value is dropped or renamed on the way. No such test is a finding. |
| R2.4 | **Edges:** empty and missing input, boundaries, repeated or concurrent calls, and a dependency that fails, each checked against what the change does. |
| R2.5 | **Deletion:** what in the diff can be deleted (dead code, a duplicate, a leftover), and what the diff deletes that something still uses. |
| R2.6 | Every finding is labeled **local fix** (a patch in the diff answers it) or **design signal** (the approach is wrong or the spec is, so a patch would hide it). |
| R2.7 | A local fix goes to the run's one fix pass. A design signal is never patched: it is reported, blocking when the evidence rule is met, and sent back to the design or spec step; in a build run it goes to the final report's waiting-on-you list. |
| R2.8 | The evidence rule and the existing `blocking` / `non-blocking` marks apply unchanged to every lens finding. |

**Acceptance criteria**

- `code-review` extension text carries R2.1 to R2.8 with the lens questions in Kyber's own words.
- The reporting section shows each finding with its axis or lens, its triage label and its blocking mark.
- The build playbook's fix-pass text and `implement-spec` extension are read for a conflict with R2.7; either none exists, or the same PR changes the text so a design signal isn't fixed by patch.
- Version bump and CHANGELOG line; CI passes.

## R3. The `drive-to-green` opt-in skill

**Where:** a new skill, `skills/drive-to-green/SKILL.md`, `origin: kyber`. No playbook calls it, so it is an **opt-in skill** in the glossary's sense. `kyber-help` may name it as a next step when a PR is open.

**Why:** Kyber stops at "PR opened". The comparison found that the babysitter in HG ADLC is the most useful thing past that point, and that its habit of reporting UNKNOWN rather than "0 failing" when a poll fails is what makes it safe to leave running.

**Fail closed**

| ID | Requirement |
| --- | --- |
| R3.1 | The skill reads each check's state as one of `passing`, `failing`, `pending` or `UNKNOWN`. A failed or partial poll, a missing or signed-out tool, a rate limit and a PR with no check results are all `UNKNOWN`. |
| R3.2 | Counts are printed only from a poll that succeeded in full. Otherwise the skill says `UNKNOWN`, never `0 failing`, and it never reports green. |
| R3.3 | An `UNKNOWN` state stops the skill with what it couldn't read and how to fix it. It doesn't retry in a loop. |

**Scope of action**

| ID | Requirement |
| --- | --- |
| R3.4 | On a draft PR, it works on CI failures only. It doesn't triage, answer or resolve review threads. |
| R3.5 | On a PR that isn't a draft, it also lists unresolved review threads, each with the R2.6 label. It changes nothing about them (see open question 2). |
| R3.6 | It auto-fixes only: a typo; a lint or format failure the repo's own tool reports; a clear bug, meaning one it reproduced, whose cause the log shows, and whose fix is local and small. |
| R3.7 | Anything else is reported and left alone: a flaky or infrastructure failure, a failure it can't reproduce, a design signal, a fix that needs a decision. |
| R3.8 | Fixes are bounded: at most three fix rounds (proposed default), each re-checked before the next. It stops with its findings when the cap is reached or a fix makes things worse. |
| R3.9 | It pushes only to the PR's own head branch, and only when that branch is one the run created or the user named. Otherwise it reports and stops. |

**Hard limits (the existing ones, restated for this skill)**

| ID | Requirement |
| --- | --- |
| R3.10 | It never merges, never marks a draft ready, never approves, and never pushes to the default branch. |
| R3.11 | It never writes to the ticket tracker, not even a status move. |
| R3.12 | It posts no PR comment and resolves no thread without a checkpoint, at any check-in level. Its report goes to the user in the reply. |
| R3.13 | A person has to ask for it. No playbook, hook or schedule starts it, and `open-pr`'s text still says opening a PR doesn't start a babysit. |

**Reads its tools from R4.** It re-checks the post-PR tools itself when it starts, and takes CI status from the CircleCI MCP server when connected, else from `gh pr checks`.

**Acceptance criteria**

- The skill's text states R3.1 to R3.13 and names, in its own steps, where each limit is enforced.
- Tests cover the status reader: a successful poll, a failed poll, a signed-out `gh`, and a PR with no checks each give the right state; none prints a count after a failed poll.
- Tests cover the action rules: a lint failure is fixed; a flaky test is reported; a fix that repeats the failure stops at the round cap.
- No playbook references the skill; `scripts/check_items.py` and the playbook checkpoint checks pass; `open-pr`'s sentence about babysitting is unchanged.
- Minor version bump (new skill) and CHANGELOG entry; item metadata passes CI.

## R4. The "post-PR tools" readiness check

**Where:** Kyber setup (`skills/kyber/references/setup.md` and the setup code it calls), and a one-line summary when `/kyber` setup runs on a cloud VM.

**Why:** R3 needs `gh` signed in and a CI source. On a cloud VM, a missing token is found only after the PR is open. The existing setup already tells a cloud run it is never blocked for lack of setup; this check keeps to that.

| ID | Requirement |
| --- | --- |
| R4.1 | Setup reports, as a "post-PR tools" block: whether `gh` is signed in (the result of `gh auth status`, or "gh not installed"); which CI source drive-to-green would use, the CircleCI MCP server when connected, else `gh pr checks`; and, on a cloud VM only, whether `GH_TOKEN` is set. |
| R4.2 | It only reports. It changes no config, writes no file, and never blocks or fails setup or a run. |
| R4.3 | It never stores, copies, logs or prints a secret: not in `~/.kyber/config.json`, a config repo, the run record, a feedback entry, a usage line or the setup form. For `GH_TOKEN` it reports `set` or `not set`, with no value, length or prefix. |
| R4.4 | It never asks the user to paste a token. A missing tool gets a one-line pointer to how to fix it (sign in with `gh auth login`; set `GH_TOKEN` in the Cloud Agent's secrets; connect the CircleCI MCP server), and setup carries on. |
| R4.5 | Detecting the CircleCI MCP server uses the tools the session already lists. The check makes no network call of its own to CircleCI and holds no CircleCI credential. |
| R4.6 | A result says what it means for drive-to-green: `ready`, `ready with fallback (gh pr checks)`, or `would stop with UNKNOWN: <reason>`. |

**Acceptance criteria**

- Tests (with `gh`, the environment and the tool list faked) cover: signed in; signed out; `gh` missing; cloud VM with and without `GH_TOKEN`; local run, where `GH_TOKEN` isn't checked; MCP connected and not connected.
- A test sets `GH_TOKEN` to a sentinel and asserts the sentinel appears nowhere in the output, in any written file or in the run record.
- A test shows setup completes with exit 0 when every tool is missing.
- `references/setup.md` documents the block. Skill `kyber` version bump and CHANGELOG line.

## Order of work

R4 before R3, since R3 reads R4's result. R1 and R2 are independent text changes and can go in any order or in parallel.

1. R1, `verify.md`.
2. R2, `code-review` extension.
3. R4, the readiness check.
4. R3, `drive-to-green`.

Each is a small PR. Per Kyber's release rules each bumps its item's version and CHANGELOG; the new skill makes R3's release a minor.

## Decisions to record

Proposed as ADRs (status Proposed), because they are hard to reverse, surprising without context and a real trade-off:

- [ADR-0007](../../../adr/0007-opt-in-fail-closed-drive-to-green.md): drive-to-green is opt-in and fails closed; `open-pr` stays no-babysit.
- [ADR-0008](../../../adr/0008-post-pr-tools-readiness-is-reported-never-stored.md): setup reports post-PR tool readiness and never stores secrets.

## Open questions and design concerns

1. **CircleCI is team content in a generic base.** [ADR-0006](../../../adr/0006-generic-base-with-team-and-personal-layers.md) keeps team-specific content in layers and reaches it through slots, and R4 names the CircleCI MCP server in the base. The decision was to report it, so this document does. A `ci-status` slot (a layer fills it with CircleCI, the base falls back to `gh pr checks`) would keep the base generic, at the cost of a new slot, which is part of the public interface after 1.0.0. Decide before the spec: name CircleCI in the base as an optional source, or add the slot.
2. **Review threads on a non-draft PR.** The decision says CI only on drafts and doesn't say what happens on a ready PR. R3.5 proposes report-only, which is the cautious reading. Replying to or resolving threads would be a later change.
3. **Round cap.** R3.8's three rounds is a proposal, not a settled number.
4. **Token names.** The decision names `GH_TOKEN`. `gh` also reads `GITHUB_TOKEN`, and Kyber's cloud clone accepts `KYBER_GITHUB_TOKEN`, `GH_TOKEN` and `GITHUB_TOKEN`. R4.1 checks `GH_TOKEN` as decided; whether to accept the others is open.
5. **Verdict for `unverified`.** R1's mapping onto the existing verdict names is a proposed default, since the existing table has no `unverified`.
6. **Not grilled: OneStream ADLC interoperability.** The comparison asked whether Kyber should interoperate with the `ADLC-Run` trailer or Azure usage. It belongs with the run signature (idea 7), which this work doesn't take up.
7. **Hooks don't cover cloud.** Nothing here relies on a hook, so all four requirements work on a Cursor Cloud VM. A later stop-gate would not, and would need the team-hook route the comparison mentions.
