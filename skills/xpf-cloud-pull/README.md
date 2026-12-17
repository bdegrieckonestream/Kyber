# xpf-cloud-pull: cloud-pull secrets from Key Vault

Kyber's `xpf-cloud-pull` wrapper writes the gitignored `.env.cloud.<env>` that xperiflow's own pull reads, so nobody pastes a SQL password into a file or a chat. Xperiflow's skill and `environment/cloud_sync/` are unchanged. The [Confluence how-to](https://datasensesoftware.atlassian.net/wiki/spaces/AIENG/pages/2908880901/XPF+How-to+Use+xpf-cloud-pull+skill) stays the source for the pull itself.

## How it works

1. The run takes the environment from the ticket (for example `aisqa2-ais2`).
2. `scripts/check_cloud_pull.ps1` checks the machine (SKILL.md step 3).
3. `scripts/cloud_pull_secrets.ps1 write` looks the environment up in [`environments.json`](environments.json) and stops when the entry is missing or not `kind: qa`. It takes each of the nine `CLOUD_*` keys from the first place that has it: the machine's environment (a Cursor environment's secrets), then the entry's `values`, then, for the SQL login only, the entry's vault with `az keyvault secret show`, which is read-only. It signs in to Azure only when it needs the vault. It stops when a key has none of the three, and writes `.env.cloud.<env>` printing key names only. <!-- pragma: allowlist secret -->
4. Xperiflow's own skill runs the pull.
5. `scripts/cloud_pull_secrets.ps1 remove` deletes the file, but only if Kyber wrote it, and signs out the service principal if Kyber signed it in.

Who signs in:

- **A machine with the service principal's credentials** (`AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`, `AZURE_TENANT_ID`, all three set) runs `az login --service-principal`. These three are the only credentials such a machine holds.
- **A developer's machine** uses the developer's own `az login`. That is how the how-to's developers already read `kvaisqa2`.

The pull itself is Windows-only (see SKILL.md), so the secrets step runs on the Windows machine that does the pull.

`.env` is not written. The only `.env` key the how-to names, `FRAMEWORK_DATABASE_RESOURCE`, is the local SQL Server: machine-specific, not a secret, and checked by the preflight.

## One Cursor environment per QA environment

Ben's choice: each QA environment gets its own Cursor environment (one for aisqa2, one for ai-stage), and that Cursor environment holds the `CLOUD_*` values that must not be committed as secrets. The subscription ID is never committed: both shipped entries keep `CLOUD_AZURE_SUBSCRIPTION_ID` null, and the scripts take it from the environment.

| Key | In the Cursor environment for aisqa2 / ai-stage |
|---|---|
| `CLOUD_AZURE_SUBSCRIPTION_ID` | Required. Ben has it. |
| `CLOUD_SQL_USER`, `CLOUD_SQL_PASSWORD` | Optional. Set both, and the run reads no vault and needs no `az login` or service principal for the secrets step. Leave them out to read them from the entry's vault (`kvaisqa2`, `kv-cs-aistage-ais1`). |
| `CLOUD_SQL_SERVER` and the other `values` keys | Optional. Set one only to override the map, for example once an `unverified` ai-stage value is checked in Azure. |

A run on the aisqa2 Cursor environment must pull aisqa2. When the environment's `CLOUD_SQL_SERVER` is set and is not the entry's server, both scripts stop with `for another environment` instead of writing a file that mixes two environments. The map entry is still needed: it is what marks the environment `kind: qa`. <!-- pragma: allowlist secret -->

## Access: admin action only on a 403

This applies only when the SQL login comes from the vault, not from the Cursor environment. For aisqa2 nothing new is needed. Per the how-to, key vault `kvaisqa2` already holds the SQL login as secrets `PRD1SQLUser` and `PRD1SQLPassword`, shared by every aisqa2 instance, and developers read them with their own `az login`. `environments.json` maps those names, and no new vault or secret is created.

aistage-ais1 is on a different vault. The new cloud infra keeps its SQL login in the per-instance vault `kv-cs-aistage-ais1`, as secrets `XPERIFLOW-SQL-USER` and `XPERIFLOW-SQL-PASSWORD` (onestream-python PR #710, AIENG-32156). The legacy `kvaistage` / `PRD1SQLUser` login is rejected there. Reading it needs `Key Vault Secrets User` on `kv-cs-aistage-ais1`, granted with the same commands below, using that vault's name. Whether Ben's `az login` already has it is untested.

The preflight tells the two cases apart:

- `OK key vault kvaisqa2 ... already has read access`: no admin action.
- `FAIL key vault kvaisqa2 403 ...: ask an admin for the Key Vault Secrets User role on kvaisqa2 for <principal>`: only then an admin, Ben or the vault owner, grants it:

  ```bash
  # vault on the Azure RBAC permission model
  az role assignment create --role "Key Vault Secrets User" --assignee <user UPN or service principal app id> \
    --scope $(az keyvault show --name kvaisqa2 --query id -o tsv)
  # vault on access policies instead
  az keyvault set-policy --name kvaisqa2 --upn <user UPN> --secret-permissions get        # a person
  az keyvault set-policy --name kvaisqa2 --spn <app id> --secret-permissions get          # a service principal
  ```

  `Key Vault Secrets User` reads secret values and nothing else. Never grant more, and never let an agent grant itself access.

### A service principal for agent machines (once, by an admin)

- Create one with no role: `az ad sp create-for-rbac --name kyber-cloud-pull`. Store its `appId`, `password` and `tenant` as the machine's `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET` and `AZURE_TENANT_ID` secrets, never in a repo, and rotate the password on the team's schedule.
- Give it `Key Vault Secrets User` on each environment's vault only (the command above).
- **The pull needs more than the vault.** Once the service principal is signed in, xperiflow's pull runs its Azure steps as that principal: the `[preflight]` firewall rule on the cloud SQL server, the storage network rule, and listing the storage account's keys to mint SAS tokens (or Storage Blob Data Reader, or `--copy-via-caller-vm`). The how-to doesn't name the roles for the firewall and network rules. Decide whether the service principal gets them or a person runs those steps, before an agent pulls.

### Audit logs

Turn on the vault's audit log so every secret read is recorded:

```bash
az monitor diagnostic-settings create --name kyber-cloud-pull-audit \
  --resource $(az keyvault show --name kvaisqa2 --query id -o tsv) \
  --workspace <Log Analytics workspace resource id> --logs '[{"category":"AuditEvent","enabled":true}]'  # pragma: allowlist secret
```

`SecretGet` events then show which principal read which secret, and when.

## Adding an environment

Add an entry to `environments.json` (Kyber PR, reviewed like code):

```json
"<env>": {
  "kind": "qa",
  "source": "<where the values came from>",
  "vault": "<key vault name>",
  "secrets": { "CLOUD_SQL_USER": "<secret name>", "CLOUD_SQL_PASSWORD": "<secret name>" },
  "values": {
    "CLOUD_SQL_SERVER": "...", "CLOUD_FRAMEWORK_DATABASE_SCHEMA": "...", "CLOUD_DATASOURCES_DATABASE_SCHEMA": "...",
    "CLOUD_SITE_NAME": "<case-sensitive, e.g. ...-AIS2>", "CLOUD_STORAGE_ACCOUNT_NAME": "sgds<env><instance>",
    "CLOUD_AZURE_RESOURCE_GROUP": "...", "CLOUD_AZURE_SUBSCRIPTION_ID": "..."
  }
}
```

- `kind: qa` only for a QA or QA-internal environment, which holds no customer data. Kyber never pulls from any other. <!-- pragma: allowlist secret -->
- Only the SQL login goes in Key Vault. Everything under `values` is committed and must not be a secret. A value that may not be committed, such as the subscription ID, stays `null` and goes in the Cursor environment for that QA environment, with a `todo` saying so.
- Reuse the environment's existing vault and secrets when it has them, as aisqa2 does. When it has none, create the two secrets in a vault the team owns. Key Vault names allow letters, digits and hyphens, so for example `<env>-cloud-sql-user` and `<env>-cloud-sql-password`.
- An entry that can't be finished yet keeps a `todo` saying what is missing and whom to ask. The scripts stop with that text only when the machine's environment doesn't supply the missing key either.
- A value taken from a naming convention rather than a source goes in the entry's `unverified` list until someone checks it in Azure. The scripts don't read the list; it tells people what to confirm before the first pull.

Open items in the shipped map: `CLOUD_AZURE_SUBSCRIPTION_ID` for aisqa2-ais2 and aistage-ais1 goes in each one's Cursor environment, not the map; aistage-ais1's five convention-derived values (schemas, site name, storage account, resource group) plus whether its SQL server and storage account accept a public-IP firewall rule; `xpfwtest` and `stulab26-ais1` (named in the how-to as pull sources, with no values; `stulab26-ais1` is not confirmed as QA).
