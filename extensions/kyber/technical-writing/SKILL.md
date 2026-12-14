---
name: technical-writing
description: "Kyber team extension of the technical-writing skill: onestream-developer's docs standards on top of pstack's. People, not users; where each doc goes in docs/; README and CONTRIBUTING shape; and the doc review procedure (numbered issues, one non-blocking PR review). The router loads it in place of technical-writing; it never triggers on its own."
metadata:
  kyber-version: "1"
  origin: kyber
  extends: technical-writing
---

Use the `technical-writing` skill ([skills/technical-writing/SKILL.md](../../../skills/technical-writing/SKILL.md)) unchanged, with `unslop` on every doc it touches. Then apply the rules below. Where they differ from `technical-writing`, these rules take precedence. Before applying them, check the repo's own rules (`AGENTS.md`, `.cursor/rules`, `CONTRIBUTING.md`, `docs/contributing/`); where the repo says otherwise, the repo wins, and say so.

These rules carry onestream-developer's `core-docs-write`, `core-docs-review` and `core-docs-structure` (at `b4c5cc9`). Kyber doesn't ship those three skills. Where they conflict with `technical-writing` on tone, `technical-writing` wins: plain, literal sentences, not a chatty voice. Their Metabase and `yarn prettier` leftovers don't apply. Run the repo's own formatter if it has one.

## Words

- Write "people" or "companies", not "users", wherever it reads naturally. Keep "user" for a role in the product (a OneStream user, a user ID) and for code.
- American spelling.
- Don't tell the reader something is cool or powerful. Show what it does.
- Don't put a number in a doc that will go stale (a count, a version, a date) unless the doc says how to regenerate it.

## Where docs go

The team layout for a repo or package `docs/` folder. Each section holds one Diátaxis mode, so pick the mode first and the folder follows.

| Folder | Mode | Holds |
| --- | --- | --- |
| `getting-started/` | Tutorial | Installation, quickstart, prerequisites |
| `guides/` | How-to | Task guides, configuration reference |
| `concepts/` | Explanation | Architecture and design principles; may have subfolders |
| `api/` | Reference | Generated from code. Don't hand-edit it |
| `examples/` | Tutorial or reference | Runnable code samples |
| `adr/` | Decision record | See the Kyber team extension of `domain-modeling` |
| `contributing/` | Repo rules | Protected; see below |
| `assets/` | None | Images and diagrams |
| `worklog/` | Working notes | See the Kyber team extension of `domain-modeling` |

- `README.md`, `CONTRIBUTING.md`, `LICENSE` and `CHANGELOG.md` live at the repo or package root, not in `docs/`.
- Folder and file names are lowercase with hyphens. ADRs take a four-digit prefix.
- Add a `.gitkeep` only to an empty folder that must exist.
- Worklog layout, ADR format, and the rule that stable docs and the README never link into `docs/worklog/` live in the Kyber team extension of `domain-modeling` ([extensions/kyber/domain-modeling](../domain-modeling/SKILL.md)). Follow them there; don't restate them.

**`docs/contributing/` is protected.** Follow every rule in it when you write code, docs or PRs in that repo. Don't edit a file in it unless Ben asks for that edit.

## README and CONTRIBUTING

- **README sections, in order:** a one-line description under the title, Features, Installation, Quick Start, Usage, then API Reference, Configuration and Troubleshooting where they apply, Contributing (a pointer to `CONTRIBUTING.md`), and References. References links into stable `docs/` pages, one line each.
- **CONTRIBUTING is hub and spoke.** The root `CONTRIBUTING.md` orients the reader and links to detail in `docs/contributing/`.
- **In a monorepo, a package's contributing docs hold only the difference.** They open with a pointer to the root guide, inherit every root rule, and never weaken one. Before you write one, read the root `CONTRIBUTING.md` and the root `docs/contributing/`, then write only what the package adds.

## Reviewing docs

When the task is to review docs (a doc diff, a PR with Markdown changes, or a file), review against `technical-writing`, `unslop` and the rules above, in this order:

1. Read the change once for intent.
2. List every issue that makes a real difference to the reader. Drop the ones that don't.
3. Number them from 1 with no gaps. Each one starts with `**Issue N: <short title>**`, then the line, what's wrong, and the fix.

**Local review:** reply with the numbered list under `## Issues`. Nothing else.

**PR review:** when Ben asks for the review on the PR itself, post one review with one inline comment per issue, each body starting `**Issue N: <short title>**`. Submit it as `COMMENT`, never `REQUEST_CHANGES`, with no summary body. Use whatever GitHub tooling the session has (the GitHub MCP's pending-review tools, or `gh api`). A review is a write outside the repo, so show the numbered list first and post only after Ben confirms it. With no one to confirm, reply with the local list instead.
