#!/usr/bin/env bash
# bash port of os-test-ui scripts/stack.ps1 (up|down) for the Linux cloud VM.
# usage: stack.sh up <name> <worktree> <port> <run-dir> [backend]   |   stack.sh down <name> <worktree> <run-dir>
# Plain-HTTP `next dev` per worktree in its own tmux session (os-<name>); writes .env.local; edits then restores the mapping fixture.
# Differences from stack.ps1: tmux instead of Start-Process, process env passed explicitly (the VM injects NEXTAUTH_URL/BACKEND_URL/AZURE_STORAGE_*
# which would beat .env.local), no .env copy from a main checkout (not needed, .env.local is enough), no Windows port probing.
# Without a .env, AUTH_SECRET comes from here: a local 64-hex value in .env.local, kept across ups, exported to next dev too.
set -euo pipefail
ACTION=${1:?up|down}; NAME=${2:?name}
TMUX=tmux; [ -f /exec-daemon/tmux.portal.conf ] && TMUX="tmux -f /exec-daemon/tmux.portal.conf"
MAPPING=dev-fixtures/application-backend-mapping.json
APP=OneStream_AISDevelopment_v930 # pragma: allowlist secret
NODE24=$(ls -d "$HOME"/.nvm/versions/node/v24.* 2>/dev/null | sort -V | tail -1) || NODE24=
if [ "$ACTION" = down ]; then
  WT=${3:?worktree}
  $TMUX kill-session -t "=os-$NAME" 2>/dev/null || true # pragma: allowlist secret
  PORT=$(cat "${4:?run}/stack/$NAME.port" 2>/dev/null || true); [ -n "$PORT" ] && pkill -f "next dev -p $PORT" 2>/dev/null || true # pragma: allowlist secret
  git -C "$WT" checkout -- $MAPPING; rm -f "$4/stack/$NAME.port"; echo "$NAME: stopped; mapping restored"; exit 0
fi
WT=${3:?worktree}; PORT=${4:?port}; RUN=${5:?run}; BACKEND=${6:-http://127.0.0.1:11177}
[ -n "$NODE24" ] || { echo "no Node 24 under ~/.nvm/versions/node; run: nvm install 24"; exit 1; }
mkdir -p "$RUN/stack"
if (exec 3<>"/dev/tcp/127.0.0.1/$PORT") 2>/dev/null; then echo "port $PORT busy"; exit 1; fi
[ -d "$WT/node_modules" ] || { echo "no node_modules in $WT"; exit 1; }
# Every page 500s with "Missing required environment variable: AUTH_SECRET" without one.
AUTH_SECRET=$( { sed -n 's/^AUTH_SECRET=//p' "$WT/.env.local" 2>/dev/null || true; } | tail -1)  # pragma: allowlist secret
[ ${#AUTH_SECRET} -ge 32 ] || AUTH_SECRET=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
cat > "$WT/.env.local" <<ENV
USE_DEV_AUTH=true # pragma: allowlist secret
NEXTAUTH_URL=http://localhost:$PORT/api/auth
AUTH_SECRET=$AUTH_SECRET
BACKEND_URL=$BACKEND
DASH_BASE_URL=http://127.0.0.1:11177
NEXT_PUBLIC_ASSET_PREFIX=
ENV
python3 - "$WT/$MAPPING" "$APP" "$BACKEND" <<'PY'
import json, sys
p, app, be = sys.argv[1:4]
d = json.load(open(p)); d["mappings"].setdefault(app, {})["backendUrl"] = be
open(p, "w").write(json.dumps(d, indent=2) + "\n")
PY
echo "$PORT" > "$RUN/stack/$NAME.port"
git -C "$WT" update-index --skip-worktree AGENTS.md 2>/dev/null || true # pragma: allowlist secret
# A .next left by an earlier run can leave /login reloading forever (blank page, endless "Fast Refresh rebuilding"); the cost is one cold compile.
rm -rf "$WT/.next"
$TMUX kill-session -t "=os-$NAME" 2>/dev/null || true # pragma: allowlist secret
$TMUX new-session -d -s "os-$NAME" -c "$WT" -- bash -l
cat > "$RUN/stack/$NAME.run.sh" <<RUNSH
cd $WT
export PATH=$NODE24/bin:\$PATH
unset AZURE_STORAGE_CONNECTION_STRING AZURE_STORAGE_ACCOUNT_NAME AZURE_STORAGE_CONTAINER
export AUTH_SECRET=\$(sed -n 's/^AUTH_SECRET=//p' $WT/.env.local | tail -1)
export USE_DEV_AUTH=true NEXTAUTH_URL=http://localhost:$PORT/api/auth BACKEND_URL=$BACKEND DASH_BASE_URL=http://127.0.0.1:11177 NEXT_PUBLIC_ASSET_PREFIX= # pragma: allowlist secret
until npx next dev -p $PORT; do sleep 2; done 2>&1 | tee $RUN/stack/$NAME.log
RUNSH
$TMUX send-keys -t "os-$NAME:0.0" "bash $RUN/stack/$NAME.run.sh" C-m
for i in $(seq 100); do
  sleep 3
  curl -s -m 30 "http://localhost:$PORT/api/health" -o /dev/null -w '%{http_code}' 2>/dev/null | grep -q '^200$' && { echo "$NAME: up on http://localhost:$PORT"; exit 0; }
done
echo "$NAME: no health in 300s"; tail -20 "$RUN/stack/$NAME.log"; exit 1
