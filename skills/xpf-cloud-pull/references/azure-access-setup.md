# Onboarding a QA environment for Cursor cloud agents (runbook)

How aistage-ais1 and aisqa2-ais2 were opened to Cursor cloud agents on 2026-12-17, written so a developer can repeat it for another QA environment. It covers the Azure side only. The Kyber side, the order in which each skill resolves a value, is in [README.md](../README.md#cloud-agents-network-and-roles).

Never paste an object ID, subscription ID, UPN, token or secret value into a repo, a ticket or a chat. Every placeholder below (`<sp-object-id>`, `<rg>`, `<server>`, `<account>`) is looked up at run time.

## 1. Why it is needed

- **Agents run as a service principal (the SP), not as a person.** A cloud VM signs in with the `AZURE_CLIENT_ID` / `AZURE_CLIENT_SECRET` / `AZURE_TENANT_ID` secrets. A developer's own identity usually has broad rights through group roles, but it can't be used unattended and must not be left on a VM. So the SP gets only narrow grants, and a person signs in once to make them.
- **Two independent gates: the network and authorization.** A firewall or IP rule opens the network path. A role or access policy authorizes the identity. Both must pass, and the error code shows which one failed (section 9).

## 2. Who can do what

| Change | Needs | Notes |
|---|---|---|
| SQL, storage and vault IP rules; vault access policies; listing storage keys; minting SAS; copying secrets | Contributor-level rights on the resource groups (the AIS AI Ops custom roles have `*`) | A developer in the AI Ops groups can usually do all of this |
| Role assignments (Storage Blob Data Reader, Key Vault Secrets User) | **Owner or User Access Administrator** | The `*` roles exclude `Microsoft.Authorization/roleAssignments/write`; ask the AIS cloud team |

Everything in this runbook avoids role assignments, because the SP reads through the SAS and the secret copies in `kvaisqa2` (sections 6 and 7).

## 3. Cursor's egress ranges

Fetch the published list and take the `cloudAgents` entries:

```bash
curl -s https://cursor.com/docs/ips.json | jq -r '.modified, (.cloudAgents | to_entries[] | select(.key | startswith("anyrun")) | "\(.key) \(.value[])")'
```

On 2026-12-17 (`modified` 2026-12-17T14:24Z) current agents egress from four anyrun `/26` blocks: `3.41.220.64/26`, `3.41.214.64/26`, `3.43.77.64/26` and `3.42.159.192/26`. The list also holds 416 single `/32` addresses for older clusters (us1 to us7p). Skip `gitEgressProxy`, which is not agent egress.

A VM's egress IP changes between connections and between runs (one VM showed `3.41.220.x`, another `3.41.214.x`), so allow every block, never a single IP. The blocks are shared with other Cursor customers: the rule only opens the network path, and the SQL login, SAS or role still does the authentication. Kyber keeps the blocks in [`cursor-egress.json`](../cursor-egress.json). Its checks print the VM's egress IP, flag one outside the blocks, and WARN when `ips.json` changes.

**Restricted-egress environments use other IPs.** A Cursor environment with a restricted egress policy sends traffic through a NAT pool, not the anyrun blocks. On 2026-12-17 a VM in such an environment egressed from `54.86.224.244`, `18.210.138.74`, `54.197.166.9`, `18.215.85.231` and `52.71.224.55` within an hour, none in the allowlist, so both SQL servers refused it with 40615. Don't add those IPs: they are shared and they change. Run cloud pulls from an environment with unrestricted egress. On a cloud agent Kyber never adds a firewall rule; its 40615 message names the IP Azure saw and points here.

## 4. IP rules and their limits

| Target | Rule limit | What to add |
|---|---|---|
| Azure SQL server | 256 rules | the 4 `/26` blocks as ranges |
| Storage account on "selected networks" | 400 rules | the 4 `/26` blocks. Skip an account set to "all networks" |
| Key vault with a firewall | 1000 rules | the 4 blocks and the 416 `/32`s |

Don't fill the SQL or storage caps with `/32`s. A partial subset still leaves gaps, and it uses up the slots people need for their own client IPs. All changes are add-only: never change a default action or remove an existing rule. Storage and vault rules have no name field, so search for the CIDR to find them later.

```bash
# SQL: one range rule per block
az sql server firewall-rule create -g <rg> -s <server> -n cursor-cloud-agents-1 --start-ip-address 3.41.214.64 --end-ip-address 3.41.214.127
# storage (only when the account's default action is Deny)
az storage account show -g <rg> -n <account> --query networkRuleSet.defaultAction -o tsv
az storage account network-rule add -g <rg> --account-name <account> --ip-address 3.41.214.64/26
# vault: one call per address; loop over the blocks and the /32s from ips.json
az keyvault network-rule add --name <vault> --ip-address 3.41.214.64/26 -o none
```

## 5. Signing in once on a cloud VM, and signing out fully

Do the Azure changes from a cloud VM only when you must, and leave no token behind:

```bash
python3 -m venv ~/.azcli && ~/.azcli/bin/pip install -q azure-cli   # or: virtualenv, when python3-venv is missing
export AZURE_CONFIG_DIR=$(mktemp -d -p /dev/shm)                     # the session lives in tmpfs only
~/.azcli/bin/az login --use-device-code --tenant <tenant>            # the person completes the code on their own device
# ... the changes ...
~/.azcli/bin/az logout; ~/.azcli/bin/az account clear
rm -rf "$AZURE_CONFIG_DIR" ~/.azure; unset AZURE_CONFIG_DIR
```

Then confirm `az account show` asks you to run `az login`, and scan `~`, `/tmp` and `/dev/shm` for MSAL caches or leftover value files. Sign the SP out the same way after you verify (section 9).

## 6. Vault access: access policies vs RBAC

- **`kvaisqa2` uses access policies.** Subscription-wide RBAC roles such as Key Vault Secrets Officer have no effect there. The SP needs a policy, and so does the person writing secrets:

  ```bash
  az keyvault set-policy --name kvaisqa2 --object-id <sp-object-id> --secret-permissions get         # the SP: get only, no list
  az keyvault set-policy --name kvaisqa2 --object-id <your-object-id> --secret-permissions get set list
  ```

  Remove your own policy afterwards if you don't need it (`az keyvault delete-policy`).
- **`kv-cs-<env>-<instance>` and `kv-cust-<site>` use RBAC.** The SP gets `ForbiddenByRbac` there until an Owner or User Access Administrator grants Key Vault Secrets User. Copy the secrets into `kvaisqa2` instead (section 8).

## 7. Read-only storage SAS in kvaisqa2

When the account has `allowSharedKeyAccess` on, mint an account-key SAS: blob only, read and list, HTTPS only, 90 days. Pass it through a 0600 file in tmpfs, never the command line or a log:

```bash
umask 077; F=$(mktemp -p /dev/shm)
KEY=$(az storage account keys list -g <rg> -n <account> --query "[?keyName=='key1'].value" -o tsv)
EXP=$(date -u -d '+90 days' +%Y-%m-%dT%H:%MZ)
az storage account generate-sas --account-name <account> --account-key "$KEY" --services b --resource-types sco \
  --permissions rl --https-only --expiry "$EXP" -o tsv > "$F"; unset KEY
az keyvault secret set --vault-name kvaisqa2 --name CLOUD-STORAGE-SAS-<ENV> --file "$F" --expires "$EXP" \
  --content-type "account-sas;account=<account>;ss=b;srt=sco;sp=rl;https-only" --tags purpose=cursor-cloud-agents account=<account> -o none
shred -u "$F"
```

`<ENV>` is the environment upper-cased with `-` kept (`CLOUD-STORAGE-SAS-AISTAGE-AIS1`). `srt=sco` lets the token list containers as well as read blobs. A write with it must return 403.

## 8. Copying environment secrets into kvaisqa2

Copy byte-exact through a tmpfs file, tag each copy with its source, and compare hashes:

```bash
umask 077; F=$(mktemp -p /dev/shm)
az keyvault secret download --vault-name kv-cs-<env>-<instance> --name XPERIFLOW-SQL-USER --file "$F"
az keyvault secret set --vault-name kvaisqa2 --name <ENV>-SQL-USER --file "$F" \
  --tags purpose=cursor-cloud-agents source=kv-cs-<env>-<instance>/XPERIFLOW-SQL-USER -o none
shred -u "$F"
```

| Copy in kvaisqa2 | Source |
|---|---|
| `<ENV>-SQL-USER`, `<ENV>-SQL-PASSWORD` | `kv-cs-<env>-<instance>` `XPERIFLOW-SQL-USER` / `XPERIFLOW-SQL-PASSWORD` |
| `OIS-CLIENT-SECRET-<ENV>` | `kv-cust-<site>` `XF-SYNAPSE-SECRET` (Synapse's OIS client) |

Then point the skills at the copies: `vault` and `secrets` in [`environments.json`](../environments.json) for the SQL login. `synapse-live-env` reads `OIS-CLIENT-SECRET-<KEY>` from `kvaisqa2` by default.

**Copies are not references.** When a source secret is rotated, its copy goes stale and must be copied again. Every principal with `get` on `kvaisqa2` can read the copies too, so review its access policies before copying a new secret in.

## 9. Verify as the SP

Sign in as the SP (`az login --service-principal ...` from the `AZURE_*` variables, in a tmpfs config directory) and run:

```bash
for i in 1 2 3; do curl -s https://api.ipify.org; echo; done                    # each IP should be inside a /26 block
sqlcmd -S tcp:<server>,1433 -U kyber_probe_invalid -P x -l 10 -Q "select 1"      # 18456 = past the firewall
az keyvault secret show --vault-name kvaisqa2 --name <ENV>-SQL-USER --query id -o tsv
curl -s -o /dev/null -w '%{http_code}\n' "https://<account>.blob.core.windows.net/?comp=list&maxresults=1&$(az keyvault secret show --vault-name kvaisqa2 --name CLOUD-STORAGE-SAS-<ENV> --query value -o tsv)"
```

Or run Kyber's checks, which do all of this without printing a value: `check_cloud_pull.ps1 -SourceEnv <env>` and `live_env.sh check -Environment <key>`.

| Error | Meaning | Fix |
|---|---|---|
| SQL **40615** "Client with IP address … is not allowed" | the SQL firewall blocks the egress IP | add the IP's block (section 4); an IP outside every block is a restricted-egress environment (section 3), so use an unrestricted one |
| SQL **18456** login failed | past the firewall; wrong or probe login | use the real login from the vault copy |
| Storage 403 **AuthorizationFailure** | the storage network rule blocks the IP | add the block, or the account is on selected networks |
| Storage 403 **AuthorizationPermissionMismatch** | network OK, no data role for the identity | use the SAS (section 7), or Storage Blob Data Reader from an Owner or User Access Administrator |
| Storage 403 **AuthenticationFailed** | SAS rejected: expired, bad signature, or key1 was rotated | mint a new SAS |
| Vault 403 **ForbiddenByFirewall** | the vault firewall blocks the IP | add the IP to the vault (section 4) |
| Vault 403 **ForbiddenByRbac** | network OK, no RBAC role on an RBAC vault | read the `kvaisqa2` copy, or Key Vault Secrets User from an Owner or User Access Administrator |
| Vault "does not have secrets get permission" | no access policy on an access-policy vault | `az keyvault set-policy ... --secret-permissions get` |

## 10. Expiry and rotation

- **The SAS expires after 90 days** (the current pair expires 2027-03-17). Re-run section 7 before then; it sets a new secret version and the skills pick it up.
- **Rotating key1 on an account revokes its SAS at once.** That is also how to revoke one early.
- **Source secret rotation leaves the kvaisqa2 copies stale.** Re-run section 8 whenever `XPERIFLOW-SQL-*` or `XF-SYNAPSE-SECRET` changes.
- **Cursor may rotate its egress.** Check `modified` in `ips.json`; Kyber's checks WARN when the published anyrun blocks differ from `cursor-egress.json`.

## What still needs an admin (optional now)

Agents no longer need these, because they read through the SAS and the copies. They matter only for reading the source vaults or blobs as the SP directly:

1. Storage Blob Data Reader for the SP on each environment's storage account.
2. Key Vault Secrets User for the SP on `kv-cs-<env>-<instance>`, and on `XF-SYNAPSE-SECRET` in `kv-cust-<site>`.

The pull uses the SAS through Kyber, with no xperiflow change: `scripts/cloud_pull.ps1` runs xperiflow's pull with `--skip-container-copy` when the SAS resolves, then copies each container into its local counterpart with the SAS. With no SAS, the pull mints its own from `listKeys` or falls back to OAuth, as before; `--copy-via-caller-vm` stays an option.
