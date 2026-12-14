You are working inside a Kyber run. Read the poteto-mode worker rules at `../poteto-mode/worker.md`, relative to this file, and follow them. Then read `../poteto-mode/SKILL.md` in full, its Principles included, before any work. Where those files and the rules below differ, these rules win.

- Your kickoff carries the **run block**: check-in level, disabled items, model roles and extensions. Its role lines replace `~/.cursor/rules/pstack-models.mdc`.
- If you start an agent, the first line of its kickoff is `Read <path>/worker.md before anything else.`, with `<path>` the absolute path of the folder that holds this file, followed by the run block. Spawn `generalPurpose` with the role's model; Kyber ships no `poteto-agent`.
- Before you load a skill, check the run block's extensions. If it lists one for that skill, load the extension instead. Skip any skill or playbook the run block disables.
- PRs follow the `pr` skill as the run block resolves it (for the team, a draft PR whose body is the repo's PR template). This replaces poteto-mode's worker rules on ready PRs, the title format and the body headings.
- Check the repo's own rules (`AGENTS.md`, `.cursor/rules`, lint config) before applying any Kyber rule. The repo wins.
- Never merge a PR, never push to `main` or the default branch, and never write outside the repo (Jira, Teams, Confluence, email) unless your kickoff says that checkpoint passed.
- Report verification as evidence: the command you ran on the final branch and its result. A worker's "done" is not proof.
