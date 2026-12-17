"""List the storage containers cloud_pull.ps1 copies after a pull run with --skip-container-copy.

Run with the pull's Python. It reads the same SystemInfo rows xperiflow's storage-copy step reads (the pulled framework
DB and each project's FOR_<id> DB, through the checkout's own load_sync_config and discover_systeminfo_containers) and
pairs each container with its cloud and local name using the checkout's compute_site_hash. A row already rewritten to
the local site hash is mapped back to its cloud name; a row still on the cloud hash is mapped forward. Prints one JSON
object: {"pairs": [{"cloud": ..., "local": ...}], "unmatched": [...]}. Container names only; no secret is printed.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

HASH = re.compile(r"site-name-hash-([0-9a-f]+)", re.IGNORECASE)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--xperiflow", required=True)  # pragma: allowlist secret
    parser.add_argument("--source-env", required=True)  # pragma: allowlist secret
    parser.add_argument("--project-ids", required=True)  # pragma: allowlist secret
    args = parser.parse_args()

    root = Path(args.xperiflow).resolve()
    sys.path.insert(0, str(root))
    from environment.cloud_sync.config import load_sync_config
    from environment.cloud_sync.storage_copy import compute_site_hash, discover_systeminfo_containers

    cfg = load_sync_config(source_env=args.source_env, repo_root=root)
    dbs = [cfg.local.framework_database_schema] + [f"FOR_{pid.strip()}" for pid in args.project_ids.split(",") if pid.strip()]

    pairs: list[dict[str, str]] = []
    unmatched: list[str] = []
    for db in dbs:
        rows = discover_systeminfo_containers(
            server=cfg.local.framework_database_resource,
            db=db,
            user=cfg.local.sql_user,
            password=cfg.local.sql_password,
        )
        for _key, name in rows:
            match = HASH.search(name)
            if not match:
                unmatched.append(name)
                continue
            found = match.group(1)
            local_hash = compute_site_hash(cfg.local.site_name, length=len(found))
            cloud_hash = compute_site_hash(cfg.cloud.site_name, length=len(found))
            if found == local_hash:
                pair = {"cloud": name.replace(f"site-name-hash-{found}", f"site-name-hash-{cloud_hash}"), "local": name}
            elif found == cloud_hash:
                pair = {"cloud": name, "local": name.replace(f"site-name-hash-{found}", f"site-name-hash-{local_hash}")}
            else:
                unmatched.append(name)
                continue
            if pair not in pairs:
                pairs.append(pair)

    print(json.dumps({"pairs": pairs, "unmatched": unmatched}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
