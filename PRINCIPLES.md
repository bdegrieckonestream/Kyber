# Principles

Kyber's principles, one line each. A `principle-drift` feedback entry cites the one a run broke by its name here (`principle: shift-left`), and CI refuses a name that isn't listed. The retro groups drift by principle; a principle broken twice gets a structural fix (a check, a script, a playbook step), not more text.

Changes to this file come through the retro, like any other change to Kyber.

## Kyber's

How Kyber itself works, from the phase-plan grill's settled decisions (`docs/worklog/2026-12-11-kyber-phase-plan/`).

- `shift-left`: Catch an issue at the earliest point in a run that could have caught it, not in PR review, QA or production. (Decisions 9, 18)
- `process-with-proof`: Every run follows its playbook's steps and ends with evidence that the result works; more skills is not the goal. (Decision 2)
- `evidence-before-claims`: Re-run checks on the final branch, never accept a worker's "done", and show one passing test or live check per acceptance criterion. (Decision 72)
- `hard-limits`: Never merge a PR, never push to the default branch, and stop at a checkpoint before any write outside the repo, at every check-in level. (Decision 8)
- `autonomy-on-evidence`: Check-ins loosen only when checkpoint outcomes show the user approving a stop unchanged run after run. (Decision 15)
- `batched-checkpoints`: A stop is one form with every open question and its recommended answer first; never stop twice for one checkpoint. (Decision 67)
- `repo-rules-first`: The repo's lint and rules files win over Kyber and over personal preferences; say so when they do. (Decisions 43, 45, 56)
- `extend-dont-edit`: Vendored text stays verbatim; customize through extension skills, and switch items off through config rather than deleting them. (Decisions 57, 58; ADR-0001, ADR-0002)
- `changes-through-the-retro`: Feedback never changes Kyber by itself; the retro proposes one PR, a person approves it, and only a person deletes a skill. (Decisions 14, 48)

## From poteto-mode

pstack's principles, from `skills/poteto-mode/SKILL.md`. Each has a leaf skill, `principle-<name>`, to read in full before applying it.

- `laziness-protocol`: Bias to deletion and the smallest change that solves the problem.
- `foundational-thinking`: Settle core types, data structures and what concurrent actors share before writing logic.
- `redesign-from-first-principles`: Integrate a new requirement as if it had been in the design from day one.
- `attack-the-premise`: When two fixes sharing one premise fail, test the premise before writing another fix.
- `subtract-before-you-add`: Remove dead weight first, then build on the simpler base.
- `minimize-reader-load`: Count layers and hidden state; collapse one-caller wrappers and shrink mutable scope.
- `outcome-oriented-execution`: Converge on the target architecture; don't preserve throwaway compatibility states.
- `experience-first`: Choose user delight over implementation convenience.
- `exhaust-the-design-space`: For a decision with no precedent, build two or three competing prototypes before committing.
- `build-the-lever`: Build the tool that does or proves the work; it's the artifact a reviewer reruns.
- `model-the-domain`: Encode the domain in a structure instead of scattered conditionals.
- `boundary-discipline`: Guard at system boundaries, trust internal types, keep business logic pure.
- `type-system-discipline`: Make illegal states unrepresentable and parse external data at boundaries.
- `make-operations-idempotent`: Commands and lifecycle steps converge to the same end state amid crashes and retries.
- `migrate-callers-then-delete-legacy-apis`: Migrate every caller and delete the old API in one wave.
- `separate-before-serializing-shared-state`: Eliminate sharing between concurrent actors before coordinating writes.
- `prove-it-works`: Verify against the real artifact, not a proxy or "it compiles".
- `fix-root-causes`: Trace each symptom to the first place the system went wrong and fix it there.
- `sequence-verifiable-units`: Break work into small units that each end in a check, and verify each before the next.
- `test-behavior-not-implementation`: Assert what the code's users can observe.
- `explain-the-number`: Find what limits a measured number, and rule out that it measured the wrong thing, before acting on it.
- `guard-the-context-window`: Route bulk to subagents and keep summaries in the main thread.
- `never-block-on-the-human`: On reversible work, proceed and present the result instead of asking.
- `encode-lessons-in-structure`: When an instruction repeats, encode it as a lint, flag, check or script.
