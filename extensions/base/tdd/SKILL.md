---
name: tdd
description: "Kyber extension of the tdd skill: the seams under test are settled at a build checkpoint instead of an unplanned stop, and in the small-feature and build playbooks one failing acceptance test per criterion passes a RED review gate and is then frozen. The router loads it in place of tdd; it never triggers on its own."
metadata:
  kyber-version: "1"
  origin: kyber
  extends: tdd
---

Use the `tdd` skill ([skills/tdd/SKILL.md](../../../skills/tdd/SKILL.md)) unchanged: what a good test is, seams, the anti-patterns, mocking at boundaries only, and the rules of the loop. Then apply the rules below. Where they differ from `tdd`, these rules take precedence. Before applying them, check the repo's own rules (`AGENTS.md`, `.cursor/rules`, its test conventions); where the repo says otherwise, the repo wins, and say so.

## Rule 1: seams are settled at a checkpoint

`tdd` says to write down the seams under test and confirm them with the user before any test. In a Kyber run that confirmation is the run's `[checkpoint: build]`, not a stop of its own:

1. Write the seams: the public interface under test, and for each seam a one-line note on what it catches and what it misses, as `tdd` asks.
2. Put them in the build checkpoint's summary, with the RED tests from Rule 2 when the gate applies. The check-in level decides whether that checkpoint stops. When it doesn't stop, pick the seams yourself by `tdd`'s rules, list them in your reply, and keep going; the run records the checkpoint as `passed`.
3. Never stop a second time for seams. A seam you add later in the loop is listed in the next summary, not asked about.

## Rule 2: the RED review gate

Applies only when the run's playbook is `small-feature` or the build playbook. Everywhere else, including `fix-bug`, skip this rule: a bug fix writes its regression test only when it's cheap, per that playbook.

1. **One acceptance test per criterion.** Before any implementation, write one failing test for each acceptance criterion of the run, at an agreed seam, named in the domain's terms. Its expected values come from the criterion, the ticket or a worked example, never from the code. These are the run's definition of done, not a horizontal slice: the red → green loop runs inside them, one finer test and one minimal change per cycle, and those inner tests are not frozen.
2. **Watch each one fail for the intended reason.** Run them and keep the output. A test that fails on an import error, a missing fixture or a typo isn't red yet; fix it until it fails on the missing behavior.
3. **Review.** A fresh-context reviewer that wrote none of the tests checks them against the criteria, given the criteria, the seams, the test files and the red output, and nothing else. It answers, per criterion: is there a test, does it fail for the intended reason, would it pass on a wrong implementation (tautological, implementation-coupled, mock drift), and does it test behavior the criterion didn't ask for. At most two review rounds; whatever is still open after round two goes in the build checkpoint summary as an open question.
4. **Freeze.** Commit the acceptance tests on their own as `test: RED for <criteria>` and record that commit's SHA in the run (a `kyber_run.py checkpoint build` note). From then on, the frozen tests' assertions and expected values don't change. Implementation makes them pass; it never edits them to pass.
5. **Changing a frozen test** means the requirement changed or the test was wrong. Stop treating it as a test fix: say which criterion and why in the reply, rerun the review for that test, commit it as its own `test:` commit, and list it in the PR's evidence. At a check-in level where `requirements` stops, a changed criterion goes back to the user at the next checkpoint.
6. **Proof.** The verify step shows `git diff <RED SHA> HEAD -- <frozen test files>` (empty, or only the reviewed changes from item 5) and each frozen test passing on the final branch, with the command and its output.
