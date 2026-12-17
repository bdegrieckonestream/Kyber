"""Routes file template for mock_xperiflow.py. Copy it into the run folder as routes.py and edit it there.

Answer only the routes the unreachable state needs; everything else is forwarded to the real engine, so the rest
of the page stays live. Take response shapes from the generated SDK types (src/lib/xperiflow/generated/types.gen.ts)
or from one real response of the same route, and error `detail` texts from the xperiflow route handler.
Any name or label you fabricate is a readable word or phrase (`North Region`, `Store 0042 (mock)`), never a random string.
"""
import json
import urllib.request

MODES = ("normal", "error")

UPSTREAM = "http://127.0.0.1:11177"  # the engine; the same one the mock is started with --upstream
_ENGINE_CACHE: dict[str, dict] = {}  # module level: survives mode switches, one copy per mock process


def engine_once(path: str) -> dict:
    """GET real engine data once per mock process and reuse it.

    Fabricate from this, never call the engine from `reset`. `reset` runs on every `/__mock/set`, so a fetch
    there repeats on each mode switch; the switch then takes as long as the engine (PR #119: slow enough to
    exceed a 15 s client timeout when the PR and base mocks switched together) and adds load to its DB pool.
    """
    if path not in _ENGINE_CACHE:
        with urllib.request.urlopen(UPSTREAM + path, timeout=90) as response:
            _ENGINE_CACHE[path] = json.load(response)
    return _ENGINE_CACHE[path]


def reset(state: dict) -> None:
    # Keep this cheap: fill `state` from `engine_once(...)` results, never fetch fresh here.
    state["calls"] = 0


def handle(method: str, parts: list[str], query: dict, body: dict, state: dict) -> tuple[int, dict] | None:
    # Example: make one project's analytics options fail, forward everything else.
    is_options = parts[1:4] == ["tsf", "v1", "projects"] and parts[5:7] == ["analytics", "options"]
    if method == "GET" and is_options and parts[4] == "7" and state["mode"] == "error":
        return 500, {"success": False, "data": None, "message": "Internal Server Error (mock)"} # pragma: allowlist secret
    return None
