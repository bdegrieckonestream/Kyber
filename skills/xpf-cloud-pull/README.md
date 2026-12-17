# xpf-cloud-pull: cloud-pull values discovered in Azure

Kyber's `xpf-cloud-pull` wrapper writes the gitignored `.env.cloud.<env>` that xperiflow's own pull reads. It finds every value for the environment a ticket names, so no one keeps per-environment Cursor secrets or commits values, and no one pastes a SQL password into a file or a chat. Xperiflow's skill and `environment/cloud_sync/` are unchanged. The [Confluence how-to](https://datasensesoftware.atlassian.net/wiki/spaces/AIENG/pages/2908880901/XPF+How-to+Use+xpf-cloud-pull+skill) stays the source for the pull itself.

Discovery is **admin-free by default**: the seven non-secret keys come from OneStream's naming conventions, confirmed live by DNS, and need no Azure role at all. A Reader role, when the principal happens to have one, is used only to correct a renamed resource. Only the SQL login needs a credential a convention can't produce.

## How it works

1. The run takes the environment from the ticket, as `<env>-ais<N>` (for example `aisqa2-ais2` or `aistage-ais1`).
2. `scripts/check_cloud_pull.ps1` checks the machine and runs the same discovery read-only (SKILL.md step 3).
3. `scripts/cloud_pull_secrets.ps1 write` resolves the nine `CLOUD_*` keys with `scripts/CloudPullDiscovery.psm1`, writes `.env.cloud.<env>`, and prints key names and sources only. <!-- pragma: allowlist secret -->
4. Xperiflow's own skill runs the pull.
5. `scripts/cloud_pull_secrets.ps1 remove` deletes the file, but only if Kyber wrote it, and signs out the service principal if Kyber signed it in.

Azure is touched only when a key still needs it (the SQL login, or the single-subscription lookup, or the optional Reader upgrade). Who signs in then:

- **A machine with the service principal's credentials** (`AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET`, `AZURE_TENANT_ID`, all three set) runs `az login --service-principal`.
- **A developer's machine**, run with `-HumanLogin`, uses the developer's own `az login` (`az login --use-device-code` first). Use this to read a vault the service principal can't.

## Where each value comes from

Each key comes from the first source that has it:

1. **The machine's environment**: a `CLOUD_*` variable (a Cursor environment secret). Use it only to override.
2. **`values` in the entry in [`environments.json`](environments.json)**: an optional committed override. Never a secret or a subscription ID.
3. **Naming conventions, confirmed by DNS** — the admin-free default, no Azure role needed. From `<env>` and `<instance>`:

   | Key | Convention |
   |---|---|
   | `CLOUD_SQL_SERVER` | `sql-ds-<env>-<instance>.database.windows.net` |
   | `CLOUD_AZURE_RESOURCE_GROUP` | `rg-ds-<env>-<INSTANCE>` |
   | `CLOUD_FRAMEWORK_DATABASE_SCHEMA` | `sqldb-ds-<INSTANCE>-framework` |
   | `CLOUD_DATASOURCES_DATABASE_SCHEMA` | `sqldb-ds-<INSTANCE>-datasources` |
   | `CLOUD_STORAGE_ACCOUNT_NAME` | `sgds<env><instance>` |
   | `CLOUD_SITE_NAME` | `<env>.onestreamtest.com-<INSTANCE>` (case-sensitive) |
   | `CLOUD_AZURE_SUBSCRIPTION_ID` | the one subscription the principal can see, if exactly one |

   The conventions come from onestream-python's `AzureConventions` and xperiflow's `hosting/adapters/environment/cloud_topology.py` (which reads `SiteName` from the VM tags at boot). The run confirms them live: it resolves `sql-ds-<env>-<instance>.database.windows.net` and `<env>.onestreamtest.com` by DNS. If neither resolves, the environment isn't deployed (or the name on the ticket is wrong) and the run stops. If the SQL host or the storage host is a `privatelink` CNAME, the run WARNs that a public-IP pull may not reach it.

4. **Azure, as an optional upgrade** (only when the principal already has Reader somewhere). One Resource Graph query (`az rest` to management.azure.com, no CLI extension) looks up the real resource group, SQL host, storage account and the VM `SiteName` tag, and corrects any convention value that was renamed. With no Reader it returns nothing and the conventions stand. See [SQL login](#sql-login) for the subscription when the principal sees more than one.
5. **Key Vault**, for `CLOUD_SQL_USER` and `CLOUD_SQL_PASSWORD` only. See [SQL login](#sql-login).

When the environment's `CLOUD_SQL_SERVER` variable names another environment's server, both scripts stop with `for another environment` instead of writing a file that mixes two environments.

## SQL login

`CLOUD_SQL_USER` and `CLOUD_SQL_PASSWORD` are the one pair no convention can produce. In order, the run uses:

1. **The Cursor environment** — `CLOUD_SQL_USER` and `CLOUD_SQL_PASSWORD` set as one secret pair for the environment. This is the admin-free path that needs no vault access at all: an admin who already knows the login sets the pair once, per environment name, and no Azure role is granted.
2. **Key Vault**, read with `az keyvault secret show`. It tries the entry's `vault` and `secrets` first, then `kv-cs-<env>-<instance>` (`XPERIFLOW-SQL-USER` / `XPERIFLOW-SQL-PASSWORD`, the new infra, onestream-python PR #710), then `kv<env>` (`PRD1SQLUser` / `PRD1SQLPassword`, the how-to's legacy vault). Reading a vault needs either the role below or a human who already has it.
3. **A human's own login** — run with `-HumanLogin` after `az login --use-device-code`, so Ben (or any developer who can already read the vault) reads it without the service principal getting a new role.

When every vault returns 403, the run names all three fixes and the admin grant: set the Cursor secret pair, or run `-HumanLogin`, or have an admin grant secret `get` (`az keyvault set-policy ...` for an access-policy vault, or `Key Vault Secrets User` for an RBAC vault).

> The Entra/AAD SQL token path (`az account get-access-token --resource https://database.windows.net/`) is **not** used: the environment's SQL server firewalls out a public IP and the service principal has no mapped SQL login, so the token can't connect. The login must come from one of the three sources above.

## The pull's own Azure steps

Discovery is admin-free, but **xperiflow's pull** (not Kyber) still runs Azure steps that need management rights the discovery principal usually lacks: the `[preflight]` firewall rule on the cloud SQL server, the storage account's network rule, and listing the storage keys to mint SAS tokens. Live, the QA SQL servers firewall out the caller VM's public IP and the storage accounts block it by network rule, so these steps can't simply be skipped.

Admin-free ways around them:

- **`--copy-via-caller-vm`** on xperiflow's pull copies blobs through a VM already inside the environment's network, so no storage network rule or key listing is needed from the caller.
- **Pull from inside the environment's network** (a jump box / the caller VM), where the SQL firewall and storage rules already allow the source IP.
- Otherwise a **human runs those steps** (or holds the rights), rather than granting the service principal management roles.

The preflight WARNs (it does not fail) when it can't confirm these rights, and names the option above, so an admin-free pull can still proceed.

## The QA gate

Kyber pulls only from QA or QA-internal environments, which hold no customer data. Before any Azure call, the scripts refuse:

- an entry in `environments.json` with any kind but `qa`, such as `stulab26-ais1` (`kind: unknown`); <!-- pragma: allowlist secret -->
- a `prd<N>` instance (OneStream production);
- an unmapped name that isn't `<env>-ais<N>`, or that looks like production or a customer (`prod`, `prd`, `cust`, `live`).

After discovery, an unmapped environment passes only when `<env>.onestreamtest.com` resolves (the internal domain) or a `SiteName` tag is on `onestreamtest.com`. A `SiteName` on any other domain, such as the customer domain `onestreamcloud.com`, is refused even with a `kind: qa` entry. An unmapped environment with no onestreamtest.com DNS and no `SiteName` tag is refused too, because nothing shows it is QA; an admin can add an entry for it with `kind: qa` once someone has confirmed it is.

## Azure roles (optional)

Discovery needs none. These grants only speed up or unblock specific steps; the preflight and `write` print the exact grant whenever one would help: the role or policy, its scope, and the `az` command. Each grant is read-only. Never grant more, and never let an agent grant itself access.

| Needed for | Grant | Scope |
|---|---|---|
| Correcting a renamed resource (optional upgrade) | `Reader` | the environment's resource group `rg-ds-<env>-<INSTANCE>` (or its subscription) |
| The SQL login from an Azure RBAC vault (`kv-cs-<env>-<instance>`) | `Key Vault Secrets User` | the vault |
| The SQL login from an access-policy vault (`kvaisqa2`, `kvaistage`) | an access policy with secret `get` | the vault |
| The pull's storage copy (xperiflow, not Kyber) | listing the account's keys, or `Storage Blob Data Reader` (or `--copy-via-caller-vm`) | the storage account |

The admin-free alternative to every vault grant is the Cursor secret pair in [SQL login](#sql-login). The commands, for an admin (Ben or the environment owner), use the service principal's app id or object id, or a person's UPN, as the assignee:

```bash
SUB=$(az account show --name "OneStream AI Ops Dev/Test" --query id -o tsv)   # where aisqa2, aistage and stulab26 live
# optional: correct renamed resources
az role assignment create --role Reader --assignee <assignee> --scope /subscriptions/$SUB/resourceGroups/rg-ds-<env>-<instance>
# SQL login on an RBAC vault
az role assignment create --role "Key Vault Secrets User" --assignee <assignee> \
  --scope /subscriptions/$SUB/resourceGroups/rg-ds-<env>-<instance>/providers/Microsoft.KeyVault/vaults/kv-cs-<env>-<instance>
# SQL login on an access-policy vault
az keyvault set-policy --name kvaisqa2 --object-id <object id> --secret-permissions get
```

### A service principal for agent machines (once, by an admin)

- Create one with no role: `az ad sp create-for-rbac --name kyber-cloud-pull`. Store its `appId`, `password` and `tenant` as the machine's `AZURE_CLIENT_ID`, `AZURE_CLIENT_SECRET` and `AZURE_TENANT_ID` secrets, never in a repo, and rotate the password on the team's schedule.
- It needs no role for discovery. For the SQL login, give it the vault grant above, or set the Cursor secret pair instead.
- **The pull needs more than discovery.** See [The pull's own Azure steps](#the-pulls-own-azure-steps) for the firewall, network and key-listing steps, and the admin-free ways around them.

### Audit logs

Turn on the vault's audit log so every secret read is recorded:

```bash
az monitor diagnostic-settings create --name kyber-cloud-pull-audit \
  --resource $(az keyvault show --name kvaisqa2 --query id -o tsv) \
  --workspace <Log Analytics workspace resource id> --logs '[{"category":"AuditEvent","enabled":[REDACTED]}]'  # pragma: allowlist secret
```

`SecretGet` events then show which principal read which secret, and when.

## environments.json: optional hints

An environment needs no entry. Add one (Kyber PR, reviewed like code) only to:

```json
"<env>-ais<N>": {
  "kind": "qa",
  "source": "<who confirmed it is QA, and where the hints came from>",
  "vault": "<vault to try first for the SQL login>",
  "secrets": { "CLOUD_SQL_USER": "<secret name>", "CLOUD_SQL_PASSWORD": "<secret name>" },
  "values": { "CLOUD_SITE_NAME": "<a key to pin over discovery>" }
}
```

- `kind: qa` lets a confirmed QA environment through; any other kind refuses it. An unmapped environment is allowed only when onestreamtest.com DNS (or a `SiteName` tag) confirms it is internal. <!-- pragma: allowlist secret -->
- `vault` and `secrets` name the SQL login vault to try first, as aisqa2 does with `kvaisqa2`.
- `values` pins a key over discovery. Everything there is committed: never a secret, never a subscription ID.
- An entry that can't be used yet keeps a `todo` saying what is missing and whom to ask.

Shipped entries: `aisqa2-ais2` and `aistage-ais1` (QA, with their vault hints); `xpfwtest` (named in the how-to, but not an `<env>-ais<N>` name, so discovery can't derive it); `stulab26-ais1` (refused until it is confirmed as QA).
