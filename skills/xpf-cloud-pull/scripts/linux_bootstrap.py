"""Set up a Linux machine for Kyber's cloud pull and start xperiflow's engine on it, for cloud_pull.ps1 -Platform linux.

Does by hand-free what the first Linux proof did by hand (2026-12-17), each step only when it is missing:

  secrets  the one secret the setup needs: a feed token for the AIOperationalAnalytics Python feeds while the .venv
           or the xperiflow image is missing (UV_PUBLISH_TOKEN, else AZURE_DEV_OPS_PAT, else the team's
           XPF_PACKAGE_PAT), as one FAIL naming the secrets to add. Runs launched from Teams get only team and
           environment secrets, never personal ones. SITE_NAME is only the local site's name: without the secret it
           comes from container.env.example's template with this machine's user name. When AZURE_CLIENT_ID,
           AZURE_TENANT_ID and AZURE_CLIENT_SECRET are all set, one client-credentials token request proves the
           service principal signs in; Entra ID refusing the secret (AADSTS7000215, 7000222) is a FAIL that names the
           stale team secret, never retried.
  prepare  secrets, then the tools (ODBC Driver 18, sqlcmd, az, pwsh, unzip; sqlpackage in ~/sqlpackage; azcopy;
           uv), Docker and its daemon (with net.bridge.bridge-nf-call-iptables=0, so containers on the stack's appnet
           bridge reach SQL Server), xperiflow's container.env (from container.env.example and the secrets, with
           Azurite as local storage) and a host-side .env from it (localhost,14330 and 127.0.0.1), the checkout's
           .venv (uv, like docker/app/Dockerfile), then SQL Server 2025 and Azurite from docker/mounted-app plus
           compose.azurite.yml. A running engine is stopped first, because the import drops the DBs it holds open.
  engine   after the pull: builds the xperiflow image when missing, starts fastapi, dash and the proxy, and when
           fastapi can't open port 443 outside (its embedding calls retry forever) adds the iptables-legacy rules that
           forward the appnet bridge (br-+) and restarts fastapi. The engine is up only when the proxy answers and
           that GET http://localhost:11177/tsf/v1/projects lists the pulled projects.  # pragma: allowlist secret

Run it with the system python3 (it needs only the standard library). Installs use sudo (or root) and stop with the
missing tools named when neither is available. container.env and .env are written only when missing or written by
Kyber earlier (first line), and are never printed. Changes no xperiflow file. --dry-run inspects and says what it
would do. Prints one line per step in cloud_pull.ps1's format. Exits 1 with the failed step.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import secrets as token
import shutil
import string
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Mapping

MARKER = "# Written by Kyber linux_bootstrap.py; holds secrets: never print or commit it"
COMPOSE = "docker/mounted-app/docker-compose.yml"
OVERRIDE = Path(__file__).with_name("compose.azurite.yml")
SQL_HOST_PORT = "14330"
ENGINE_URL = "http://localhost:11177"  # pragma: allowlist secret
IMAGE = "xperiflow:latest"
AZURITE_IMAGE = "mcr.microsoft.com/azure-storage/azurite:latest"
ENGINE_CONTAINERS = ("xperiflow-proxy", "xperiflow-dash", "xperiflow-fastapi")
RESOURCE_KEYS = ("FRAMEWORK", "DATASOURCES", "ROUTINE_STORE", "EPHEMERAL_STORE", "SHARED_STORE")
LOCAL_STORAGE = ("AZURE_STORAGE_CONNECTION_STRING", "AZURE_STORAGE_ACCOUNT_NAME")
FEED_TOKENS = ("UV_PUBLISH_TOKEN", "AZURE_DEV_OPS_PAT", "XPF_PACKAGE_PAT")
FEED_SECRET = " or ".join(FEED_TOKENS)
SECRET_WHY = {
    FEED_SECRET: "an Azure DevOps token that reads the AIOperationalAnalytics Python feeds, to build xperiflow's .venv (its onestream.* packages) and image",
}
SITE_TEMPLATE = "ais-local-{{USERNAME}}.onestreamtest.com-AIS1"
SECRETS_HOME = "Cursor Settings > Cloud Agents > Secrets"
SP_KEYS = ("AZURE_CLIENT_ID", "AZURE_TENANT_ID", "AZURE_CLIENT_SECRET")
TOKEN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"
STALE_SECRET = {7000215: "invalid client secret", 7000222: "expired client secret"}
BRIDGE_NF = "net.bridge.bridge-nf-call-iptables"
FASTAPI = "xperiflow-fastapi"
EGRESS_HOST = "openaipublic.blob.core.windows.net"
# Docker 28+ chains; a host whose FORWARD policy is DROP and accepts only docker0 drops the stack's appnet bridge.
BRIDGE_RULES = (
    ("DOCKER-CT", ["-o", "br-+", "-m", "conntrack", "--ctstate", "RELATED,ESTABLISHED", "-j", "ACCEPT"]),
    ("DOCKER-FORWARD", ["-i", "br-+", "-j", "ACCEPT"]),
)


def report(level: str, what: str, detail: str) -> None:
    print(f"{level:<4}  {what:<16} {detail}", flush=True)  # pragma: allowlist secret


class StepFailed(RuntimeError):
    """A step failed; the message is safe to print. `step` names the line it is reported on, else the action."""

    def __init__(self, message: str, step: str | None = None) -> None:
        super().__init__(message)
        self.step = step


class IShell(ABC):
    @abstractmethod
    def run(self, args: list[str], *, cwd: Path | None = None, env: Mapping[str, str] | None = None, timeout: int | None = None) -> tuple[int, str]:
        """Run a command; returns its exit code and combined output."""

    @abstractmethod
    def which(self, name: str) -> str | None: ...

    @abstractmethod
    def exists(self, path: str) -> bool: ...

    @abstractmethod
    def sleep(self, seconds: float) -> None: ...

    @abstractmethod
    def get(self, url: str, timeout: int) -> tuple[int, str]:
        """HTTP GET; returns the status (0 when there is no answer) and the body."""

    @abstractmethod
    def post(self, url: str, form: Mapping[str, str], timeout: int) -> tuple[int, str]:
        """HTTP POST of a urlencoded form; returns the status (0 when there is no answer) and the body."""


class SystemShell(IShell):
    def run(self, args, *, cwd=None, env=None, timeout=None):
        try:
            proc = subprocess.run(args, cwd=cwd, env=None if env is None else {**os.environ, **env}, capture_output=True, text=True, timeout=timeout, check=False)  # pragma: allowlist secret
        except (OSError, subprocess.TimeoutExpired) as ex:
            return 127, str(ex)
        return proc.returncode, (proc.stdout + proc.stderr).strip()

    def which(self, name):
        return shutil.which(name)

    def exists(self, path):
        return Path(path).exists()

    def sleep(self, seconds):
        time.sleep(seconds)

    def get(self, url, timeout):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as resp:
                return resp.status, resp.read().decode("utf-8", "replace")
        except Exception as ex:  # noqa: BLE001
            return getattr(ex, "code", 0) or 0, str(ex)

    def post(self, url, form, timeout):
        request = urllib.request.Request(url, data=urllib.parse.urlencode(dict(form)).encode())
        try:
            with urllib.request.urlopen(request, timeout=timeout) as resp:
                return resp.status, resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as ex:
            return ex.code, ex.read().decode("utf-8", "replace")
        except Exception as ex:  # noqa: BLE001
            return 0, str(ex)


def env_values(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for raw in text.splitlines():
        key, sep, val = raw.strip().partition("=")
        if not sep or key.startswith("#"):
            continue
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in "'\"":
            val = val[1:-1]
        out[key.strip()] = val
    return out


def set_key(text: str, key: str, value: str) -> str:
    line = f"{key}='{value}'"
    pattern = rf"^{re.escape(key)}\s*=.*$"
    if re.search(pattern, text, re.M):
        return re.sub(pattern, lambda _: line, text, count=1, flags=re.M)
    return text.rstrip("\n") + "\n" + line + "\n"


def detached(command: str, log: str) -> str:
    """Shell text that starts a daemon in the background without holding the caller's output pipes open.

    Only the daemon may be backgrounded, with every standard stream redirected: `(a || b &)` backgrounds the whole
    list in a subshell that keeps the captured stdout open while it waits for b, so the caller never returns.
    """
    return f"{{ nohup {command} >{log} 2>&1 </dev/null & }}"


def azurite_connection(host: str, key: str) -> str:
    base = f"http://{host}"
    return (
        f"DefaultEndpointsProtocol=http;AccountName=devstoreaccount1;AccountKey={key};BlobEndpoint={base}:10000/devstoreaccount1;"
        f"QueueEndpoint={base}:10001/devstoreaccount1;TableEndpoint={base}:10002/devstoreaccount1"
    )


def missing_secrets_message(names: list[str]) -> str:
    what = "; ".join(f"{n} ({SECRET_WHY.get(n, 'read by container.env.example')})" for n in names)
    return (
        f"missing secret{'s' if len(names) > 1 else ''}: {what}. Add {'each' if len(names) > 1 else 'it'} as a team or environment secret in "
        f"{SECRETS_HOME} (runs launched from Teams get no personal secrets), then start a new agent, which sees only the secrets set before it started"
    )


def stale_secret_message(code: int) -> str:
    return (
        f"the cloud-agent (team) secret AZURE_CLIENT_SECRET is stale: Entra ID refused the service principal's token request with "
        f"AADSTS{code} ({STALE_SECRET[code]}) before anything was pulled. Update the team AZURE_CLIENT_SECRET in {SECRETS_HOME} "
        f"to the service principal's current client secret value (not its secret ID), then start a new agent. Not retried: the same secret fails the same way"
    )


class LinuxBootstrap:
    def __init__(self, shell: IShell, env: Mapping[str, str], xperiflow: Path, home: Path, dry_run: bool = False) -> None:  # pragma: allowlist secret
        self._sh = shell
        self._env = env
        self._xpf = xperiflow
        self._home = home
        self._dry = dry_run
        self._sudo: list[str] | None = None

    # paths
    @property
    def container_env(self) -> Path:
        return self._xpf / "container.env"

    @property
    def dot_env(self) -> Path:
        return self._xpf / ".env"

    @property
    def venv_python(self) -> Path:
        return self._xpf / ".venv" / "bin" / "python"

    def _ours(self, path: Path) -> bool:
        return path.is_file() and path.read_text(encoding="utf-8").startswith(MARKER)

    # secrets
    def feed_token(self) -> tuple[str, str] | None:
        """The first feed token set, as (name, value)."""
        for name in FEED_TOKENS:
            if self._env.get(name, "").strip():
                return name, self._env[name].strip()
        return None

    def site_name(self) -> tuple[str, str]:
        """The local SITE_NAME (with -cloud) and where it came from: the secret, else the example's template with this user."""
        site = self._env.get("SITE_NAME", "").strip()
        source = "the SITE_NAME secret"
        if not site:
            example = self._xpf / "container.env.example"
            found = re.search(r"^SITE_NAME=(.*)$", example.read_text(encoding="utf-8"), re.M) if example.is_file() else None
            template = found.group(1).strip().strip("'\"") if found else ""
            template = template if "{{USERNAME}}" in template else SITE_TEMPLATE
            user = re.sub(r"[^a-z0-9-]", "-", (self._env.get("USERNAME") or self._env.get("USER") or "cursor").lower()).strip("-") or "cursor"
            site = template.replace("{{USERNAME}}", user)
            source = f"container.env.example's template with user {user} (no SITE_NAME secret)"
        return (site if "-cloud" in site else site + "-cloud"), source

    def missing_secrets(self) -> list[str]:
        if not self.feed_token() and (not self._venv_ready() or not self._image_ready()):
            return [FEED_SECRET]
        return []

    def check_secrets(self) -> None:
        missing = self.missing_secrets()
        if missing:
            raise StepFailed(missing_secrets_message(missing))
        token = self.feed_token()
        report("OK", "secrets", f"feed token {'from ' + token[0] if token else 'not needed (the .venv and image are built)'} (values not shown)")
        self.check_service_principal()

    def check_service_principal(self) -> None:
        """One client-credentials token request, so a refused secret stops the run before any DB moves; never retried."""
        unset = [k for k in SP_KEYS if not self._env.get(k, "").strip()]
        if unset:
            report("OK", "secrets", f"service principal not checked: {', '.join(unset)} not set (the pull signs in only when a key still needs Azure)")
            return
        client, tenant = self._env["AZURE_CLIENT_ID"].strip(), self._env["AZURE_TENANT_ID"].strip()
        form = {"grant_type": "client_credentials", "client_id": client, "client_secret": self._env["AZURE_CLIENT_SECRET"].strip(), "scope": "https://management.azure.com/.default"}  # pragma: allowlist secret
        status, body = self._sh.post(TOKEN_URL.format(tenant=urllib.parse.quote(tenant, safe="")), form, timeout=30)
        if status == 200:
            report("OK", "secrets", "service principal AZURE_CLIENT_ID gets a token from AZURE_TENANT_ID (token discarded, values not shown)")
            return
        if status not in (400, 401):
            report("WARN", "secrets", f"service principal sign-in not checked: login.microsoftonline.com answered {status or 'nothing'}; the pull's own sign-in will say")
            return
        try:
            answer = json.loads(body)
        except ValueError:
            answer = {}
        codes = [int(c) for c in answer.get("error_codes") or [] if str(c).isdigit()]
        stale = next((c for c in codes if c in STALE_SECRET), None)
        if stale:
            raise StepFailed(stale_secret_message(stale), step="secrets")
        said = f"AADSTS{codes[0]}" if codes else f"HTTP {status}"
        raise StepFailed(
            f"Entra ID refused the service principal's token request ({said}, {answer.get('error') or 'no error name'}) before anything was pulled. "
            f"Check the team secrets AZURE_CLIENT_ID, AZURE_TENANT_ID and AZURE_CLIENT_SECRET in {SECRETS_HOME}, then start a new agent. Not retried",
            step="secrets",
        )

    # commands
    def _root(self, what: str = "this step") -> list[str]:
        if self._sudo is None:
            if os.geteuid() == 0:
                self._sudo = []
            elif self._sh.which("sudo") and self._sh.run(["sudo", "-n", "true"])[0] == 0:  # pragma: allowlist secret
                self._sudo = ["sudo"]
            else:
                raise StepFailed(f"{what} needs root and there is no passwordless sudo here; install it by hand or use a VM with sudo")
        return self._sudo

    def _must(self, args: list[str], what: str, **kw) -> str:
        code, out = self._sh.run(args, **kw)
        if code != 0:
            tail = " | ".join(out.splitlines()[-3:])[:600]
            raise StepFailed(f"{what} failed (exit {code}): {tail}")
        return out

    def _bash(self, script: str, what: str, root: bool = False, timeout: int = 1800) -> None:  # pragma: allowlist secret
        self._must((self._root(what) if root else []) + ["bash", "-c", script], what, timeout=timeout)

    # tools
    def _sqlpackage(self) -> str | None:
        for cand in (self._env.get("SQLPACKAGE"), self._sh.which("sqlpackage"), str(self._home / "sqlpackage" / "sqlpackage")):
            if cand and self._sh.exists(cand):
                return cand
        return None

    def _uv(self) -> str | None:
        return self._sh.which("uv") or (str(self._home / ".local/bin/uv") if self._sh.exists(str(self._home / ".local/bin/uv")) else None)

    def tools(self) -> None:
        apt = []
        if not self._sh.exists("/opt/microsoft/msodbcsql18"):
            apt.append("msodbcsql18")
        if not self._sh.exists("/opt/mssql-tools18/bin/sqlcmd"):
            apt.append("mssql-tools18")
        for tool, pkg in (("pwsh", "powershell"), ("unzip", "unzip"), ("curl", "curl")):
            if not self._sh.which(tool):
                apt.append(pkg)
        if apt and not self._sh.exists("/usr/lib/x86_64-linux-gnu/libodbc.so.2"):
            apt.append("unixodbc-dev")
        todo = [f"apt {' '.join(apt)}"] if apt else []
        if not self._sh.which("az"):
            todo.append("az")
        if not self._sqlpackage():
            todo.append("sqlpackage")
        if not self._sh.which("azcopy"):
            todo.append("azcopy")
        if not self._uv():
            todo.append("uv")
        if not todo:
            report("OK", "tools", "ODBC Driver 18, sqlcmd, az, pwsh, sqlpackage, azcopy and uv are installed")
            return
        if self._dry:
            report("OK", "tools", f"would install: {', '.join(todo)}")
            return
        if apt:
            self._bash(
                'set -e; . /etc/os-release; [ -f /etc/apt/sources.list.d/microsoft-prod.list ] || { curl -fsSL "https://packages.microsoft.com/config/ubuntu/${VERSION_ID}/packages-microsoft-prod.deb" -o /tmp/msprod.deb && dpkg -i /tmp/msprod.deb; }; '
                f"apt-get update -q && ACCEPT_EULA=Y DEBIAN_FRONTEND=noninteractive apt-get install -y -q {' '.join(apt)} libicu-dev",
                "apt install",
                root=True,  # pragma: allowlist secret
            )
        if not self._sh.which("az"):
            self._bash("curl -fsSL https://aka.ms/InstallAzureCLIDeb | bash", "Azure CLI install", root=True)  # pragma: allowlist secret
        if not self._sqlpackage():
            self._bash(f"set -e; curl -fsSL https://aka.ms/sqlpackage-linux -o /tmp/sqlpackage.zip; unzip -qo /tmp/sqlpackage.zip -d '{self._home}/sqlpackage'; chmod +x '{self._home}/sqlpackage/sqlpackage'", "sqlpackage download")
        if not self._sh.which("azcopy"):
            self._bash("set -e; curl -fsSL https://aka.ms/downloadazcopy-v10-linux -o /tmp/azcopy.tgz; tar -xzf /tmp/azcopy.tgz -C /tmp; cp /tmp/azcopy_linux_amd64_*/azcopy /usr/local/bin/", "azcopy install", root=True)  # pragma: allowlist secret
        if not self._uv():
            self._bash("curl -LsSf https://astral.sh/uv/install.sh | sh", "uv install")
        report("OK", "tools", f"installed: {', '.join(todo)}")

    # docker
    def _docker_up(self) -> bool:
        return self._sh.run(["docker", "info"], timeout=30)[0] == 0

    def docker(self) -> None:
        if self._sh.which("docker") and self._docker_up():
            report("OK", "docker", "daemon answers")
            return
        if self._dry:
            report("OK", "docker", f"would {'start the daemon' if self._sh.which('docker') else 'install Docker (get.docker.com) and start it'}")
            return
        if not self._sh.which("docker"):
            self._bash("curl -fsSL https://get.docker.com | sh", "Docker install", root=True)  # pragma: allowlist secret
        self._bash(f"(systemctl start docker 2>/dev/null) || pgrep -x dockerd >/dev/null || {detached('dockerd', '/var/log/dockerd.log')}", "dockerd start", root=True)  # pragma: allowlist secret
        for _ in range(60):
            if self._sh.run(self._root() + ["docker", "info"], timeout=30)[0] == 0:
                break
            self._sh.sleep(2)
        else:
            raise StepFailed("the Docker daemon did not answer within 2 minutes (see /var/log/dockerd.log)")
        self._sh.run(self._root() + ["chmod", "666", "/var/run/docker.sock"])
        self._sh.run(self._root() + ["sh", "-c", "iptables-legacy -P FORWARD ACCEPT 2>/dev/null || true"])  # pragma: allowlist secret
        report("OK", "docker", "daemon started; the socket is open to this user")

    def bridge(self) -> None:
        """With bridged traffic sent through iptables, the engine on appnet times out logging in to sql-server (HYT00)."""
        code, out = self._sh.run(["sysctl", "-n", BRIDGE_NF], timeout=30)
        if code != 0 or out.strip() != "1":
            report("OK", "bridge", f"{BRIDGE_NF} is {out.strip() if code == 0 else 'not set (br_netfilter not loaded)'}; containers on appnet reach each other")
            return
        if self._dry:
            report("OK", "bridge", f"would set {BRIDGE_NF}=0 so containers on appnet reach SQL Server")
            return
        self._must(self._root("sysctl") + ["sysctl", "-w", f"{BRIDGE_NF}=0"], "sysctl", timeout=30)
        report("OK", "bridge", f"set {BRIDGE_NF}=0 (it was 1, which drops appnet traffic to sql-server: HYT00 login timeout)")

    def _iptables(self) -> str:
        return "iptables-legacy" if self._sh.which("iptables-legacy") else "iptables"

    def _egress_ok(self) -> bool:
        probe = f"import socket; socket.create_connection(('{EGRESS_HOST}', 443), timeout=10).close()"
        return self._sh.run(["docker", "exec", FASTAPI, "python", "-c", probe], timeout=60)[0] == 0

    def _open_bridge_forwarding(self) -> list[str]:
        """Adds each missing rule (iptables -C first, so a rerun adds nothing); returns the rules it added."""
        ipt, root, added = self._iptables(), self._root("the bridge forwarding rules"), []
        for chain, rule in BRIDGE_RULES:
            if self._sh.run(root + [ipt, "-n", "-L", chain], timeout=30)[0] != 0:
                chain = "FORWARD"
            if self._sh.run(root + [ipt, "-C", chain, *rule], timeout=30)[0] == 0:
                continue
            self._must(root + [ipt, "-I", chain, *rule], f"{ipt} -I {chain}", timeout=30)
            added.append(f"{ipt} -I {chain} {' '.join(rule)}")
        return added

    def egress(self) -> None:
        """fastapi's embedding calls retry forever when the host drops forwarded appnet traffic, so check it before health."""
        if self._egress_ok():
            report("OK", "egress", f"{FASTAPI} reaches {EGRESS_HOST}:443")
            return
        added = self._open_bridge_forwarding()
        if not self._egress_ok():
            report("WARN", "egress", f"{FASTAPI} still can't reach {EGRESS_HOST}:443{' after ' + '; '.join(added) if added else ' (the bridge forwarding rules are in place)'}; the egress policy may block it, and its embedding calls retry until they time out")
            return
        if not added:
            report("OK", "egress", f"{FASTAPI} reaches {EGRESS_HOST}:443 on the second try")
            return
        self._must(["docker", "restart", FASTAPI], f"docker restart {FASTAPI}", timeout=300)
        report("OK", "egress", f"{FASTAPI} reaches {EGRESS_HOST}:443 after {'; '.join(added)}; restarted {FASTAPI}")

    def _image_ready(self) -> bool:
        return bool(self._sh.which("docker")) and self._sh.run(["docker", "image", "inspect", IMAGE], timeout=30)[0] == 0

    # env files
    def _azurite_key(self) -> str:
        self._must(["docker", "pull", "-q", AZURITE_IMAGE], "Azurite image pull", timeout=900)
        out = self._must(["docker", "run", "--rm", "--entrypoint", "sh", AZURITE_IMAGE, "-c", 'grep -rhoE "Eby8vdM0[A-Za-z0-9+/=]{70,90}" /opt/azurite | sort -u | head -1'], "Azurite key lookup")
        key = out.strip().splitlines()[-1] if out.strip() else ""
        if len(key) < 80:
            raise StepFailed("could not read Azurite's well-known account key from its image")
        return key

    def env_files(self) -> None:
        mine = self._ours(self.container_env)
        if self.container_env.is_file() and not mine:
            text = self.container_env.read_text(encoding="utf-8")
            if "{{" in text:
                raise StepFailed(f"{self.container_env} has unfilled {{{{...}}}} placeholders and was not written by Kyber; delete it so Kyber writes one")
            report("OK", "container.env", "kept (not written by Kyber); its SQL and storage settings are used")
        elif self._dry:
            report("OK", "container.env", "would write it from container.env.example and the secrets, with Azurite as storage")
            text = ""
        else:
            text = self._write_container_env(mine)
        if self.dot_env.is_file() and not self._ours(self.dot_env):
            report("OK", ".env", "kept (not written by Kyber); the pull imports into its FRAMEWORK_DATABASE_RESOURCE")
            return
        if self._dry:
            report("OK", ".env", f"would write it from container.env with localhost,{SQL_HOST_PORT} and Azurite on 127.0.0.1")
            return
        host = text.replace(MARKER + "\n", "")
        for key in RESOURCE_KEYS:
            host = set_key(host, f"{key}_DATABASE_RESOURCE", f"localhost,{SQL_HOST_PORT}")
        host = set_key(host, "MSSQL_HOST", "localhost")
        values = env_values(host)
        conn = values.get("AZURE_STORAGE_CONNECTION_STRING", "")
        if "azurite:" in conn:
            host = set_key(host, "AZURE_STORAGE_CONNECTION_STRING", conn.replace("http://azurite:", "http://127.0.0.1:"))
        self.dot_env.write_text(MARKER + "\n" + host, encoding="utf-8")
        self.dot_env.chmod(0o600)
        report("OK", ".env", f"written from container.env with localhost,{SQL_HOST_PORT}{' and Azurite on 127.0.0.1' if 'azurite:' in conn else ''} (values not shown)")

    def _write_container_env(self, mine: bool) -> str:
        example = self._xpf / "container.env.example"
        if not example.is_file():
            raise StepFailed(f"no container.env.example in {self._xpf}; check out a branch with xperiflow's Docker stack")
        old = env_values(self.container_env.read_text(encoding="utf-8")) if mine else {}
        sa = old.get("MSSQL_SA_PASSWORD") or self._env.get("MSSQL_SA_PASSWORD") or "Xp1!" + "".join(token.choice(string.ascii_letters + string.digits) for _ in range(24))
        site, site_source = self.site_name()
        conn = azurite_connection("azurite", self._azurite_key())
        values = {**self._env, "AZURE_STORAGE_CONNECTION_STRING": conn, "AZURE_STORAGE_ACCOUNT_NAME": "devstoreaccount1"}
        text = example.read_text(encoding="utf-8").replace("replace-with-local-password", sa)
        text = re.sub(r"^SITE_NAME=.*$", lambda _: f"SITE_NAME='{site}'", text, count=1, flags=re.M)
        empty = sorted({m for m in re.findall(r"\{\{(\w+)\}\}", text) if not values.get(m)})
        text = re.sub(r"\{\{(\w+)\}\}", lambda m: values.get(m.group(1), ""), text)
        for key in LOCAL_STORAGE:
            text = set_key(text, key, values[key])
        self.container_env.write_text(MARKER + "\n" + text, encoding="utf-8")
        self.container_env.chmod(0o600)
        report("OK", "container.env", f"written (other values not shown); SITE_NAME {site} from {site_source}, local storage Azurite")
        if empty:
            report("WARN", "container.env", f"left empty, not set on this agent: {', '.join(empty)}. The pull and the engine's project list don't need them; engine features that call those cloud services (LLM and geocoding gateways, content safety, signed ephemeral links) fail without them")
        return MARKER + "\n" + text

    # venv
    def _venv_ready(self) -> bool:
        if not self.venv_python.exists():
            return False  # pragma: allowlist secret
        # storage_copy imports onestream.utils (a feed package); a .venv without the feed packages passes the other imports
        return self._sh.run([str(self.venv_python), "-c", "import pyodbc, environment.cloud_sync.config, environment.cloud_sync.storage_copy"], cwd=self._xpf, timeout=120)[0] == 0

    def venv(self) -> None:
        if self._venv_ready():
            report("OK", "venv", f"{self.venv_python} imports pyodbc and the pull")
            return
        if self._dry:
            report("OK", "venv", f"would build {self._xpf / '.venv'} with uv (uv.lock, group dev)")
            return
        uv = self._uv()
        tok = (self.feed_token() or ("", ""))[1]
        feeds = {f"UV_INDEX_{n}_{k}": v for n in ("ONESTREAM", "XPERIFLOW_RELEASE") for k, v in (("USERNAME", "dummy"), ("PASSWORD", tok))}
        started = time.monotonic()
        for args in (
            [uv, "sync", "--locked", "--no-install-project", "--group", "dev"],
            [uv, "pip", "install", "--no-build", "--no-deps", "pandasai==2.4.2"],
            [uv, "sync", "--locked", "--inexact", "--no-install-project", "--group", "dev"],
            [uv, "pip", "install", "--no-deps", "-e", "."],
        ):
            self._must(args, "uv " + " ".join(args[1:3]), cwd=self._xpf, env={**feeds, "UV_COMPILE_BYTECODE": "0"}, timeout=3600)
        report("OK", "venv", f"built {self._xpf / '.venv'} in {time.monotonic() - started:.0f}s")

    # compose
    def _compose(self, *args: str) -> list[str]:
        return ["docker", "compose", "-f", str(self._xpf / COMPOSE), "-f", str(OVERRIDE), *args]

    def _azurite_used(self) -> bool:
        if not self.container_env.is_file():
            return True  # pragma: allowlist secret
        return "devstoreaccount1" in env_values(self.container_env.read_text(encoding="utf-8")).get("AZURE_STORAGE_CONNECTION_STRING", "")

    def _running(self) -> set[str]:
        code, out = self._sh.run(["docker", "ps", "--format", "{{.Names}}"], timeout=30)
        return set(out.split()) if code == 0 else set()

    def _wait_healthy(self, name: str, seconds: int) -> None:
        status = ""
        for _ in range(max(1, seconds // 5)):
            status = self._sh.run(["docker", "inspect", "-f", "{{.State.Health.Status}}", name], timeout=30)[1].strip()
            if status == "healthy":
                return
            self._sh.sleep(5)
        raise StepFailed(f"{name} is not healthy after {seconds}s (status {status or 'unknown'}); see docker logs {name}")

    def sql(self) -> None:
        services = ["sql-server"] + (["azurite"] if self._azurite_used() else [])
        running = self._running()
        engine = [c for c in ENGINE_CONTAINERS if c in running]
        if self._dry:
            report("OK", "sql server", f"would {'stop ' + ', '.join(engine) + ', then ' if engine else ''}start {' and '.join(services)} (docker/mounted-app + compose.azurite.yml)")
            return
        if engine:
            self._must(["docker", "stop", *engine], "engine stop", timeout=300)
            report("OK", "engine", f"stopped {', '.join(engine)} so the import can drop the DBs it holds; started again after the pull")
        self._must(self._compose("up", "-d", *services), "docker compose up " + " ".join(services), cwd=self._xpf, timeout=1800)
        self._wait_healthy("sql-server", 300)
        report("OK", "sql server", f"SQL Server 2025 on localhost,{SQL_HOST_PORT}{' and Azurite on 127.0.0.1:10000' if 'azurite' in services else ''} are up")

    def prepare(self) -> None:
        self.check_secrets()
        self.tools()
        self.docker()
        self.bridge()
        self.env_files()
        self.venv()
        self.sql()

    # engine
    def engine(self, project_ids: list[int]) -> None:
        if self._dry:
            report("OK", "engine", f"would {'build ' + IMAGE + ', then ' if not self._image_ready() else ''}start fastapi, dash and the proxy and check {ENGINE_URL}/tsf/v1/projects lists {project_ids}")
            return
        if not self._image_ready():
            token = self.feed_token()
            if not token:
                raise StepFailed(missing_secrets_message([FEED_SECRET]))
            started = time.monotonic()
            self._must(["docker", "build", "-t", IMAGE, "-f", "docker/app/Dockerfile", "--secret", "id=uv_publish_token,env=UV_PUBLISH_TOKEN", "."], "xperiflow image build", cwd=self._xpf, env={"UV_PUBLISH_TOKEN": token[1]}, timeout=3600)
            report("OK", "engine image", f"built {IMAGE} in {time.monotonic() - started:.0f}s")
        self._must(self._compose("up", "-d", "fastapi", "dash", "proxy"), "docker compose up fastapi dash proxy", cwd=self._xpf, timeout=1800)
        self.egress()
        self._wait_engine(project_ids, 900)
        report("OK", "engine", f"{ENGINE_URL}/tsf/v1/projects lists {project_ids}; stop it with docker compose -f {COMPOSE} down")

    def _wait_engine(self, project_ids: list[int], seconds: int) -> None:
        """Up means the proxy answers and lists the pulled projects: a healthy fastapi container can still be stuck retrying."""
        url, why = f"{ENGINE_URL}/tsf/v1/projects", ""
        for _ in range(max(1, seconds // 10)):
            status, body = self._sh.get(url, timeout=60)
            if status != 200:
                why = f"answered {status or 'nothing'}: {body[:300]}"
            else:
                try:
                    listed = {int(r["ID"]) for r in json.loads(body)["data"]["datatable"]["data"]}
                except (ValueError, KeyError, TypeError):
                    raise StepFailed(f"{url} returned no project table: {body[:300]}") from None
                absent = [pid for pid in project_ids if pid not in listed]
                if not absent:
                    return
                why = f"does not list {absent} (lists {sorted(listed)})"
            self._sh.sleep(10)
        health = self._sh.run(["docker", "inspect", "-f", "{{.State.Health.Status}}", FASTAPI], timeout=30)[1].strip()
        raise StepFailed(f"{url} {why} after {seconds}s ({FASTAPI} health: {health or 'unknown'}); see docker logs {FASTAPI}")


def parse(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("action", choices=["secrets", "prepare", "engine"])
    p.add_argument("--xperiflow", required=True)  # pragma: allowlist secret
    p.add_argument("--project-ids", default="")
    p.add_argument("--dry-run", action="store_true")  # pragma: allowlist secret
    return p.parse_args(argv)


def main(argv: list[str] | None = None, shell: IShell | None = None, env: Mapping[str, str] | None = None) -> int:
    args = parse(sys.argv[1:] if argv is None else argv)
    boot = LinuxBootstrap(shell or SystemShell(), os.environ if env is None else env, Path(args.xperiflow).resolve(), Path.home(), dry_run=args.dry_run)
    try:
        if args.action == "secrets":
            boot.check_secrets()
        elif args.action == "prepare":
            boot.prepare()
        else:
            boot.engine([int(p) for p in args.project_ids.split(",") if p.strip()])
    except StepFailed as ex:
        report("FAIL", ex.step or ("secrets" if str(ex).startswith("missing secret") else args.action), str(ex))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
