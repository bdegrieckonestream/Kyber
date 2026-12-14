---
name: to-spec
description: "Kyber team extension of the to-spec skill: the spec is a file in the session's docs/worklog folder, never an issue-tracker item, and gets no triage label. The router loads it in place of to-spec; it never triggers on its own."
metadata:
  kyber-version: "1"
  origin: personal
  extends: to-spec
---

Use the `to-spec` skill ([skills/to-spec/SKILL.md](../../../skills/to-spec/SKILL.md)) unchanged: explore, sketch the seams and check them with the user, and write the spec from its template. Then apply the rules below. Where they differ from `to-spec`, these rules take precedence. Before applying them, check the repo's own rules (`AGENTS.md`, `.cursor/rules`, a `docs/agents/issue-tracker.md`); where the repo says otherwise, the repo wins, and say so.

## Where the spec goes

A spec is a repo file. Specs never go to Jira or any other issue tracker, so `to-spec` needs no configured tracker: skip its "tell the user to run `/setup-matt-pocock-skills`" line.

Where `to-spec` step 3 says "publish it to the project issue tracker":

1. Use the current worklog session folder if there is one (for example the one a grill already started). Otherwise create `docs/worklog/<YYYY-MM-DD>-<topic>/` with its `index.md`, as the Kyber team extension of `domain-modeling` describes ([extensions/kyber/domain-modeling](../domain-modeling/SKILL.md)).
2. Write the spec to `designs/XXXX-spec-<title>.md` in that folder, where `XXXX` is one more than the highest number in `designs/` (start at `0001`). Use the `to-spec` template as the body. Add a row to the `index.md` Artifacts table with type `Spec`.
3. Commit and push it, so tickets can link to it. Say in the reply if you couldn't.
4. Skip "apply the `ready-for-agent` triage label": a spec file carries no label. Agent readiness is decided per ticket by `to-tickets`.
