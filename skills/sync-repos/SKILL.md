---
name: sync-repos
description: Pull the latest default branch (dev or main) for every git repo under a root folder, on Benjamin's machine (C:\dev\repos) or in a Cursor Cloud VM (/agent/repos). Only fast-forwards clean repos that are already on their default branch; skips and reports everything else. Never clones. Use only when the user asks to sync, update, or pull their repos.
disable-model-invocation: true # pragma: allowlist secret
metadata:
  kyber-version: "1"
  origin: personal
---

# Sync repos

Brings every repo you are working in up to the latest `dev` or `main`, then tells you what happened per repo. One script does the work: `scripts/sync_repos.py` (next to this file, Python 3, no installs).

## Run it

Find the script's folder (this skill's `scripts/`), then run it. It picks the root folder itself:

| Where | Root it uses |
| --- | --- |
| Your machine | `C:\dev\repos` |
| Cursor Cloud VM | `/agent/repos` (only repos already cloned there; it never clones) |

```
python .cursor/skills/sync-repos/scripts/sync_repos.py
```

Use the full path to the script if you are not in this repo. On Windows use `python` or `py`.

Useful options:

- `--dry-run` shows what would change and changes nothing. Running with no options updates the repos that are safe to update.
- `--only synapse,xperiflow` syncs just those repos (folder names, or paths under the root such as `ai-shared/onestream-python`).
- `--root PATH` (or the `SYNC_REPOS_ROOT` environment variable) uses a different root folder.
- `--no-gh` skips the GitHub CLI and reads the default branch from git.

## What it does to each repo

1. Fetches from `origin`. Every repo is fetched, even ones it will skip.
2. Finds the default branch: `gh repo view --json defaultBranchRef` if `gh` works (it also uses `GH_TOKEN` or `GITHUB_TOKEN` from the environment), otherwise git's `origin/HEAD`. The report says which was used. Tokens are never printed.
3. Fast-forwards (`git merge --ff-only`) only when all of these hold: the repo is on its default branch, tracked files have no uncommitted changes, and it has no local commits that are not pushed.
4. Otherwise it skips the repo and says why: on another branch, uncommitted changes, local commits not pushed, or diverged from `origin`. It never stashes, resets, rebases, switches branches or pushes. Untracked files do not block a pull.

A failure in one repo (for example a fetch or auth error) is reported as an error and the run continues.

Worktrees and submodules are ignored in v1. The report only notes that a repo has them. Dependencies are not installed; the report may add a small note when a lockfile changed.

## The report

Show Benjamin the table the script prints: one row per repo with the branch and a result of `updated`, `already current`, `skipped` (with the reason), or `error`. Then add one or two sentences for anything under "Needs your attention", for example "xperiflow has uncommitted changes, commit or stash them and run it again". Do not fix skipped repos yourself unless asked.

## Optional `repos.md` in the root

Put a `repos.md` in the root folder (for example `C:\dev\repos\repos.md`) to describe your repos. It doubles as a repo overview for agents, and the script reads the table. Everything is optional: repos not listed are still synced, and listed repos that are not present are only mentioned in the report.

```md
# Repos

| Repo | Description | Branch | Sync |
| --- | --- | --- | --- |
| xperiflow | Python backend: forecasting engine and API | | |
| synapse | React/TypeScript frontend for OneStream | | |
| ai-shared/onestream-python | Shared Python packages | | |
| old-experiment | Scratch repo, leave alone | | skip |
| some-long-lived-branch-repo | Tracks a release branch | release/2 | |
```

- **Repo**: the folder name, or its path under the root.
- **Branch**: only set it to override the default branch the script finds. Leave it empty normally.
- **Sync**: `skip` leaves the repo out.

## Notes

- Authentication for `git fetch` is whatever git already has on that machine. The script never logs in or asks for tokens. If a token lives in a `.env` file, load it into the environment first; the script does not read `.env` files.
- Tests: `python .cursor/skills/sync-repos/scripts/test_sync_repos.py` (throwaway repos, no network).
