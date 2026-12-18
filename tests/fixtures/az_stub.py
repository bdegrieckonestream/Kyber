"""A stand-in for the Azure CLI in tests/test_check_cloud_pull.py. Behavior comes from STUB_AZ_* variables; every call
is appended to STUB_AZ_LOG. Prints only fake values."""

from __future__ import annotations

import json
import os
import sys

SUB = "00000000-0000-0000-0000-000000000000"
OID = "11111111-2222-3333-4444-555555555555"


def arg(args: list[str], name: str) -> str:
    return args[args.index(name) + 1] if name in args else ""


def fail(message: str) -> None:
    print(message, file=sys.stderr)
    sys.exit(1)


def main(args: list[str]) -> None:
    with open(os.environ["STUB_AZ_LOG"], "a", encoding="utf-8") as log:
        log.write(" ".join(args) + "\n")
    verb = " ".join(args[:2])
    if verb == "account show":
        user = os.environ.get("STUB_AZ_USER", "")
        if not user:
            fail("ERROR: Please run 'az login' to setup account.")
        print(user)
    elif verb == "login --service-principal":
        if os.environ.get("STUB_AZ_LOGIN"):
            fail(os.environ["STUB_AZ_LOGIN"])
    elif verb == "logout --username":
        pass
    elif verb == "account list":
        print("\n".join(s for s in os.environ.get("STUB_AZ_SUBS", SUB).split(",") if s))
    elif args[0] == "rest":
        path = os.environ.get("STUB_AZ_GRAPH", "")
        rows = json.load(open(path, encoding="utf-8")) if path else []
        print(json.dumps({"data": rows, "count": len(rows)}))
    elif verb == "group show":
        mode = os.environ.get("STUB_AZ_GROUP", "denied")
        rg = arg(args, "--name")
        if mode == "denied":
            fail(
                f"ERROR: (AuthorizationFailed) The client 'x' with object id '{OID}' does not have authorization to perform action "
                f"'Microsoft.Resources/subscriptions/resourcegroups/read' over scope '/subscriptions/{SUB}/resourcegroups/{rg}' or the scope is invalid."
            )
        if mode == "missing":
            fail(f"ERROR: (ResourceGroupNotFound) Resource group '{rg}' could not be found.")
        print(rg if "name" in arg(args, "--query") else f"/subscriptions/{SUB}/resourceGroups/{rg}")
    elif verb == "storage container" and args[2] in ("create", "generate-sas"):
        if "AccountKey=" not in os.environ.get("AZURE_STORAGE_CONNECTION_STRING", ""):
            fail("ERROR: Missing credentials to access storage service.")
        if args[2] == "generate-sas":
            print(os.environ.get("STUB_AZ_DST_SAS", "se=2099-01-01&sp=rwdlac&sv=2022-11-02&sr=c&sig=ZHN0LXNpZw%3D%3D"))
    elif verb == "storage container":
        mode = os.environ.get("STUB_AZ_STORAGE", "mismatch")
        if mode == "mismatch":
            fail("You do not have the required permissions needed to perform this operation.\nErrorCode:AuthorizationPermissionMismatch")
        if mode == "network":
            fail("This request is not authorized to perform this operation.\nErrorCode:AuthorizationFailure")
        print("data")
    elif verb == "keyvault secret":
        vault, name = arg(args, "--vault-name"), arg(args, "--name")
        mode = json.loads(os.environ.get("STUB_AZ_VAULTS", "{}")).get(vault, "novault")
        if mode == "rbac":
            fail(
                "ERROR: (Forbidden) Caller is not authorized to perform action on resource.\n"
                f"Caller: appid=x;oid={OID}\nAction: 'Microsoft.KeyVault/vaults/secrets/getSecret/action'\n"
                f"Resource: '/subscriptions/{SUB}/resourcegroups/rg-vault/providers/microsoft.keyvault/vaults/{vault}/secrets/{name.lower()}'\n"
                "Assignment: (not found)\nInner error: {\"code\": \"ForbiddenByRbac\"}"
            )
        if mode == "firewall":
            fail("ERROR: (Forbidden) Client address is not authorized and caller is not a trusted service.\nClient address: 3.41.214.90\nInner error: {\"code\": \"ForbiddenByFirewall\"}")
        if mode == "policy":
            fail(f"ERROR: (Forbidden) The user, group or application 'appid=x;oid={OID}' does not have secrets get permission on key vault '{vault};location=eastus'.")
        if mode == "missing":
            fail(f"ERROR: (SecretNotFound) A secret with (name/id) {name} was not found in this key vault.")
        if mode == "novault":
            fail(f"ERROR: Failed to resolve '{vault}.vault.azure.net'")
        if name.startswith("CLOUD-STORAGE-SAS-"):
            sas = os.environ.get("STUB_AZ_SAS", "")
            if not sas:
                fail(f"ERROR: (SecretNotFound) A secret with (name/id) {name} was not found in this key vault.")
            print(sas if arg(args, "--query") == "value" else f"https://{vault}/secrets/{name}")
            return
        print(f"value-of-{name}-{os.environ.get('STUB_AZ_SUFFIX', '')}" if arg(args, "--query") == "value" else f"https://{vault}/secrets/{name}")
    else:
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
