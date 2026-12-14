# Grill: Kyber Phase Plan

**Status:** Complete
**Created:** 2026-12-11T19:00:00
**Goal:** Settle what Ben expects from Kyber, then the phase plan for phases 2 to 10.
**Changelog:**
- 2026-12-11T19:00:00: Initial draft with round 1 questions
- 2026-12-14T08:57:00: Widened the goal to Ben's expectations first; deferred round 1 unanswered; added round 2 (expectations)
- 2026-12-14T09:00:00: Round 2 answered (all yes); settled decisions 1 to 8; flagged the `checkins` default conflict; added round 3 (feedback system); started the glossary in `AGENTS.md`
- 2026-12-14T09:07:00: Round 3 answered (all yes, Q1 and Q2 broadened); settled decisions 9 to 16; glossary adds Shift left, Feedback entry, Bottleneck, Retro; added round 4 (feedback details, check-in config conflict moved here from Open)
- 2026-12-14T09:24:00: Round 4 answered (Q3 changed to agent judgment, no fixed limits; Q9 yes); settled decisions 17 to 24; amended decision 4 per R4 Q9; marked round 1 Q4 resolved by decision 6 and moved the rest of round 1 into round 5; glossary adds Feedback category, Catch stage, Principle drift; added round 5
- 2026-12-14T10:26:00: Round 5 answered except Q5 (pending a personal-skills inventory); settled decisions 25 to 30; dated note on decision 3 (OneStream UI verification comes in early as a proof step)
- 2026-12-14T10:34:00: Added round 6 (skill inventory close calls) with an inventory summary; round 5 Q5 answered by round 6; settled decisions 31 to 34; glossary adds Deprecated
- 2026-12-14T10:36:00: Round 6 Q7 remainder answered (`sk-b-stack` deprecated); settled decision 35; pstack TS skill vs synapse rules kept open
- 2026-12-14T10:46:00: Added round 7 (skill decisions) with summaries of the skill comparisons and the TypeScript vs synapse check; settled decisions 36 to 44 (resolving the round 6 follow-ups and the TS item); dated note on decision 32; glossary adds Addendum, Opt-in skill; added round 8 (`implement-spec`, language rules, usage tracking)
- 2026-12-14T10:56:00: Round 8 answered in part (Q3, Q5, Q6 yes; Q4 no; Q1, Q2, Q4 to be re-asked; Q7, Q8 carried to round 9); settled decisions 45 to 47; glossary adds Personal style, Usage record
- 2026-12-14T10:58:00: Round 8 Q8 answered (no: the retro only tags unused skills deprecated); settled decision 48; pruning dropped from round 9; glossary's Deprecated aligned
- 2026-12-14T10:57:00: Added round 9 (personal styles, `sk-b-stack` leftovers, synapse `as` ban, usage blind spot, branch names)
- 2026-12-14T10:58:00: Added round 9 Q8 (one build playbook), with a summary of the `autopilot-stack` vs `implement-spec` comparison; it re-asks R8 Q1 and Q2
- 2026-12-14T11:03:00: Round 9 answered (Q1 superseded by round 10; Q2 clarified and moot; Q3, Q5, Q8 yes; Q4 no; Q6 settled pending round 10); settled decisions 49 to 52; amended decision 44, notes on decisions 42 and 45; glossary adds Override; added round 10 (per-skill overrides)
- 2026-12-14T11:05:00: Round 10 answered (Q2 to Q5 yes; Q1 open with Ben's composition counter-idea); settled decisions 53 to 56; decision 42 superseded; glossary adds Extension skill and notes Addendum and Override as under review; added round 11 (extension skills)
- 2026-12-14T11:10:00: Round 11 answered (all yes); settled decisions 57 to 60; dated notes on decisions 28, 37, 52, 53; glossary replaces Addendum and Override with Extension skill; added round 12 (phase plan)
- 2026-12-14T11:15:00: Round 12 answered (all yes); settled decisions 61 to 65 (phase plan, parallelism, PR shape, exit proof, branch owner); Open reduced to the ADR step with candidates A to G
- 2026-12-14T11:17:00: Ben confirmed shared understanding and picked ADR candidates A, B, C, D, F (not E, G); drafted ADR-0001 to ADR-0005 as Proposed; session stays open pending an ADLC plugin comparison
- 2026-12-14T11:22:00: Added round 13 (ADLC comparison) with a summary of the comparison
- 2026-12-14T12:05:00: Round 13 answered in part (Q4 to Q7 and Q9 yes; Q1 to Q3 re-asked after explanations; Q8 recommendation changed, pending); settled decisions 66 to 70
- 2026-12-14T12:11:00: Round 13 Q1 to Q3 and revised Q8 answered yes; settled decisions 71 to 74; added Q10 (placement of divergence review and evidence before claims)
- 2026-12-14T12:15:00: Round 13 Q10 answered yes; settled decision 75; session closed (status Complete)

---

## Questions and answers

### Round 1 (deferred)

> **Deferred, unanswered.** Ben chose to settle what he expects from Kyber (round 2) before phase logistics. Q4 was later resolved by decision 6 (single home). Q1, Q2, Q3, Q5, and Q6 are re-asked in round 5 as Q2 to Q6.

**Q1 - Scope**: This session rebuilds Kyber's design from what PR #1 and PR #2 already settled, and produces the phase plan for phases 2 to 10 as the new source of truth. If the original design doc turns up, it gets reconciled into this one rather than replacing it.
_Recommended_: Yes.
_Answer_:

**Q2 - Phase 1**: Land PR #2 (version tooling and CI gates, 0.1.1) as-is before Phase 2 starts.
_Recommended_: Yes.
_Answer_:

**Q3 - Phase 2 scope**: Phase 2 vendors all 22 pstack playbooks and the skills they use, verbatim at `69cc683`, in one PR with no edits. Local changes come later, only through `local-addendum.md` files.
_Recommended_: Yes.
_Answer_:

**Q4 - Home for personal and onestream-developer skills**: Ben's personal skills and the onestream-developer picks move into Kyber (with `origin: personal` or `origin: onestream-developer`). ben-datasense-workflows removes its duplicates at cutover.
_Recommended_: Yes.
_Answer_: Resolved by decision 6 (Kyber is the single home); not asked separately.

**Q5 - Ben's rules vs pstack `worker.md`**: Ben's rules (draft PRs, Jira AIENG, `cursor/` branch prefix, repo validators, `sk-b-stack`) override pstack's `worker.md` through `local-addendum.md` files, not by editing vendored text.
_Recommended_: Yes.
_Answer_:

**Q6 - Brainstorm PR #38**: Merge ben-datasense-workflows PR #38 as the recorded input for Kyber.
_Recommended_: Yes.
_Answer_:

### Round 2 (expectations)

**Q1 - Primary user**: Kyber is for Ben first. Teammates may install it later, but nothing is designed for them now.
_Recommended_: Yes.
_Answer_: Yes.

**Q2 - Core value**: Kyber's value is a consistent process with proof at the end: the right playbook, its steps in the todo list, and evidence it worked. It is not a bigger pile of skills.
_Recommended_: Yes.
_Answer_: Yes.

**Q3 - Day-one task types**: Bug fix, small feature or Jira ticket, code review, and writing the PR. Spec implementation, OneStream UI testing, and docs come later.
_Recommended_: Yes.
_Answer_: Yes.

**Q4 - Default autonomy**: `checkins` defaults to `moderate`: stop for Ben at requirements and before the PR, and run everything else.
_Recommended_: Yes.
_Answer_: Yes. Autonomy is the last piece to solve; it will take several iterations and Ben's feedback. `moderate` is only the starting default.

**Q5 - Where it runs**: Both local Cursor and Cursor cloud agents, with the same behavior.
_Recommended_: Yes.
_Answer_: Yes.

**Q6 - Single home**: Kyber becomes the one place for every workflow skill Ben uses; pstack and the skill copies in ben-datasense-workflows go away.
_Recommended_: Yes.
_Answer_: Yes.

**Q7 - Success after a month**: Ben starts most tasks with `/kyber` and stops re-explaining his rules (draft PRs, Jira AIENG, branch names) to agents.
_Recommended_: Yes.
_Answer_: Yes.

**Q8 - Hard limits**: Kyber never merges PRs, never pushes to main, and never writes outside the repo (Jira, Teams, Confluence) without a checkpoint.
_Recommended_: Yes.
_Answer_: Yes.

### Round 3 (feedback system)

**Q1 - What counts as feedback**: Start with explicit feedback only: Ben saying what was wrong or right about a run. Implicit signals (edited output, rejected checkpoints) come later.
_Recommended_: Yes.
_Answer_: Yes, but broader. Feedback follows a **shift-left** principle: catch issues as early as possible, not in QA or production. It covers missed ticket requirements; bugs and where they were caught; slow processes; processes Ben dislikes; company infrastructure bottlenecks (for example, Windows cloud agents with no ready sim, so the sim runs in the VM and takes hours); clarity problems (Ben doesn't understand what an agent gave back during grilling and similar sessions); and drift from pstack's core principles. Feedback from teammates, saved so they can share what's going wrong, is a V2 item for when Kyber is handed to the team.

**Q2 - When it's captured**: At the pre-PR checkpoint Kyber asks one short question ("anything to change about how this run went?"), and `/kyber feedback <note>` works at any time.
_Recommended_: Yes.
_Answer_: Yes, and agents should also self-document bottlenecks, long setup, and long-running steps, so Ben doesn't have to and can see the agents' own pain points.

**Q3 - Where it's stored**: A `feedback/` folder in the Kyber repo, with one dated markdown file per entry, so local and cloud runs both reach it and fixes land in the same repo.
_Recommended_: Yes.
_Answer_: Yes.

**Q4 - What an entry records**: Task type, playbook and step, item versions, what happened, what Ben wanted, and severity.
_Recommended_: Yes.
_Answer_: Yes.

**Q5 - Turning feedback into changes**: Never automatic. A `retro` playbook, run on demand or on a schedule, clusters open entries, proposes item changes as one PR with version bumps, and closes the entries it addresses. Ben approves.
_Recommended_: Yes.
_Answer_: Yes.

**Q6 - Feedback drives autonomy**: A checkpoint Ben approves unchanged on several runs in a row becomes a candidate to loosen, and the retro proposes it. Check-in levels only change through that evidence.
_Recommended_: Yes.
_Answer_: Yes.

**Q7 - Timing**: Feedback capture ships right after the router works and before more playbooks are added, so everything later is tuned by it.
_Recommended_: Yes.
_Answer_: Yes.

### Round 4 (feedback details)

**Q1 - Categories**: Entries use a fixed category set: `requirement-miss`, `defect`, `slow`, `friction`, `bottleneck` (infrastructure outside Kyber), `clarity`, `principle-drift`.
_Recommended_: Yes.
_Answer_: Yes.

**Q2 - Shift-left measure**: `requirement-miss` and `defect` entries record the stage where the issue was caught (in-run, self-review, PR review, QA, production) and the earliest stage that could have caught it. The retro aims to move catches earlier.
_Recommended_: Yes.
_Answer_: Yes.

**Q3 - Agent self-reports**: Agents write entries themselves (author: agent) when setup goes over a threshold, a step goes over its expected time, a step retries or fails repeatedly, or they wait on infrastructure. Thresholds live in config, defaulting to 15 minutes for setup and 30 minutes for a step.
_Recommended_: Yes.
_Answer_: No. No fixed time limits, since some things legitimately take a long time. Agents judge for themselves what counts as unusually long and report it.

**Q4 - Timing data**: Every run records start and end times per step, so "slow" is measured rather than guessed.
_Recommended_: Yes.
_Answer_: Yes.

**Q5 - Agent entries don't interrupt**: Agent-written entries never trigger a checkpoint. They queue for the retro, where Ben can dismiss them.
_Recommended_: Yes.
_Answer_: Yes.

**Q6 - Bottleneck report**: The retro doesn't try to fix infrastructure bottlenecks inside Kyber. It rolls them into a running bottleneck report in the Kyber repo (frequency and time lost) that Ben can take to the company.
_Recommended_: Yes.
_Answer_: Yes.

**Q7 - Principles list**: Kyber keeps one short principles file, seeded from pstack's poteto-mode principles plus Ben's, and `principle-drift` entries cite the principle broken.
_Recommended_: Yes.
_Answer_: Yes.

**Q8 - Team-ready format**: Every entry has an author field from day one, so teammates can add entries in V2 without changing the format.
_Recommended_: Yes.
_Answer_: Yes.

**Q9 - The check-in config conflict**: Decision 4 says `moderate` stops at requirements and before the PR, but the shipped schema's `moderate` also stops at spec, and `config/defaults.json` ships `heavy`.
_Recommended_: Keep the spec stop in `moderate`, since autonomy gets loosened later through feedback, and switch the default from `heavy` to `moderate` when the router lands.
_Answer_: Yes. Decision 4 amended to match.

### Round 5 (check-ins and phase plan basics)

**Q1 - Check-ins and task size**: Ben asked whether check-in levels are about problem size. They aren't; they set how often Kyber stops for him. Keep one check-in setting. Task size is handled by the playbook (a small bug fix playbook has fewer checkpoints than a feature playbook), and feedback will show whether the router should also scale check-ins by size.
_Recommended_: Yes.
_Answer_: Yes.

**Q2 - Source of truth (was R1 Q1)**: This grill is the source of truth for Kyber's design and phase plan, and the original design doc is merged into it if it turns up.
_Recommended_: Yes.
_Answer_: Yes.

**Q3 - Phase 1 (was R1 Q2)**: Land kyber PR #2 (Phase 1 CI gates) as-is before Phase 2.
_Recommended_: Yes.
_Answer_: Yes.

**Q4 - Phase 2 scope (was R1 Q3)**: Phase 2 vendors all 22 pstack playbooks and their skills verbatim at `69cc683` in one PR. Local changes go only through `local-addendum.md`.
_Recommended_: Yes.
_Answer_: Yes.

**Q5 - Ben's rules vs pstack `worker.md` (was R1 Q5)**: Ben's rules override pstack's `worker.md` through local addenda, not by editing vendored text.
_Recommended_: Yes.
_Note_: Pending. Before answering, Ben wants an inventory of which personal skills would go into Kyber. Wherever a personal skill overlaps a Matt Pocock or pstack skill, he prefers Matt's or pstack's version. A separate inventory is being written.
_Answer_ (2026-12-14): Answered by round 6, which works through the inventory's close calls.

**Q6 - Brainstorm PR #38 (was R1 Q6)**: Merge ben-datasense-workflows PR #38 (the brainstorm) as the recorded input.
_Recommended_: Yes.
_Answer_: Yes.

**Q7 - Brainstorm candidates**: `diagnosing-bugs` and `retro`/`correct` go into the first wave (retro is now central to feedback). `os-test-ui` verification, `interrogate`, the decision trail, and the findings severity gate wait until the day-one task types work.
_Recommended_: Yes.
_Answer_: Yes, with one change: `os-test-ui` moves into the first wave as the proof step for changes that touch OneStream UI.

### Round 6 (skill inventory close calls)

**Inventory summary.** The inventory covers 29 skills: 21 in ben-datasense-workflows and 8 from onestream-developer. Its rule is Ben's: take Matt Pocock's or pstack's version wherever one does the same job, and keep the local one only where it adds something real. Pins are pstack `cursor/plugins@69cc683` and `mattpocock/skills@26fa27a`.

- **9 use upstream as is:** `ask-matt`, `codebase-design`, `code-review`, `grilling`, `implement`, `improve-codebase-architecture`, `tdd` (Matt's), `core-design-patterns` (dropped for Matt `codebase-design` and pstack's subtract-first skills), and `core-docs-adrs` (covered by `domain-modeling`'s ADR format).
- **8 use upstream plus a `local-addendum.md`** for Ben's rules (worklog, Jira, draft PRs, validators, team doc style): `domain-modeling`, `grill-with-docs`, `implement-spec`, `pr`, `to-spec`, `to-tickets`, `core-docs-write`, `core-docs-review`.
- **11 keep the local version:** `os-test-ui`, `os-react-rollover`, `os-guide-triage`, `fix-xperiflow`, `sync-repos`, `sk-b-stack`, `sk-b-understand`, `sk-jira-ticket`, and onestream-developer's `core-designflow-structure`, `core-designflow-juval-lowy-critic`, and `core-docs-structure`.
- **1 skip:** onestream-developer's `core-jira-ticket`, replaced by the `sk-jira-ticket` fork.

Lineage: 13 of Ben's 21 are vendored Matt copies and 1 is a fork of `core-jira-ticket`; only 7 are truly his. Moving to `26fa27a` picks up upstream fixes since the `9169c92` pins (`grilling` looks up every fact, `tdd` mock drift, `ask-matt` on-ramps). Eight close calls follow; some answers below reverse the inventory's recommendation.

**Q1 - `tdd`**: Matt and pstack both ship a skill named `tdd`, so Kyber can ship only one. Ship Matt's: `implement-spec` drives it and it covers more; pstack's "only when there's a cheap local test" can become a router rule.
_Recommended_: Yes.
_Answer_: Pending. Resolved in round 7 Q6.

**Q2 - `implement-spec`**: Ben's copy patches upstream lines to add four adapter steps (local worktree or cursor-cloud), run rules, and a ledger. Try a `local-addendum.md` first, and fall back to a patched copy with `SOURCE.md` if the adapter steps can't be written as overrides.
_Recommended_: Yes.
_Answer_: Pending. Re-asked in round 8 (Q1, Q2).

**Q3 - `sk-jira-ticket`**: Keep Ben's fork of `core-jira-ticket` (AIENG Story and Bug only, no story points, batch and frontier modes), since batch mode is too big for an addendum.
_Recommended_: Yes.
_Answer_: No. Deprecate `sk-jira-ticket` in favor of onestream-developer's newer Jira operating model skill. Details are being checked, including what replaces batch mode for `to-tickets`. Resolved in round 7 Q1.

**Q4 - Doc skills**: Keep onestream-developer's `core-docs-write` and `core-docs-review` over pstack `technical-writing` plus a team-voice addendum, so team repos aren't reviewed against two standards.
_Recommended_: Yes.
_Answer_: Pending. Ben asked for the differences first. Resolved in round 7 Q2.

**Q5 - `core-design-patterns`**: Drop it. Its "always think in patterns" pulls against Matt's deep modules and pstack's subtract-first principles.
_Recommended_: Yes.
_Answer_: Pending. Ben asked for an explanation. Resolved in round 7 Q3.

**Q6 - `ask-matt`**: Leave it out. Kyber's router replaces it, and vendoring it brings back routes to Matt skills Kyber won't ship.
_Recommended_: Yes.
_Answer_: Yes, but Kyber should have a "what should I do next" helper skill, like `ask-matt` or pstack `poteto-help`. Which one is still open. Helper resolved in round 7 Q5.

**Q7 - Trigger overlaps with pstack**: `sk-b-understand` and pstack `teach` both fire on "teach me" and "explain"; `sk-b-stack` and pstack `typescript-best-practices` both apply to `.ts` files. Resolve each overlap either by disabling pstack's version or by keeping both and letting Ben's win in an addendum.
_Recommended_: Decide per overlap.
_Answer_: Drop `sk-b-understand` (mark it deprecated) and use pstack `teach` and `ketchup` instead. Update 2026-12-14: deprecate `sk-b-stack` as well. Before relying on pstack `typescript-best-practices`, Ben wants it compared against synapse's linter rules and Best Practices Guide; that check is in progress. TS half resolved in round 7 Q9.

**Q8 - DesignFlow pair as opt-in**: Include onestream-developer's `core-designflow-structure` and `core-designflow-juval-lowy-critic`, but no playbook calls them by default.
_Recommended_: Yes.
_Answer_: Pending. Ben asked what it is. Resolved in round 7 Q4.

### Round 7 (skill decisions)

**Supporting findings.** Two follow-up checks fed this round.

- **Skill comparisons.**
  - *Jira:* There is no separately named Jira skill in onestream-developer. The "Jira operating model" skill is `core-jira-ticket`, which now carries the whole Jira Operating Model, is the ticket skill for the team pipeline, and moves to the new OneStream Jira site in onestream-developer PR #62. Ben's fork is still on the old site, which no longer takes creates. The team skill doesn't cover the fork's batch publish (one preview, dependency-ordered creates, native Blocks links), its saved tickets graph, frontier mode (which `implement-spec` depends on), or its house rules (Story and Bug only, no story points, always ask the service code).
  - *Docs:* onestream-developer's `core-docs-write`/`core-docs-review` are a lightly edited copy of Metabase's docs skills, with leftovers that don't apply. pstack `technical-writing` plus `unslop` is the stronger standard and matches Ben's no-em-dash rule. The osdev pair adds two things worth keeping: a review procedure (numbered issues, one non-blocking GitHub review) and "people, not users".
  - *Design patterns:* `core-design-patterns` and its always-on rule add interfaces, factories, and extension points before they're needed. Matt's `codebase-design` (seams only where a second adapter exists) and pstack's subtract-first and laziness principles push the other way. A worked example (adding CSV export) produced about four new classes under osdev's skill and the smallest diff under pstack's.
  - *DesignFlow:* the team's document-first design process (Righting Software, volatility decomposition, a folder of status-tracked docs) for new products or subsystems, with a Lowy-persona critic. pstack `architect` is a two-sentence "trace, sketch two shapes, pick one" step for the change at hand. They answer different questions.
  - *Next-step helper:* pstack `poteto-help` is a situation map ("which skill?") that routes without running work and picks up new skills from their frontmatter. `ask-matt` is a flow map (idea to merged). Neither checks repo state. `poteto-help` is the better base.
- **pstack TypeScript skill vs synapse.** The two disagree in 4 places: single `as` casts (pstack bans them; synapse allows them with a comment), casts in tests (synapse bans them and lints it), throwing in the data layer (synapse lints against it), and mocking (synapse fakes Xperiflow with MSW). None is dangerous. Synapse has 31 rules pstack doesn't mention, most of them linted. synapse has no file called "Best Practices Guide"; its `.cursor/rules/` serves as one. Deprecating `sk-b-stack` loses 18 TypeScript and React rules that live nowhere else, plus non-TypeScript rules (Python, the stacked-PR rule, branch naming, explanation style) that need homes. The check recommended keeping pstack's skill with a synapse addendum.

**Q1 - Jira**: Deprecate `sk-jira-ticket` and use onestream-developer's `core-jira-ticket` (the Jira operating model skill) once onestream-developer PR #62 lands. Keep `sk-jira-ticket`'s batch mode as a small add-on skill that defers to `core-jira-ticket`.
_Recommended_: Yes.
_Answer_: Yes.

**Q2 - Doc skills**: Use pstack `technical-writing` plus `unslop`, with an addendum for onestream-developer's review format and "people, not users".
_Recommended_: Yes.
_Answer_: Yes.

**Q3 - `core-design-patterns`**: Keep it out of the defaults; load it only in team Python repos, where it's the house standard.
_Recommended_: Yes.
_Answer_: Yes.

**Q4 - Design step**: pstack `architect` is the default design step; the DesignFlow pair is opt-in, never called by a playbook by default.
_Recommended_: Yes.
_Answer_: Yes.

**Q5 - `kyber-help`**: Build `kyber-help` on `poteto-help`, plus `ask-matt`'s flow map, a repo-state check (spec, tickets, frontier), and `ketchup`'s waiting-on-you list. It respects Kyber's config.
_Recommended_: Yes.
_Answer_: Yes.

**Q6 - `tdd`**: Ship Matt's `tdd`.
_Recommended_: Yes.
_Answer_: Yes.

**Q7 - `implement-spec`**: Ben's adapter steps go in an addendum, with a patched copy as the fallback.
_Recommended_: Yes.
_Answer_: Unclear to Ben; re-asked in round 8.

**Q8 - Personal rules**: Ben's non-language rules (from `sk-b-stack` and elsewhere) go in one personal rules addendum that every playbook loads.
_Recommended_: Yes.
_Answer_: Yes.

**Q9 - Synapse TypeScript addendum**: Keep pstack `typescript-best-practices` on, and add a synapse addendum with precedence, the four conflict resolutions, the 18 `sk-b-stack` rules, and a pointer to synapse's rule files.
_Recommended_: Yes.
_Answer_: No. Deprecate or disable pstack `typescript-best-practices`. Repo rules belong in the repo, enforced by lint or by `AGENTS.md` and `.cursor` rules; a gap gets a new lint rule or rules-file change, not a Kyber skill. Ben also wants synapse to ban `as` everywhere (no comment exception) and keep the test-cast ban; that's a synapse change outside Kyber.

### Round 8 (`implement-spec`, language rules, usage tracking)

**Q1 - `implement-spec` need**: Keep `implement-spec` at all? pstack's `autopilot-stack` covers parallel multi-ticket runs.
_Recommended_: Keep `implement-spec`, since its cloud-or-worktree adapters are something `autopilot-stack` lacks.
_Answer_: Re-asked (round 9 Q8). Ben asks why keep both `autopilot-stack` and `implement-spec`, and whether they can be consolidated. A comparison is in progress.

**Q2 - `implement-spec` form**: If kept, Ben's adapter steps go in an addendum, falling back to a patched copy only if the addendum can't express them.
_Recommended_: Yes.
_Answer_: Re-asked (round 9 Q8). Ben was unclear on what an addendum is, and this depends on Q1.

**Q3 - Language-rule principle**: Kyber ships no language or style skills. Each repo's lint and rules files are the source of truth, and a gap is fixed in that repo.
_Recommended_: Yes.
_Answer_: Yes, with a refinement: repo standards come first, but Ben can keep personal coding styles. For example, in Python he hates when agents write something with an asterisk that switches off type checking; he prefers strict typing, and Xperiflow has no lint rule stopping it. Before applying a personal style, the agent checks the repo's rules to confirm the repo allows it.

**Q4 - The 18 `sk-b-stack` TS/React rules**: Move them into synapse (lint rules where checkable, otherwise `.cursor/rules` or `AGENTS.md`), together with the `as` ban, as one synapse PR outside Kyber's phases.
_Recommended_: Yes.
_Answer_: No. Ben believes `sk-b-stack`'s rules are already in synapse's lint and rules, so he doesn't want them moved. The TypeScript comparison found 18 rules that exist only in `sk-b-stack`, so whether dropping them is fine will be re-asked.

**Q5 - Usage tracking**: Every Kyber run records which playbook and skills it used, in the same run record as step timing.
_Recommended_: Yes.
_Answer_: Yes. Ben asked about cost and where it's documented. It's cheap: one short line per run and no extra model calls. It's operational data, not a worklog, kept in a usage folder next to `feedback/`.

**Q6 - Usage storage**: Usage records go to an append-only monthly file in the Kyber repo next to `feedback/`, so local and cloud runs both reach it.
_Recommended_: Yes.
_Answer_: Yes.

**Q7 - Visibility limit**: Usage only counts what runs through Kyber. Skills Cursor loads on its own outside `/kyber` aren't seen, which is accepted for now.
_Recommended_: Yes.
_Answer_: Unanswered; carried to round 9.

**Q8 - Pruning loop**: The retro lists skills unused for 60 days as deprecation candidates. Approved ones are marked deprecated and added to `disabled.skills`, then deleted after one more unused window.
_Recommended_: Yes.
_Answer_: No. The retro only adds a deprecated tag to skills it flags as unused. Nothing is switched off or deleted automatically; Ben decides whether to delete.

### Round 9 (personal styles and leftovers)

**Q1 - Personal styles**: Personal styles go in the personal rules addendum. The agent checks the repo's rules first. If the repo forbids a style, the repo wins and the agent tells Ben. If the repo is silent, the style applies.
_Recommended_: Yes.
_Answer_: Superseded by round 10 (per-skill overrides).

**Q2 - Python example**: Is the asterisk pattern `Any`, untyped `*args`/`**kwargs`, or `# type: ignore`?
_Recommended_: Treat all three as off-limits in Ben's personal style.
_Answer_: The pattern was the keyword-only marker from `sk-b-stack`, for example `def create_forecast(project_id: int, *, forecast_horizon: int, include_actuals: bool) -> None`. For the record: `*` makes the parameters after it keyword-only; it doesn't turn off type checking. Moot for now (see Q3).

**Q3 - `sk-b-stack` leftovers (was R8 Q4)**: Drop the 18 rules found only in `sk-b-stack` (for example, the React state updater form, accessibility state, the cmdk Enter guard, and real-browser checks). Anything that matters will surface through feedback and become a synapse lint rule.
_Recommended_: Yes.
_Answer_: Yes. Ben is emptying `sk-b-stack`'s contents now (a separate ben-datasense-workflows PR): he has no current personal styles and expects the repos to cover them, and he'll add styles back as he goes. He suggested naming personal skills after a person's initial; superseded by round 10.

**Q4 - Synapse `as` ban**: Ban `as` everywhere in synapse, with no comment exception and the test ban kept, as its own synapse PR started now.
_Recommended_: Yes.
_Answer_: No. Leave synapse alone for now; no synapse PR.

**Q5 - Usage blind spot (was R8 Q7)**: Usage counts only `/kyber` runs; skills Cursor loads on its own outside `/kyber` aren't seen.
_Recommended_: Yes, acceptable for now.
_Answer_: Yes, accept the blind spot.

**Q6 - Branch names**: Use `bdegrieck/{TICKET}_{slug}` everywhere, cloud included, through the personal rules addendum.
_Recommended_: Yes.
_Answer_: Ben prefers `bdegrieck/{TICKET}_{slug}` locally and `cursor/{TICKET}_{slug}` in the cloud, since cloud agents enforce the `cursor/` prefix. It should come from his personal preferences, not from the playbook. Settled pending round 10's location question.

**Finding: `autopilot-stack` vs `implement-spec`.** `autopilot-stack` is an 8-line pstack playbook that runs `autopilot-full` without merging: a queue of separate items, one cloud owner per PR, ready (not draft) PRs, and strong independent verification (only a verdict from an agent that didn't write the code counts), plus a decision trail and a stuck-agent audit. Ben's `implement-spec` builds one spec's ticket graph: it reads the tickets graph and frontier, runs one implementer per ticket (at most 3 cloud workers or 1 local worktree, because the xperiflow Docker stack can't run twice), lands tickets one at a time on one integration branch with one draft PR per repo, and keeps a ledger. Its weak spot is verification: one static `code-review` and one fix pass, with nothing proving the result live. They overlap less than their names suggest. The comparison proposes `implement-spec` as the base, with pstack's verification, decision trail, cloud audit tick, and a stacked PR shape added through addenda; a queue of independent items becomes a ticket set with no blocking edges.

**Q7** was pruning, which decision 48 already settles, so it's not asked.

**Q8 - One build playbook (re-asks R8 Q1 and Q2)**: `implement-spec` is the base, with its upstream text untouched. Through addenda it takes from pstack: an independent verification step after the fix pass (`os-test-ui` or the repo's `verify-*` skill), a decision trail next to the ledger, and a PR-shape choice (integration, stacked, or one draft PR per independent ticket, which covers `autopilot-stack`'s job). `autopilot-stack` and `autopilot-full` stay vendored but go in `disabled.playbooks`. Ready PRs and owner force-push stay out.
_Recommended_: Yes.
_Answer_: Yes, one build playbook as recommended.

Ben also questioned whether every skill should read one personal file each time to check for overrides, and wants something more flexible and feedback-driven. That led to round 10.

### Round 10 (per-skill overrides)

**Q1 - Per-skill overrides**: Personal preferences live in per-skill override files, not one global personal file. Kyber loads a person's override only when that skill runs.
_Recommended_: Yes.
_Answer_: Open. Ben's counter-idea: use the composition pattern from Matt's and pstack's repos. For example, Matt's `grill-with-docs` extends `grilling`: it calls the base skill, then adds context and rules without overriding it. Ben suggests that pattern for personal preferences. Re-asked as round 11 Q1.

**Q2 - Layout**: `overrides/<person>/<skill>.md` (for example `overrides/bdegrieck/pr.md`), so teammates get their own folder in V2. This replaces the "personal rules addendum" of decision 42 and the `sk-b-stack` naming.
_Recommended_: Yes.
_Answer_: Yes.

**Q3 - Feedback fills them**: When a feedback entry states a preference, the retro proposes which skill's override it belongs in, and Ben approves.
_Recommended_: Yes.
_Answer_: Yes.

**Q4 - Cross-cutting preferences**: A preference used by several skills (for example branch naming) lives once, in the override of the skill that owns that behavior. Other skills call that skill rather than copying the rule.
_Recommended_: Yes.
_Answer_: Yes.

**Q5 - Repo first**: Before applying an override, the agent checks the repo's rules. The repo wins, and the agent says so.
_Recommended_: Yes.
_Answer_: Yes.

### Round 11 (extension skills)

**Q1 - Extension skills**: Personal preferences live in extension skills built the way `grill-with-docs` extends `grilling`. Each one names its base skill, tells the agent to use it, and then adds rules that take precedence. The base text is never touched.
_Recommended_: Yes.
_Answer_: Yes.

**Q2 - One mechanism**: Team-level local addenda (for example the `pr` validator and draft rule, the `implement-spec` adapters, the onestream-developer doc review format) become extension skills too, so Kyber has a single way to customize a vendored skill. This replaces the "local-addendum.md" and "override" terms.
_Recommended_: Yes.
_Answer_: Yes.

**Q3 - Layout**: `extensions/<owner>/<base-skill>/SKILL.md`, where owner is `kyber` for team-level extensions and a person's handle (`bdegrieck`) for personal ones. This updates round 10 Q2's layout.
_Recommended_: Yes.
_Answer_: Yes.

**Q4 - Who picks them**: Extensions don't auto-trigger on their own. The base skill keeps its trigger, and when it fires the router swaps in the matching extension (personal over team over base), so two skills never load for one job.
_Recommended_: Yes.
_Answer_: Yes.

### Round 12 (phase plan)

**Q1 - Phase sequence**:
- **P0** scaffold (done).
- **P1** CI gates (PR #2).
- **P2** vendor pstack verbatim at `69cc683`, with defaults disabling `autopilot-stack`, `autopilot-full`, and `typescript-best-practices`.
- **P3** router: the `/kyber` front door on poteto-mode, config merge with `~/.kyber`, `disabled.*`, check-ins defaulting to `moderate`, extension resolution (personal over team over base), and model roles.
- **P4** run record and feedback capture: step timing, usage lines, feedback entries from Ben and from agents, and the `feedback/` and `usage/` folders.
- **P5** vendor Matt's skills at `26fa27a` plus the team extensions (`pr`, worklog/ADR for `domain-modeling` and `grill-with-docs`, `to-spec`, `to-tickets`).
- **P6** day-one playbooks with proof (bug fix with `diagnosing-bugs`, small feature or ticket, code review, PR), `os-test-ui` as the OneStream UI proof step, and Jira via `core-jira-ticket` plus the batch add-on.
- **P7** retro playbook: clusters feedback into one PR, the bottleneck report, usage deprecation tags, and the principles file.
- **P8** build playbook: `implement-spec` base plus extensions (independent verify step, decision trail, PR shapes).
- **P9** `kyber-help`, the doc-writing extension on `technical-writing`, DesignFlow opt-in, `core-design-patterns` for Python only, and Ben's keepers (`os-react-rollover`, `os-guide-triage`, `fix-xperiflow`, `sync-repos`).
- **P10** cutover: uninstall pstack, dedupe ben-datasense-workflows (deprecated tags), tag 1.0.0.

_Recommended_: Yes.
_Answer_: Yes.

**Q2 - Parallelism**: P2 and P5 (vendoring only) can run in parallel. P3 waits for P2, and P4 waits for P3. After P4, P6 to P9 can run in parallel, and P10 comes last.
_Recommended_: Yes.
_Answer_: Yes.

**Q3 - One PR per phase**: Each phase is one PR with its version bump and CHANGELOG lines, opened as a draft PR that Ben merges.
_Recommended_: Yes.
_Answer_: Yes.

**Q4 - Exit proof**: Every phase passes the CI gates. From P6 on, a phase also needs one real `/kyber` run on an actual synapse or xperiflow ticket, with its run record and feedback entry attached to the PR.
_Recommended_: Yes.
_Answer_: Yes.

**Q5 - Branch naming owner**: The router creates every run's branch, so the branch-naming rule lives in the router's extension (`extensions/bdegrieck/kyber-router`).
_Recommended_: Yes.
_Answer_: Yes.

### Round 13 (ADLC comparison)

**Finding: Kyber vs HG's ADLC plugin.** ADLC is a Claude Code plugin from HG Capital that takes a Linear or Jira ticket from idea to merged PR: refine, plan, breakdown, execute, PR, address feedback, with fresh-context review gates, TDD, and a PR babysitter. It's a strong execution engine but a weak learning loop; Kyber is the opposite (router, check-in levels, feedback and retro, extension skills, Cursor local and cloud). ADLC is more rigorous in the middle and end of a run: checking the plan against the spec, never trusting a worker's "done", and keeping tests honest.

- **Licensing.** HG's plugin has no license, so all rights are reserved: Kyber takes ideas only, rewritten in its own words, and copies no files. Its TDD, debugging, and review-reception skills derive from obra/superpowers, which is MIT; if Kyber wants any, it takes them from superpowers with its license.
- **Not the team's ADLC.** onestream-developer's `core-adlc-*` skills are a separate pipeline with the same name. One HG idea already crossed over: `core-adlc-divergence-review` is a close adaptation of HG's divergence review.
- **Ben's own material.** The zip is Ben's working copy and includes his `SLOW-THINGS.md` (35 measured bottleneck items from Synapse, xpd, Jira, and worktree work) and `FEEDBACK.md` (process suggestions F-001 to F-007, several saying ADLC's gates ask too much).
- **Gaps it surfaced.** Life after the PR opens (CI to green), worker liveness (a worker stalled 40+ minutes while reported as running), stale state (a failed fetch silently left an old base), worktree location, parallel collisions, and Jira write preflight checks.

**Q1 - Divergence review (P8)**: A fresh-context reviewer checks the work against the spec and plan, at most 2 rounds, building on onestream-developer's `core-adlc-divergence-review`.
_Recommended_: Yes.
_Answer_: Yes, after an explanation.

**Q2 - Evidence before claims (P6, P8)**: Re-run checks on the merged branch, never trust a worker's "done", and require one passing test per acceptance criterion.
_Recommended_: Yes.
_Answer_: Yes, after an explanation.

**Q3 - RED review gate (P6)**: A RED review gate (failing tests reviewed against the acceptance criteria, then frozen) as a team extension on Matt's `tdd`, for the small-feature and build playbooks only.
_Recommended_: Yes.
_Answer_: Yes, after an explanation.

**Q4 - SLOW-THINGS entry shape (P4, P7)**: Use the SLOW-THINGS entry shape (observed cost, measured or suspected cause, named fix target, expected savings) for agent self-reports and the bottleneck report, seeded with Ben's 35 items.
_Recommended_: Yes.
_Answer_: Yes.

**Q5 - Early autonomy evidence (P3)**: Treat F-001, F-002, and F-006 as early autonomy evidence: one batched form per checkpoint, with recommended defaults.
_Recommended_: Yes.
_Answer_: Yes.

**Q6 - Worker liveness and stale state (P8)**: Put worker liveness and stale-state guards in the build playbook's worker brief.
_Recommended_: Yes.
_Answer_: Yes.

**Q7 - Session-start nudge (P3)**: Add a session-start nudge to start with `/kyber`.
_Recommended_: Yes.
_Answer_: Yes. Ben asked whether it prompts him each time: it doesn't. It's an agent-facing instruction at session start, not a prompt to Ben.

**Q8 - Drive PR to green (P9)**: Add an opt-in skill that drives a PR's CI to green, written fresh, CI-only on draft PRs, never merging.
_Recommended_: ~~Yes.~~ Changed 2026-12-14: leave it out for now, and add it only if feedback shows PR follow-up is a bottleneck.
_Answer_: Yes to the revised recommendation. Ben compared it to a babysit skill and worried about token cost; leave it out for now.

**Q9 - Left out for now**: Leave out the lint hook on worker finish, a chore playbook, agent-driven Jira status updates, and vendoring any HG file.
_Recommended_: Yes.
_Answer_: Yes. Ben noted the repos' linters already run on every commit, which supports skipping the hook.

Ben then asked how Q1 and Q2 fit into the vendored pstack playbooks.

**Q10 - Placement**: Divergence review is its own skill, inserted by the build playbook's team extension as a step right after the spec checkpoint (later the small-feature playbook can add it the same way). Evidence before claims is applied by the router: when it copies a playbook's steps into the todo list, it attaches the evidence requirement to every verify-tagged step, so there's one router change and no edits to 22 playbooks.
_Recommended_: Yes.
_Answer_: Yes.

## Settled decisions

1. **Primary user is Ben.** _(Superseded 2026-12-14 by [ADR-0006](../../../adr/0006-generic-base-with-team-and-personal-layers.md): Kyber is a generic base; team and personal content live in layers.)_ Kyber is designed for Ben first; teammates may install it later, but nothing is designed for them now. (R2 Q1)
2. **Core value is process with proof.** Kyber's value is a consistent process: the right playbook, its steps in the todo list, and evidence at the end that it worked. Adding more skills is not the goal. (R2 Q2)
3. **Day-one task types.** Bug fix, small feature or Jira ticket, code review, and writing the PR. Spec implementation, OneStream UI testing, and docs come later. _(Note 2026-12-14, per R5 Q7: OneStream UI verification now comes in early, as a proof step for changes that touch OneStream UI. Full UI-testing work as its own task type still comes later.)_ (R2 Q3)
4. **Autonomy starts at `moderate`.** _(Amended 2026-12-14 per R4 Q9; originally "stops at requirements and before the PR".)_ `moderate` stops for Ben at requirements, spec, and before the PR, and runs everything else. The default switches from `heavy` to `moderate` when the router lands. Autonomy is the last piece to solve and will be tuned over several iterations from Ben's feedback; `moderate` is a starting point, not a final answer. (R2 Q4, R4 Q9)
5. **Same behavior local and cloud.** Kyber runs in local Cursor and in Cursor cloud agents and behaves the same in both. (R2 Q5)
6. **Kyber is the single home.** _(Superseded 2026-12-14 by [ADR-0006](../../../adr/0006-generic-base-with-team-and-personal-layers.md): team skills stay in the team's repo as a layer, personal skills and extensions stay with the person.)_ Every workflow skill Ben uses lives in Kyber; pstack and the skill copies in ben-datasense-workflows go away. (R2 Q6)
7. **One-month success test.** Ben starts most tasks with `/kyber` and no longer re-explains his rules (draft PRs, Jira AIENG, branch names) to agents. (R2 Q7)
8. **Hard limits.** Kyber never merges PRs, never pushes to main, and never writes outside the repo (Jira, Teams, Confluence) without a checkpoint. (R2 Q8)
9. **Feedback follows shift left.** The point of feedback is to catch issues as early as possible, not in QA or production. Its scope is broad: missed ticket requirements, defects and where they were caught, slow processes, processes Ben dislikes, company infrastructure bottlenecks, clarity problems in what agents give back, and drift from pstack's core principles. It starts with explicit feedback; implicit signals (edited output, rejected checkpoints) come later. (R3 Q1)
10. **Teammate feedback is V2.** Saving teammates' feedback so they can share what's going wrong waits until Kyber is handed to the team. (R3 Q1)
11. **Capture points.** At the pre-PR checkpoint Kyber asks one short question about how the run went, and `/kyber feedback <note>` works at any time. Agents also self-document bottlenecks, long setup, and long-running steps, so Ben doesn't have to and can see the agents' own pain points. (R3 Q2)
12. **Feedback lives in the Kyber repo.** A `feedback/` folder holds one dated markdown file per entry, so local and cloud runs both reach it and fixes land in the same repo. (R3 Q3)
13. **Entry contents.** Each entry records task type, playbook and step, item versions, what happened, what Ben wanted, and severity. (R3 Q4)
14. **Changes come only through the retro.** Feedback never changes Kyber automatically. A `retro` playbook, run on demand or on a schedule, clusters open entries, proposes item changes as one PR with version bumps, and closes the entries it addresses; Ben approves. (R3 Q5)
15. **Autonomy loosens only on evidence.** A checkpoint Ben approves unchanged on several runs in a row becomes a candidate to loosen, and the retro proposes it. Check-in levels change only through that evidence. (R3 Q6)
16. **Feedback ships early.** Feedback capture ships right after the router works and before more playbooks are added, so everything later is tuned by it. (R3 Q7)
17. **Fixed feedback categories.** Entries use one fixed set: `requirement-miss`, `defect`, `slow`, `friction`, `bottleneck` (infrastructure outside Kyber), `clarity`, `principle-drift`. (R4 Q1)
18. **Shift-left measure.** `requirement-miss` and `defect` entries record the stage where the issue was caught (in-run, self-review, PR review, QA, production) and the earliest stage that could have caught it. The retro aims to move catches earlier. (R4 Q2)
19. **Agents self-report on judgment, not timers.** Agents write entries themselves (author: agent) for unusually long setup or steps, repeated retries or failures, and waits on infrastructure. There are no fixed time limits, because some work legitimately takes a long time; agents judge what counts as unusually long. (R4 Q3)
20. **Runs record step timing.** Every run records start and end times per step, so "slow" is measured rather than guessed. (R4 Q4)
21. **Agent entries never interrupt.** Agent-written entries never trigger a checkpoint; they queue for the retro, where Ben can dismiss them. (R4 Q5)
22. **Bottlenecks go to a report, not a fix.** The retro doesn't try to fix infrastructure bottlenecks inside Kyber; it rolls them into a running bottleneck report in the Kyber repo (frequency and time lost) that Ben can take to the company. (R4 Q6)
23. **One principles file.** Kyber keeps one short principles file, seeded from pstack's poteto-mode principles plus Ben's; `principle-drift` entries cite the principle broken. (R4 Q7)
24. **Team-ready entry format.** Every entry has an author field from day one, so teammates can add entries in V2 without changing the format. (R4 Q8)
25. **One check-in setting, sized by playbook.** Check-in levels set how often Kyber stops for Ben, not how big the problem is. There is one check-in setting; task size is handled by the playbook (a small bug fix playbook has fewer checkpoints than a feature playbook), and feedback will show whether the router should also scale check-ins by size. (R5 Q1)
26. **This grill is the source of truth.** This grill is the source of truth for Kyber's design and phase plan. If the original design doc turns up, it is merged into this one. (R5 Q2)
27. **Phase 1 lands first.** kyber PR #2 (Phase 1 CI gates) lands as-is before Phase 2 starts. (R5 Q3)
28. **Phase 2 vendors pstack verbatim.** Phase 2 vendors all 22 pstack playbooks and their skills verbatim at `69cc683` in one PR. Local changes go only through `local-addendum.md`. _(Note 2026-12-14: per decision 58, local changes are made through extension skills, not `local-addendum.md` files.)_ (R5 Q4)
29. **Brainstorm PR #38 is the recorded input.** ben-datasense-workflows PR #38 (the skills comparison brainstorm) is merged as the recorded input for Kyber. (R5 Q6)
30. **First-wave brainstorm picks.** `diagnosing-bugs`, `retro`/`correct`, and `os-test-ui` (as the proof step for changes that touch OneStream UI) go into the first wave. `interrogate`, the decision trail, and the findings severity gate wait until the day-one task types work. (R5 Q7)
31. **Upstream wins on overlap.** Wherever a personal or onestream-developer skill does the same job as a Matt Pocock or pstack skill, Kyber ships Matt's or pstack's version; a local version stays only where it adds something real. (R5 Q5 note, R6)
32. **`sk-jira-ticket` is deprecated.** Kyber uses onestream-developer's newer Jira operating model skill instead of Ben's fork. What replaces batch mode for `to-tickets` is still being checked. _(Note 2026-12-14: the Jira operating model skill is `core-jira-ticket`, and batch mode survives as an add-on skill; see decision 36.)_ (R6 Q3)
33. **No `ask-matt`, but a next-step helper.** `ask-matt` is not vendored. Kyber has a "what should I do next" helper skill instead; whether it's `ask-matt` or pstack `poteto-help` is open. (R6 Q6)
34. **`sk-b-understand` is deprecated.** Kyber uses pstack `teach` and `ketchup` for explanations instead. (R6 Q7)
35. **`sk-b-stack` is deprecated.** Kyber does not carry Ben's coding-preferences skill forward. Whether pstack `typescript-best-practices` can be relied on in its place depends on a comparison with synapse's linter rules and Best Practices Guide. (R6 Q7)
36. **Jira goes through `core-jira-ticket`.** Kyber uses onestream-developer's `core-jira-ticket` (the Jira operating model skill) once onestream-developer PR #62 lands and points it at the new Jira site. `sk-jira-ticket`'s batch mode survives as a small add-on skill that defers to `core-jira-ticket`. (R7 Q1)
37. **Docs use pstack's standard.** _(Note 2026-12-14: the addendum becomes a team extension skill on `technical-writing`, per decision 58.)_ Kyber uses pstack `technical-writing` plus `unslop`, with an addendum for onestream-developer's review format (numbered issues, one non-blocking review) and "people, not users". (R7 Q2)
38. **`core-design-patterns` only in team Python repos.** It's out of Kyber's defaults and loads only in team Python repos, where it's the house standard; it conflicts with Matt's and pstack's design principles elsewhere. (R7 Q3)
39. **`architect` is the default design step.** pstack `architect` is the default; the DesignFlow pair is an opt-in skill that no playbook calls by default. (R7 Q4)
40. **`kyber-help` is the next-step helper.** It's built on pstack `poteto-help`, plus `ask-matt`'s flow map, a repo-state check (spec, tickets, frontier), and `ketchup`'s waiting-on-you list, and it respects Kyber's config. (R7 Q5)
41. **Matt's `tdd`.** Kyber ships Matt's `tdd` under the shared name. (R7 Q6)
42. **One personal rules addendum.** Ben's personal rules go in one addendum that every playbook loads. _(Superseded 2026-12-14 by decision 53: personal preferences are per person and per skill, not one file every playbook loads.)_ (R7 Q8)
43. **Repo rules live in the repo.** pstack `typescript-best-practices` is deprecated or disabled in Kyber. Language and repo rules belong in each repo, enforced by lint or by `AGENTS.md` and `.cursor` rules; a gap gets a new lint rule or rules-file change there, not a Kyber skill. (R7 Q9)
44. **Synapse is left alone for now.** _(Amended 2026-12-14 per R9 Q4; originally "Ben wants synapse to ban `as` everywhere, with no comment exception, and keep its test-cast ban.")_ There is no synapse PR for an `as` ban for now. Any synapse rule change is outside Kyber's work. (R7 Q9, R9 Q4)
45. **Repo standards first, personal styles where allowed.** Kyber ships no language or style skills; each repo's lint and rules files are the source of truth, and a gap is fixed in that repo. Ben can still keep personal coding styles (for example, strict typing in Python), but before applying one the agent checks the repo's rules to confirm the repo allows it. _(Note 2026-12-14: the Python example was the keyword-only `*` marker, which doesn't switch off type checking; Ben currently has no personal styles, see decision 49.)_ (R8 Q3)
46. **Runs record usage.** Every Kyber run records which playbook and skills it used, in the same run record as step timing. It costs one short line per run and no extra model calls. (R8 Q5)
47. **Usage is operational data in the Kyber repo.** Usage records go to append-only monthly files in a usage folder next to `feedback/` in the Kyber repo, so local and cloud runs both reach them. They are not worklog docs. (R8 Q5, R8 Q6)
48. **The retro only tags unused skills.** The retro adds a deprecated tag to skills it flags as unused. Nothing is switched off or deleted automatically; Ben decides whether to delete a skill. (R8 Q8)
49. **`sk-b-stack` is emptied, leftovers dropped.** The 18 rules found only in `sk-b-stack` are dropped. Ben is emptying `sk-b-stack` now (a separate ben-datasense-workflows PR): he has no current personal styles, expects the repos to cover them, and will add styles back as he goes. (R9 Q3)
50. **Usage blind spot accepted.** Usage counts only `/kyber` runs; skills Cursor loads on its own outside `/kyber` aren't seen, and that's accepted for now. (R9 Q5)
51. **Branch names by environment.** Branches are `bdegrieck/{TICKET}_{slug}` locally and `cursor/{TICKET}_{slug}` in the cloud, where cloud agents enforce the `cursor/` prefix. The rule comes from Ben's personal preferences, not from a playbook; where it lives depends on round 10. (R9 Q6)
52. **One build playbook.** _(Note 2026-12-14: "addenda" here means team extension skills, per decision 58.)_ `implement-spec` is the base, with its upstream text untouched. Through addenda it takes from pstack an independent verification step after the fix pass (`os-test-ui` or the repo's `verify-*` skill), a decision trail next to the ledger, and a PR-shape choice: integration, stacked, or one draft PR per independent ticket (which covers `autopilot-stack`'s job). `autopilot-stack` and `autopilot-full` stay vendored but go in `disabled.playbooks`. Ready PRs and owner force-push stay out. (R9 Q8, resolving R8 Q1 and Q2)
53. **Personal preferences are per person and per skill.** _(Note 2026-12-14: they are extension skills under `extensions/<person>/<base-skill>/`, not override files, per decisions 57 and 59.)_ Each person's preferences live in their own folder, one file per skill (for example `overrides/bdegrieck/pr.md`), so teammates get their own folder in V2. This replaces decision 42's single personal rules addendum and the idea of naming personal skills after a person's initial. Whether the files are overrides or extension skills, and the exact layout, are re-asked in round 11 (Q1, Q3). (R10 Q2)
54. **Feedback fills personal preferences.** When a feedback entry states a preference, the retro proposes which skill it belongs to, and Ben approves. (R10 Q3)
55. **Cross-cutting preferences live once.** A preference several skills use (for example branch naming) lives once, with the skill that owns that behavior; other skills call that skill rather than copying the rule. (R10 Q4)
56. **Repo first for preferences.** Before applying a personal preference, the agent checks the repo's rules. The repo wins, and the agent says so. (R10 Q5)
57. **Personal preferences are extension skills.** Personal preferences live in extension skills built the way `grill-with-docs` extends `grilling`: each names its base skill, tells the agent to use it, and adds rules that take precedence. The base text is never touched. (R11 Q1, resolving R10 Q1)
58. **Extension skills are the one customization mechanism.** Team-level customizations (for example the `pr` validator and draft rule, the `implement-spec` adapters, the onestream-developer doc review format) are extension skills too, so Kyber has a single way to customize a vendored skill. This replaces `local-addendum.md` files and override files. (R11 Q2)
59. **Extension layout.** Extensions live at `extensions/<owner>/<base-skill>/SKILL.md`, where owner is `kyber` for team-level extensions and a person's handle (`bdegrieck`) for personal ones. This replaces round 10 Q2's `overrides/` layout. (R11 Q3)
60. **The router picks extensions.** Extensions don't auto-trigger on their own. The base skill keeps its trigger; when it fires, the router swaps in the matching extension (personal over team over base), so two skills never load for one job. (R11 Q4)
61. **Phase plan P0 to P10.** (R12 Q1)
    - **P0** scaffold (done, PR #1).
    - **P1** CI gates (PR #2).
    - **P2** vendor pstack verbatim at `69cc683`; defaults disable `autopilot-stack`, `autopilot-full`, and `typescript-best-practices`.
    - **P3** router: `/kyber` front door on poteto-mode, config merge with `~/.kyber`, `disabled.*`, check-ins defaulting to `moderate`, extension resolution (personal over team over base), model roles.
    - **P4** run record and feedback capture: step timing, usage lines, feedback entries from Ben and from agents, the `feedback/` and `usage/` folders.
    - **P5** vendor Matt's skills at `26fa27a` plus the team extensions (`pr`, worklog/ADR for `domain-modeling` and `grill-with-docs`, `to-spec`, `to-tickets`).
    - **P6** day-one playbooks with proof (bug fix with `diagnosing-bugs`, small feature or ticket, code review, PR), `os-test-ui` as the OneStream UI proof step, Jira via `core-jira-ticket` plus the batch add-on.
    - **P7** retro playbook: clusters feedback into one PR, the bottleneck report, usage deprecation tags, the principles file.
    - **P8** build playbook: `implement-spec` base plus extensions (independent verify step, decision trail, PR shapes).
    - **P9** `kyber-help`, the doc-writing extension on `technical-writing`, DesignFlow opt-in, `core-design-patterns` for Python only, and Ben's keepers (`os-react-rollover`, `os-guide-triage`, `fix-xperiflow`, `sync-repos`).
    - **P10** cutover: uninstall pstack, dedupe ben-datasense-workflows (deprecated tags), tag 1.0.0.
62. **Phase parallelism.** P2 and P5 (vendoring only) can run in parallel. P3 waits for P2, and P4 waits for P3. After P4, P6 to P9 can run in parallel. P10 comes last. (R12 Q2)
63. **One draft PR per phase.** Each phase is one PR with its version bump and CHANGELOG lines, opened as a draft that Ben merges. (R12 Q3)
64. **Phase exit proof.** Every phase passes the CI gates. From P6 on, a phase also needs one real `/kyber` run on an actual synapse or xperiflow ticket, with its run record and feedback entry attached to the PR. (R12 Q4)
65. **The router owns branch naming.** The router creates every run's branch, so the branch-naming rule (decision 51) lives in the router's extension, `extensions/bdegrieck/kyber-router`. (R12 Q5)
66. **Bottleneck entries use the SLOW-THINGS shape.** Agent self-reports and the bottleneck report record observed cost (measured, or marked unmeasured), whether the cause is measured or suspected, a named fix target, and expected savings; repeats fold into the existing entry. Ben's 35 SLOW-THINGS items seed the report. (P4, P7; R13 Q4)
67. **Batched checkpoints.** Ben's F-001, F-002, and F-006 are the first autonomy evidence: each checkpoint shows one batched form with recommended defaults applied and listed. This changes how a checkpoint looks, not the check-in level. (P3; R13 Q5)
68. **Build workers carry liveness and stale-state guards.** The build playbook's worker brief includes a heartbeat (silence counts as failure), verifies path, branch, and HEAD before acting, retries a failed fetch, and reports the base SHA in every result. (P8; R13 Q6)
69. **Session-start nudge.** An agent-facing instruction at session start tells the agent to start with `/kyber`. It doesn't prompt Ben. (P3; R13 Q7)
70. **Left out for now.** No lint hook on worker finish (the repos' linters already run on every commit), no chore playbook, no agent-driven Jira status updates, and no HG ADLC files vendored or copied (it has no license). (R13 Q9)
71. **Divergence review in the build playbook.** A fresh-context reviewer checks the work against the spec and plan, at most 2 rounds, building on onestream-developer's `core-adlc-divergence-review`. (P8; R13 Q1)
72. **Evidence before claims.** Proof steps re-run checks on the merged branch, never trust a worker's "done", and require one passing test per acceptance criterion. (P6, P8; R13 Q2)
73. **RED review gate on `tdd`.** Failing tests are reviewed against the acceptance criteria and then frozen, as a team extension on Matt's `tdd`, for the small-feature and build playbooks only (not bug fixes). (P6; R13 Q3)
74. **No PR babysitter for now.** Kyber doesn't ship a drive-PR-to-green skill; it's added only if feedback shows PR follow-up is a bottleneck. (R13 Q8)
75. **Placement of divergence review and evidence before claims.** Divergence review is its own skill, inserted by the build playbook's team extension as a step right after the spec checkpoint; the small-feature playbook can add it the same way later. Evidence before claims is applied by the router: when it copies a playbook's steps into the todo list, it attaches the evidence requirement to every verify-tagged step. That's one router change and no edits to the 22 vendored playbooks. (P3, P8; R13 Q10)


## ADRs

Ben confirmed a shared understanding on 2026-12-14 and picked five of seven candidates. Drafted with status **Proposed**:

| Candidate | ADR | Decisions |
|-----------|-----|-----------|
| (A) Extension skills as the only customization mechanism | [ADR-0001](../../../adr/0001-extension-skills-only-customization.md) | 57 to 60 |
| (B) Vendor upstream verbatim with provenance pins | [ADR-0002](../../../adr/0002-vendor-upstream-verbatim-with-pins.md) | 28, 61 |
| (C) Feedback and usage records stored in the Kyber repo | [ADR-0003](../../../adr/0003-feedback-and-usage-in-kyber-repo.md) | 12, 47 |
| (D) Repo rules first, no language or style skills in Kyber | [ADR-0004](../../../adr/0004-repo-rules-first.md) | 43, 45, 56 |
| (F) One build playbook based on `implement-spec` | [ADR-0005](../../../adr/0005-one-build-playbook-on-implement-spec.md) | 52 |

Not promoted: (E) autonomy loosens only on feedback evidence, and (G) Kyber as the single home with pstack uninstalled at cutover. The worklog entries are enough for those.

## Open

- None. The session is complete.
