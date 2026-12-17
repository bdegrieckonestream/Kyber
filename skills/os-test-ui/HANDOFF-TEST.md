# Try os-test-ui on a PR (handoff test)

For a teammate trying the skill for the first time, possibly with no Synapse checkout and no PR of their own. Goal: one complete run on one Synapse PR, and every hiccup written down in [feedback.md](feedback.md). A run that hits problems is still a useful test, as long as the problems are recorded.

Expect about half a day the first time: setup (30 to 60 minutes if Node, Python, and Synapse are new to the machine), then a run of 45 to 90 minutes, mostly unattended.

## 1. Set up the machine

Follow [SETUP.md](SETUP.md) until this prints `Ready for os-test-ui.`:

```powershell
& <skill folder>\scripts\check_setup.ps1   # the folder holding SKILL.md, for example <Kyber-OneStream>\skills\os-test-ui
```

If you did not have Synapse before, SETUP.md's [Synapse](SETUP.md#synapse) section takes you from no checkout to a checkout the skill can use. You never need to switch its branch or write code in it.

## 2. Pick a PR

Use your own open Synapse PR if it changes UI. Otherwise pick an open one that:

- is **open**, and its branch still exists (a merged PR's branch is usually deleted, and the skill cannot fetch it);
- changes runtime UI code under `src/features/` or `src/app/(ui)/` (not docs, tests, CI, or an SDK sync, for which the skill says "no UI run needed");
- has **about 30 changed files or fewer** (a first run should be small; a large PR needs several run folders);
- touches a screen your local engine has data for (for Forecast pages, a project with a completed build).

List candidates:

```powershell
gh pr list --repo DataSenseSoftware/synapse --state open --limit 20 --json number,title,author,changedFiles,isDraft `
  --jq '.[] | select(.changedFiles <= 30) | "\(.number)  files=\(.changedFiles)  draft=\(.isDraft)  \(.author.login)  \(.title)"'
```

Do not post anything to someone else's PR during a handoff test. The skill only posts when asked, so just do not ask.

## 3. Start the run

Open the Synapse checkout you will test from in Cursor (Kyber and the OneStream layer installed, see [SETUP.md](SETUP.md#the-skill)), start a new Agent chat, and paste:

```text
Run the os-test-ui skill on Synapse PR #<N>. This is a handoff test of the skill: read the skill's SETUP.md first and run scripts/check_setup.ps1. Do not post anything to GitHub. At the end, add every hiccup from this run to the skill's feedback.md as the skill says, and link me the report.
```

While it runs:

- **Questions come as a file link.** When the agent needs you (an approval, an expired npm token, a choice between two readings of the PR), it writes the question to `questions.md` in the run folder and links it. Answer in the chat.
- **`E401` during `npm ci`:** run `npm run npmauth` in your Synapse checkout and tell the agent to continue. The token lasts about an hour.
- **Leave it alone otherwise.** Keep Cursor open; do not stop processes it started. If something looks stuck for more than 15 minutes, ask the agent what it is waiting on, and record the answer as feedback.

## 4. What you get back

Under `%LOCALAPPDATA%\os-test-ui\harness\runs\synapse-pr<N>-<timestamp>\`:

| File | What |
| --- | --- |
| `report.md` | Verdict line, one row per claim (pass, needs-human, fail, ...), the coverage table of what the diff adds, and findings. Start here |
| `evidence\` | Screenshots and `clips\*.webm` videos of each claim; open a few and check they show what the claim says |
| `plan.json`, `states.md` | What the agent decided to test and which project or mock state each claim used |
| `questions.md` | Every question the run asked you |

## 5. Send feedback

1. Read the rows the agent added to [feedback.md](feedback.md). Add anything it missed: setup steps that were wrong or missing in SETUP.md, things you had to figure out yourself, verdicts you disagree with, what was confusing in `report.md`. A smooth run gets one row saying so.
2. Commit `feedback.md` on a branch (`<you>/os-test-ui-feedback`) and open a PR to `bdegrieckonestream/Kyber-OneStream`, or send the rows to Ben. Include the PR number you tested and the `report.md` verdict line. Do not attach Playwright traces from the run folder: they hold your session cookie.

## 6. Clean up

Ask the agent to list and remove the run's worktrees, or do it yourself:

```powershell
git -C C:\dev\repos\ai-xperiflow\synapse worktree list
git -C C:\dev\repos\ai-xperiflow\synapse worktree remove <path>
```

The run folder under `%LOCALAPPDATA%\os-test-ui` can be deleted when you no longer need the evidence.

## For the person handing off

Send the tester:

- the branch of `bdegrieckonestream/Kyber-OneStream` that holds the skill (normally `main`);
- a link to this file;
- optionally a PR number you know suits a first run, and which local project has the data for it.

When the feedback comes back, set each row's `Addressed` value as the status rule in [feedback.md](feedback.md) says.
