# Signing a local Synapse in to a live environment's OIS

OIS starts every login with home-realm discovery (`/OneStreamIS/AccountSearch/HRD`). It shows a Username box and a Next button, then either asks for a OneStream password (a native account) or sends the browser to the account's identity provider (a federated company account, often with MFA). Checked on aistage and wandb1, 2026-12-17.

## Options

| Option | How | Use when |
| --- | --- | --- |
| **A. A person signs in once (default)** | `live_env sign-in` opens a visible Chromium with a profile in `<checkout>/.env.kyber-live/chromium-profile`, at `https://localhost:3000/chat`. On a Cursor VM it opens on the VM desktop (`DISPLAY=:1`, the agent's `#desktop` link); on a laptop, on the developer's screen. The script waits up to 15 minutes for a Synapse session, then saves `storage-state.json` | Always works, federated accounts and MFA included. The agent hands the user the desktop link and waits |
| **B. A native OIS test account** | Set `LIVE_ENV_USERNAME_<KEY>` and `LIVE_ENV_PASSWORD_<KEY>` as Cursor secrets. The script fills Username, presses Next, fills the password and submits, then saves the session the same way. A federated account leaves OIS for another host, and the script stops and says to use A | A QA-owned, non-SSO account exists on that environment. No person needed, so runs can repeat unattended |
| C. Copy cookies from a person's browser | Not supported | It moves a live session between machines by hand and is easy to leak |

**Choice: A by default, B when the environment has a native test account.** Both end in the same `storage-state.json`. Agents use it as Playwright `storageState` and never see a password or token. B's password page was not reachable without an account: the selectors past Username (`#AccountName`, `[data-automation-id="next-btn"]`) are confirmed, and the password field is found by `input[type="password"]`.

## Session lifetime

The next-auth session cookie is a JWE encrypted with `.env.local`'s `AUTH_SECRET`. Setup keeps the same `AUTH_SECRET` across re-runs, so a saved session survives switching environments in one checkout until `restore`. The session holds the OIS access token; when it expires, `discover` says so, and `sign-in` reuses the saved browser profile (OIS's own cookie), which often signs in again without a prompt.

## The stale `synapse-application` cookie

Synapse picks the application from the `X-Synapse-Application` header, then the `synapse-application` cookie, then `SYNAPSE_DEV_APPLICATION`. A cookie left from another application wins over the environment's application and empties the agent catalog. `sign_in.mjs` clears it before opening Synapse and again before saving, so `storage-state.json` never carries it (`tests/test_live_env.py` checks this against a fake Synapse that sets one). A spec that signs in some other way calls `context.clearCookies({ name: 'synapse-application' })` before its first navigation.

## Checking without signing in

`node scripts/sign_in.mjs --synapse <checkout> --state <checkout>/.env.kyber-live/state.json --playwright-dir <dir> --probe <png>` opens Synapse, follows its redirect to the OIS sign-in page, saves a screenshot and exits. The OIS client secret is used only after sign-in (the code exchange), so the probe works with a placeholder secret. That shows Synapse, the OIS client and the redirect are wired, before anyone has a secret.
