#!/usr/bin/env python3
"""Find a repo's PR template and the script its GitHub Actions workflow uses to validate the PR body.

Part of the kyber team extension of the pr skill. See ../SKILL.md.

Usage (from inside the target repo, or pass its path):
  python find_pr_validator.py [REPO_DIR]

Prints `template: <path>` and `validator: <path>` (or `none`). A validator that
lives in another repo (a shared composite action) is downloaded with `gh api` to a
temp file. Then run it with validate_pr_body.mjs.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

TEMPLATE_CANDIDATES = [
    ".github/pull_request_template.md",
    ".github/PULL_REQUEST_TEMPLATE.md",
    "pull_request_template.md",
    "PULL_REQUEST_TEMPLATE.md",
    "docs/pull_request_template.md",
]

REQUIRE_RE = re.compile(r"require\(\s*['\"](\./[^'\"]*validate[^'\"]*)['\"]\s*\)")
USES_RE = re.compile(r"uses:\s*([^\s#]+)")


def find_template(repo: Path) -> str:
    for candidate in TEMPLATE_CANDIDATES:
        if (repo / candidate).is_file():
            return candidate
    folder = repo / ".github" / "PULL_REQUEST_TEMPLATE"
    if folder.is_dir():
        names = sorted(p.name for p in folder.glob("*.md"))
        if names:
            return f".github/PULL_REQUEST_TEMPLATE/ ({', '.join(names)}; the PR URL picks one)"
    return "none"


def with_js_suffix(path: Path) -> Path:
    return path if path.suffix else path.with_suffix(".js")


def local_action_script(repo: Path, action_dir: str) -> Path | None:
    directory = repo / action_dir
    if not directory.is_dir():
        return None
    matches = sorted(directory.glob("validate*.js"))
    return matches[0] if matches else None


def fetch_remote_action_script(spec: str) -> Path | None:
    # spec looks like owner/repo/path/to/action@ref
    path_part, _, ref = spec.partition("@")
    pieces = path_part.split("/")
    if len(pieces) < 3:
        return None
    owner, repo_name, action_path = pieces[0], pieces[1], "/".join(pieces[2:])
    api = f"repos/{owner}/{repo_name}/contents/{action_path}/validate-pr.js"
    if ref:
        api += f"?ref={ref}"
    result = subprocess.run(
        ["gh", "api", api, "--jq", ".content"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
    )
    if result.returncode != 0:
        print(f"note: could not fetch {api}: {result.stderr.strip()}", file=sys.stderr)
        return None
    decoded = subprocess.run(
        ["base64", "-d"],
        input=result.stdout,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
    )
    if decoded.returncode != 0:
        return None
    out_dir = Path(tempfile.mkdtemp(prefix="pr-validator-"))
    target = out_dir / f"{owner}-{repo_name}-validate-pr.js"
    target.write_text(decoded.stdout, encoding="utf-8")
    return target


def find_validator(repo: Path) -> tuple[str, str]:
    workflows = repo / ".github" / "workflows"
    if not workflows.is_dir():
        return "none", "no .github/workflows"
    for workflow in sorted([*workflows.glob("*.yml"), *workflows.glob("*.yaml")]):
        text = workflow.read_text(encoding="utf-8", errors="replace")
        for match in REQUIRE_RE.finditer(text):
            script = with_js_suffix(repo / match.group(1))
            if script.is_file():
                return str(script), f"required by {workflow.relative_to(repo)}"
        for match in USES_RE.finditer(text):
            spec = match.group(1)
            if "validate" not in spec:
                continue
            if spec.startswith("./"):
                script = local_action_script(repo, spec[2:])
                if script:
                    return str(script), f"local action from {workflow.relative_to(repo)}"
            elif "/" in spec and not spec.startswith("actions/"):
                script = fetch_remote_action_script(spec)
                if script:
                    return str(script), f"shared action {spec} from {workflow.relative_to(repo)}"
    return "none", "no workflow runs a validate script"


def main() -> int:
    repo = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    print(f"template: {find_template(repo)}")
    validator, why = find_validator(repo)
    print(f"validator: {validator}")
    print(f"why: {why}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
