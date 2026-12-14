---
name: fix-xperiflow
description: >
  Restore http://localhost:11177/ to HTTP 200 with the XperiFlow hello page
  after a bad gateway, XperiFlow engine error, "can't instantiate abstract"
  repository TypeError, or ImportError from onestream.utils.di FastAPI or
  FastMCP integrations. Use when the user says /fix-xperiflow, the engine is
  down, or localhost:11177 returns 502.
metadata:
  kyber-version: "1"
  origin: personal
---

# fix-xperiflow

Repeat this loop until `http://localhost:11177/` is healthy. Do not commit the xperiflow repo unless the user asks.

IIS on `http://localhost:11177/` is a reverse proxy. A bad gateway means the NSSM backends (`XperiflowFastAPI-*` and/or `XperiflowFlask`) are down or crashing on import.

## When to use it

XperiFlow engine error / bad gateway on http://localhost:11177/ / can't instantiate abstract repository / ImportError from onestream.utils.di FastAPI or FastMCP integrations.

## Loop

1. Read the traceback (the restart command's stderr, or import the failing module under conda). Fix that error in `C:\dev\repos\ai-xperiflow\xperiflow`. Do not edit scripts under `xperiflow/source/porting/`.
2. Restart with the command below. PowerShell uses `;`, not `&&`.
3. `GET http://localhost:11177/`.
4. If the body is not the hello page, go back to step 1.

Python is always `conda activate pyxperiflow` from `C:\dev\repos\ai-xperiflow\xperiflow`.

When you edit Python, follow the repo's own rules first, then: Google docstrings with a newline after the opening quotes, keyword arguments at call sites you write, no production monkeypatches, no `# noqa` to silence lint.

## Restart command

Run this from PowerShell. Do not invent a different restart path unless this command cannot run.

```
cd C:\dev\repos\ai-xperiflow\xperiflow; conda activate pyxperiflow; python -m xperiflow.main service restart-webservices
```

If that command itself ImportErrors, fix the import, then run it again.

Elevation: `Restart-Service` talks to the Service Control Manager, not `nssm`. This session the CLI imported, then failed with:

```
Restart-Service : Service 'XperiflowFastAPI-1 (XperiflowFastAPI-1)' cannot be stopped due to the following error:
Cannot open XperiflowFastAPI-1 service on computer '.'.
```

That needs an elevated PowerShell. Say so. Re-run the same command in an elevated window. Do not switch to `nssm` or `sc.exe` while this command is the one that restarts `XperiflowFlask` and `XperiflowFastAPI-*`.

If the services are already `Running` and the URL is already the hello page, the failed restart did not load your disk changes. Confirm with `Get-Service -Name Xperiflow*`. Code on disk is not what the process is running until an elevated restart succeeds.

## Success check

GET http://localhost:11177/ returns 200 and the hello xperiflow page.

The page is the home resource, not an HTML document. This session the body was exactly:

```
Welcome to the XperiFlow Engine (v5.0.0)
```

That string is `M_WELCOME_MESSAGE` / `home_resource.py` (`Welcome to the XperiFlow Engine`). A 502, a bad gateway, or an engine error page is not success.

Check with:

```
Invoke-WebRequest -Uri http://localhost:11177/ -UseBasicParsing -TimeoutSec 20
```

## Read the current interface

Read the current interface in onestream-python rather than hard-coding a stale API.

The conda env imports an editable checkout. The traceback prints the file. Open that file. This session it was:

`C:\dev\repos\ai-shared\onestream-python\packages\onestream-utils-di\src\onestream\utils\di\integrations\`

and `onestream-utils-di-abstractions\...\abstractions\__init__.py`.

`git log -S IContextResolver` on that repo's `dev` found no such symbol. Do not migrate xperiflow to an API the imported module does not export.

Only fix `add_runtime_configuration(level_extractor=...)` if the restart or import actually hits it. This session did not.

## Abstract repository method

If the traceback names an abstract method, implement or rename it on the SQLAlchemy repository so it matches the `onestream.iam` / `onestream.utils.di` interface. Read the interface method name. Do not leave the old name as the only implementation.

This session `IPermissionRepository.get_by_type_and_kwargs` is declared in `onestream.iam.adapters.repositories.interface`. `PermissionSqlAlchemyRepository` in `xperiflow/source/app/iam/adaptors/repositories/permission/sqlalchemy.py` already implements `get_by_type_and_kwargs` (the old name was `get_permissions_by_permission_type_and_kwargs`). Scope and identity SQLAlchemy repos already use the same method name. No further edit was required. A missing rename looks like:

```
TypeError: Can't instantiate abstract class PermissionSqlAlchemyRepository with abstract method get_by_type_and_kwargs
```

## Removed enricher symbol

If the traceback cannot import a removed enricher symbol, migrate to `IContextResolver` + `context_resolvers` dict + `DI_CONTEXT_RESOLVERS_KEY`.

Do that only after the imported `onestream.utils.di` module no longer exports the enricher API. The contract to migrate to:

- `IContextResolver` from `onestream.utils.di.abstractions`
- `async def resolve(self, request_data) -> T | None`
- `setup_di(..., context_resolvers={ContextType: resolver})`, not `context_enrichers=[...]`
- FastMCP lifespan key `DI_CONTEXT_RESOLVERS_KEY` (`di_context_resolvers`), stored on `server._di_context_resolvers`
- Test double `FakeContextResolver` from `onestream.utils.di.integrations.fastapi.testing` and `onestream.utils.di.integrations.fastmcp.testing`

Keep the class names `FastApiUserContextEnricher`, `FastApiProjectContextEnricher`, and `McpUserContextEnricher`. Subclass `IContextResolver`. User resolver returns `IUserContext | None`. Project resolver returns `IProjectContext | None`. MCP resolver returns `IUserContext` (session adapter). MCP `resolve` ignores the `Context` argument because auth is a `ContextVar` via `get_session_info()`; keep the parameter so the signature matches the interface, and name it so unused-arg lint does not fail.

What this session actually hit was the opposite import error. A working-tree migration imported `IContextResolver` and passed `context_resolvers=`. The installed package still exports the enricher API:

- `IFastApiContextEnricher` / `IMcpContextEnricher` with `enrich(...)` returning a `{type: value}` dict
- `setup_di(..., context_enrichers=[...])`
- `DI_CONTEXT_ENRICHERS_KEY` (`di_context_enrichers`) and `server._di_context_enrichers`
- `app.state.di_context_enrichers`
- `FakeFastApiContextEnricher` / `FakeMcpContextEnricher`

```
ImportError: cannot import name 'IContextResolver' from 'onestream.utils.di.abstractions'
```

Fix that was applied: restore the migrated files to the committed enricher API (`git checkout --` those paths) so xperiflow matches the installed module. Files that had been migrated: `hosting/integrations/fastapi/enrichers.py`, `fastapi/__init__.py`, `fastmcp/enrichers.py`, `fastmcp/__init__.py`, `fastmcp/lifespan.py`, `fastmcp/wiring.py`, `service/fastapi_app.py`, `service/client/store/cl_service.py`, `app/agentic/agents/forecast/entrypoints/server_entrypoint.py`, `hosting/entrypoints/host.py` (docstring), plus the hosting test helpers and the `test_di_lifespan_from` / `test_prepare_mounted_mcp_server_for_di` / `test_test_mcp` / `test_consumer_integration` assertions.

After the DI files match the installed API, run:

```
pytest xperiflow/source/testv2/hosting/unit/integrations/test_di_lifespan_from.py xperiflow/source/testv2/hosting/unit/integrations/test_prepare_mounted_mcp_server_for_di.py -m unit
```

This session: 29 passed. Fix failures you caused. Do not boil the ocean on unrelated tests.

## Do not commit xperiflow

Leave xperiflow code changes in the working tree. Do not commit or push that repo unless the user asks.
