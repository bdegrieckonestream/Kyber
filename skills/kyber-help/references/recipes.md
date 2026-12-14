# Prompts worth copying

Swap in the real goal, paths, ticket keys and done checks. Informal wording works. Each prompt states the goal and how to tell it's done; the playbook supplies the steps.

## Start

- Bug: `/kyber <symptom>. repro first, then fix and verify on the same surface.`
- Ticket: `/kyber AIENG-1234. done means every acceptance criterion has a passing test.`
- Small feature: `/kyber add <behavior>. <current output> stays the same. verify both.`
- Refactor: `/kyber move <code> into one module, zero behavior change. record the current output first and prove it's unchanged after.`
- Question, no code change: `/kyber investigate why <symptom>. give me what we know and your best hypotheses. don't change any code yet.`

## Idea to tickets

- `/grill-with-docs <the idea, in a few sentences>`
- `/to-spec` once the grill has settled the open questions.
- `/to-tickets <spec path>` once the spec is committed and pushed.

## Build

- One ticket: `/kyber implement AIENG-1234 from <spec path>.`
- The whole graph: `/kyber build <spec path>. one integration branch, draft PR at the end.`
- Settle a design first: `/kyber we need <feature>. /architect it first, and answer open questions with prototypes. let me review before building.`

## Review and ship

- `/code-review the branch against <spec path>.`
- `/interrogate the whole branch, skeptically. no nitpicks unless it's a real bug or regression.`
- `/kyber open the pr.`
- `/kyber check on pr <number>. anything outstanding?`

## Away and back

- `/kyber take over this branch. read the decision log, find what's done, and continue. don't redo finished work.`
- `/ketchup` catches you up on this chat and lists every call waiting on you.
- `/kyber feedback <what went wrong, or right>`

## Opt-in

- `/core-designflow-structure start a designflow for <new product or subsystem>.`
- `/core-designflow-juval-lowy-critic review designflows/<name>/<step file>.`
