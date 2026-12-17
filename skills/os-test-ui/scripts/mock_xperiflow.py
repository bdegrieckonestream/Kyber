"""Mock xperiflow for os-test-ui: serves a few routes from a routes file, forwards everything else to the real engine.

Use it only for a state the local engine cannot reach without a write, or cannot reach at all (a running or queued
job, a refused save, a load error, several projects with several forecast versions). Claims checked against it are
labeled "mock" in the report. A routes file is plain Python that defines:

    MODES = ("normal", ...)                      # first one is the default
    def reset(state: dict) -> None: ...          # fill state for the current mode
    def handle(method, parts, query, body, state) -> tuple[int, dict] | None:
        # parts = path split on "/", e.g. ["", "tsf", "v1", "projects", "7", "analytics", "options"]
        # return (status, json body) to answer, or None to forward

Forwarding: every GET goes to --upstream. A non-GET goes upstream only if its path matches --forward-writes (for
read-only POSTs such as an analytics query); any other non-GET the routes file does not answer is refused with 405,
so a check can never write to the real engine by accident.

Usage:
    python mock_xperiflow.py --routes routes_pr107.py [--port 3299] [--upstream http://127.0.0.1:11177]
                             [--forward-writes "/analytics/timeseries$"]
Switch mode: GET /__mock/set?mode=<mode> (resets state; keep `reset` cheap, see engine_once in routes_template.py;
call it from a spec with an explicit `{ timeout: 60_000 }`, the harness default is 15 s). Then reload the Synapse page in full: same-route client
navigation reuses the TanStack Query cache and does not refetch.
"""
import argparse
import importlib.util
import json
import logging
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

logger = logging.getLogger(__name__)

FORWARDED_HEADER_NAMES = ("content-type", "authorization", "accept")


def parse_upstream(upstream: str) -> urllib.parse.SplitResult:
    """Parse --upstream once at startup; the mock only ever forwards to this scheme and host."""
    parsed_upstream = urllib.parse.urlsplit(upstream.rstrip("/"))
    if parsed_upstream.scheme not in ("http", "https") or not parsed_upstream.netloc:
        raise SystemExit(f"--upstream must be an http(s) URL with a host, got {upstream!r}")
    return parsed_upstream


def build_upstream_url(upstream: urllib.parse.SplitResult, request_path: str) -> str | None:
    """Join a request path onto the fixed upstream, or return None when the path could change the target host.

    A raw `upstream + path` lets a request line such as `GET @other.host/x` turn the URL into
    `http://127.0.0.1:11177@other.host/x`, which sends the request (and its Authorization header) to other.host.
    """
    parsed_path = urllib.parse.urlsplit(request_path)
    is_origin_relative = request_path.startswith("/") and not request_path.startswith("//")
    if not is_origin_relative or parsed_path.scheme or parsed_path.netloc:
        return None
    return urllib.parse.urlunsplit(
        (upstream.scheme, upstream.netloc, upstream.path + parsed_path.path, parsed_path.query, "")
    )


def load_routes(path: str):
    spec = importlib.util.spec_from_file_location("routes", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_handler(routes, upstream: urllib.parse.SplitResult, forward_writes: re.Pattern | None, state: dict) -> type:
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, body: dict) -> None:
            payload = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, fmt: str, *args: object) -> None:
            sys.stdout.write(f"{self.command} {self.path} [{state['mode']}]\n")
            sys.stdout.flush()

        def _forward(self, raw: bytes) -> None:
            upstream_url = build_upstream_url(upstream, self.path)
            if upstream_url is None:
                logger.warning("os-test-ui mock: refused to forward %s %r, the path must start with a single '/'",
                               self.command, self.path)
                return self._send(400, {"detail": "os-test-ui mock: the request path must start with a single '/'"})
            headers = {name: value for name, value in self.headers.items()
                       if name.lower() in FORWARDED_HEADER_NAMES or name.lower().startswith("x-")}
            request = urllib.request.Request(upstream_url, data=raw or None, method=self.command, headers=headers)
            try:
                with urllib.request.urlopen(request, timeout=120) as response:
                    status, payload, kind = response.status, response.read(), response.headers.get("Content-Type")
            except urllib.error.HTTPError as error:
                status, payload, kind = error.code, error.read(), error.headers.get("Content-Type")
            self.send_response(status)
            self.send_header("Content-Type", kind or "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def _dispatch(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            parts = parsed.path.rstrip("/").split("/")
            query = urllib.parse.parse_qs(parsed.query)
            if self.command == "GET" and parts[1:3] == ["__mock", "set"]:
                mode = query.get("mode", [routes.MODES[0]])[0]
                if mode not in routes.MODES:
                    return self._send(400, {"detail": f"mode must be one of {routes.MODES}"})
                state.clear()
                state["mode"] = mode
                routes.reset(state)
                return self._send(200, {"mode": mode})
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            body = json.loads(raw) if raw else {}
            answer = routes.handle(self.command, parts, query, body, state)
            if answer is not None:
                return self._send(*answer)
            if self.command == "GET" or (forward_writes and forward_writes.search(parsed.path)):
                return self._forward(raw)
            return self._send(405, {"detail": "os-test-ui mock: this write is not served by the routes file"})

        do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = _dispatch

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--routes", required=True, help="the routes file for this run (copy routes_template.py)") # pragma: allowlist secret
    parser.add_argument("--port", type=int, default=3299)
    parser.add_argument("--upstream", default="http://127.0.0.1:11177")
    parser.add_argument("--forward-writes", default=None, help="regex of non-GET paths that are safe to forward")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    upstream = parse_upstream(args.upstream)
    routes = load_routes(args.routes)
    state: dict = {"mode": routes.MODES[0]}
    routes.reset(state)
    pattern = re.compile(args.forward_writes) if args.forward_writes else None
    print(f"mock on http://127.0.0.1:{args.port} (routes {args.routes}), forwarding to {args.upstream}", flush=True) # pragma: allowlist secret
    ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(routes, upstream, pattern, state)).serve_forever()


if __name__ == "__main__":
    main()
