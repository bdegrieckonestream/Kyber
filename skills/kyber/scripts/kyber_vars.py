#!/usr/bin/env python3
"""Merge a run's variables from its prompt over the process environment, without printing a value.

Usage:
  kyber_vars.py --task-file FILE|- --out FILE [--format sh|ps1] [--name NAME ...]

The prompt that started a run may carry values such as `SITE_NAME=ais-me-cloud`
or `AZURE_CLIENT_SECRET="..."`. Each `NAME=value` whose NAME is upper case and
holds an underscore is a run variable; a value with spaces is quoted. A value
in the prompt wins over the same variable in the environment (a Cursor secret
or an environment variable), and the last one in the prompt wins over earlier
ones. Names inside a URL's query string are not variables. PATH, HOME and the
like, and the LD_/DYLD_ loader variables, are ignored.

--out is written with only the prompt's variables, readable by this user only,
as `export NAME='value'` lines (sh) or `$env:NAME = 'value'` lines (ps1, whose
FILE must end in .ps1 for PowerShell to dot-source it).
Load it in the shell that runs a step's commands (`. FILE`) and delete it when
the run ends. Variables that come from the environment are already set there.

One line per variable goes to stdout: its name and where its value comes from
(`prompt`, `prompt (overrides the environment)`, `environment`, `not set`), for
the prompt's variables and each --name. A name that is `not set` falls back to
whatever default the step's own script applies. Values are never printed.

Standard library only.
"""

from __future__ import annotations

import argparse
import os
import re
import shlex
import sys
from pathlib import Path

ASSIGNMENT = re.compile(
    r"(?<![\w?&/=.\-$])"
    r"([A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+)"
    r"=(?:\"([^\"]*)\"|'([^']*)'|([^\s`\"'<>][^\s`<>]*))"
)
RESERVED = {"PATH", "HOME", "SHELL", "USER", "PWD", "IFS", "PYTHONPATH", "PYTHONHOME"}
RESERVED_PREFIXES = ("LD_", "DYLD_")
TRAILING = ".,;:)"


def is_reserved(name: str) -> bool:
    return name in RESERVED or name.startswith(RESERVED_PREFIXES)


def parse_prompt(text: str) -> tuple[dict[str, str], list[str]]:
    values: dict[str, str] = {}
    ignored: list[str] = []
    for match in ASSIGNMENT.finditer(text):
        name = match.group(1)
        double, single, bare = match.group(2), match.group(3), match.group(4)
        value = double if double is not None else single if single is not None else bare.rstrip(TRAILING)
        if is_reserved(name):
            if name not in ignored:
                ignored.append(name)
            continue
        values.pop(name, None)
        values[name] = value
    return values, ignored


def render(values: dict[str, str], fmt: str) -> str:
    if fmt == "ps1":
        lines = [f"$env:{name} = '{value.replace(chr(39), chr(39) * 2)}'" for name, value in values.items()]
    else:
        lines = [f"export {name}={shlex.quote(value)}" for name, value in values.items()]
    return "".join(line + "\n" for line in lines)


def write_private(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)  # pragma: allowlist secret
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    os.chmod(path, 0o600)


def sources(values: dict[str, str], names: list[str], environ: dict[str, str]) -> list[str]:
    lines: list[str] = []
    for name in values:
        lines.append(f"{name}: prompt (overrides the environment)" if environ.get(name) else f"{name}: prompt")
    for name in names:
        if name in values:
            continue
        lines.append(f"{name}: environment" if environ.get(name) else f"{name}: not set")
    return lines


def main(argv: list[str] | None = None, environ: dict[str, str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--task-file", required=True, help="the run's prompt, or - for stdin")  # pragma: allowlist secret
    parser.add_argument("--out", required=True, type=Path)  # pragma: allowlist secret
    parser.add_argument("--format", choices=("sh", "ps1"), default="sh")
    parser.add_argument("--name", action="append", default=[], help="a variable the run reads; repeatable")
    args = parser.parse_args(argv)
    environ = dict(os.environ) if environ is None else environ
    if args.format == "ps1" and args.out.suffix.lower() != ".ps1":
        print(f"FAIL --format ps1 needs an --out ending in .ps1; PowerShell won't dot-source {args.out.name}", file=sys.stderr)
        return 2

    try:
        text = sys.stdin.read() if args.task_file == "-" else Path(args.task_file).read_text(encoding="utf-8")
    except OSError as error:
        print(f"FAIL can't read the prompt from {args.task_file}: {error.strerror}", file=sys.stderr)
        return 2

    values, ignored = parse_prompt(text)
    write_private(args.out, render(values, args.format))
    for line in sources(values, list(dict.fromkeys(args.name)), environ):
        print(line)
    for name in ignored:
        print(f"{name}: ignored (reserved; set it in the environment instead)")
    load = f". {args.out}" if args.format == "sh" else f". '{args.out}'"
    print(f"wrote {args.out} ({len(values)} from the prompt); load it with: {load}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
