#!/bin/bash
# Setup for Claude Code on the web, run by the environment's Setup field with the target repo's name
# (cloud/README.md has the guarded line). It runs as root before Claude Code starts. Its result is cached
# as a snapshot, so the stamp in ~/.claude/cloud-setup.stamp lets the session-start hook re-run it when the
# clone's copy changes. Snapshots keep files, not processes: point into the clones, never copy. Must exit 0.
# Usage: bash cloud/setup.sh [target-repo-name]
set -u
TARGET=${1:-}
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
CLOUD="$ROOT/cloud"
# CLOUD_ROOTS overrides where clones are searched (for tests).
find_clone() {
  find ${CLOUD_ROOTS:-/home/user /root /workspace} -maxdepth 3 -type d -name "$1" 2>/dev/null |
    while read -r d; do [ -d "$d/.git" ] && echo "$d" && break; done
}
REPO=$([ -n "$TARGET" ] && find_clone "$TARGET")
echo "collection: $ROOT  target ${TARGET:-none}: ${REPO:-MISSING}"

bash "$CLOUD/memory.sh"

# 2. Plugins: the directory marketplace reads this clone, so a merged change reaches the next session.
if command -v claude >/dev/null; then
  market=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["name"])' "$ROOT/.claude-plugin/marketplace.json")
  # A snapshot may hold marketplaces from an older setup (a renamed one, or a repo gone): drop them and their plugins.
  claude plugin marketplace list --json 2>/dev/null | python3 -c '
import json, os, sys
root, market = sys.argv[1], sys.argv[2]
for m in json.load(sys.stdin):
    path = m.get("path") or ""
    if m.get("source") == "directory" and m["name"] != market and (path == root or not os.path.isdir(path)):
        print(m["name"])' "$ROOT" "$market" | while read -r stale; do
    claude plugin list --json 2>/dev/null | python3 -c 'import json,sys; [print(p["id"]) for p in json.load(sys.stdin) if p.get("id","").endswith("@"+sys.argv[1])]' "$stale" |
      while read -r id; do claude plugin uninstall "$id" >/dev/null 2>&1; done
    claude plugin marketplace remove "$stale" >/dev/null 2>&1 && echo "plugins: removed stale marketplace $stale"
  done
  claude plugin marketplace add "$ROOT" >/dev/null 2>&1 || echo "plugins: marketplace add FAILED"
  listed=$(python3 -c 'import json,sys; print(" ".join(p["name"] for p in json.load(open(sys.argv[1]))["plugins"]))' "$ROOT/.claude-plugin/marketplace.json")
  # Install every listed plugin; uninstall one of this marketplace that the list no longer holds.
  for p in $listed; do
    claude plugin install "$p@$market" >/dev/null 2>&1 || echo "plugins: $p FAILED"
  done
  claude plugin list --json 2>/dev/null | python3 -c '
import json, sys
market, listed = sys.argv[1], sys.argv[2].split()
for p in json.load(sys.stdin):
    name, _, m = p.get("id", "").rpartition("@")
    if m == market and name not in listed:
        print(p["id"])' "$market" "$listed" | while read -r id; do
    claude plugin uninstall "$id" >/dev/null 2>&1 && echo "plugins: removed $id, no longer listed"
  done
  echo "plugins: $(claude plugin list 2>/dev/null | grep -c "@$market") from $market"
  # A plugin can install yet fail to load a part: report every load error.
  claude plugin list --json 2>/dev/null | python3 -c '
import json, sys
for p in json.load(sys.stdin):
    for e in p.get("errors") or []:
        print("plugins: %s: %s" % (p["id"], e))'

  # Third-party plugins: cloud/plugins.txt, each cloned at its pinned tag.
  while read -r name url tag post; do
    case "$name" in ''|'#'*) continue;; esac
    dir="$HOME/.local/share/$name"
    if ! git -C "$dir" tag --points-at HEAD 2>/dev/null | grep -qx "$tag"; then
      rm -rf "$dir" && git -c advice.detachedHead=false clone -q --depth 1 --branch "$tag" "$url" "$dir" ||
        { echo "$name: clone of $tag FAILED"; continue; }
    fi
    claude plugin marketplace add "$dir" >/dev/null 2>&1 || echo "$name: marketplace add FAILED"
    claude plugin install "$name@$name" >/dev/null 2>&1 && echo "$name: $tag" || echo "$name: install FAILED"
    if [ -n "$post" ]; then (cd "$dir" && sh -c "$post" >/dev/null 2>&1) || echo "$name: $post FAILED"; fi
  done < "$CLOUD/plugins.txt"
else
  echo "plugins: claude CLI not found; read skills from the clone by path"
fi

# 3. Settings: no `attribution` key. Register hooks/settings-hooks.json in user settings, replacing any clone's
#    earlier copy; drop hooks whose script is gone.
python3 - "$CLOUD" <<'EOF'
import json, os, pathlib, shlex, sys
cloud, raw = sys.argv[1], pathlib.Path(sys.argv[1], "hooks/settings-hooks.json").read_text()
load = lambda root: json.loads(raw.replace("${CLOUD}", root))["hooks"]
ours = load(cloud)
own = tuple(shlex.split(h["command"])[1] for ms in load("/cloud").values() for m in ms for h in m["hooks"])  # any clone's
p = pathlib.Path.home() / ".claude/settings.json"
s = json.loads(p.read_text()) if p.exists() and p.read_text().strip() else {}
if s.get("attribution") == {"commit": "", "pr": "", "sessionUrl": False}:
    del s["attribution"]
def alive(h):
    words = shlex.split(h.get("command", ""))
    scripts = [w for w in words[1:2] if w.startswith("/")]
    return not scripts or (os.path.exists(scripts[0]) and not scripts[0].endswith(own))
hooks = s.setdefault("hooks", {})
for event, matchers in list(hooks.items()):
    for m in matchers:
        m["hooks"] = [h for h in m.get("hooks", []) if alive(h)]
    hooks[event] = [m for m in matchers if m["hooks"]]
for event, matchers in ours.items():
    hooks.setdefault(event, []).extend(matchers)
s["hooks"] = {e: ms for e, ms in hooks.items() if ms}
p.parent.mkdir(parents=True, exist_ok=True)
p.write_text(json.dumps(s, indent=2) + "\n")
EOF

# 3a. Project threads run no hooks, plugin or settings: the guards also run as PATH shims (cloud/shim.sh).
mkdir -p ~/.local/bin
for t in gh gcloud bq gsutil; do
  [ -e ~/.local/bin/$t ] && [ ! -L ~/.local/bin/$t ] && { echo "shim: ~/.local/bin/$t is a real file; $t unguarded"; continue; }
  ln -sfn "$CLOUD/shim.sh" ~/.local/bin/$t
done

# 3b. gitleaks for the pre-commit secret scan, pinned and checksum-checked.
GITLEAKS_VERSION=8.21.2 GITLEAKS_SHA256=5bc41815076e6ed6ef8fbecc9d9b75bcae31f39029ceb55da08086315316e3ba
if ! ~/.local/bin/gitleaks version 2>/dev/null | grep -qx "$GITLEAKS_VERSION"; then
  tgz=$(mktemp) && curl -fsSL -o "$tgz" "https://github.com/gitleaks/gitleaks/releases/download/v$GITLEAKS_VERSION/gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz" &&
    echo "$GITLEAKS_SHA256  $tgz" | sha256sum -c --quiet && mkdir -p ~/.local/bin && tar -xzf "$tgz" -C ~/.local/bin gitleaks &&
    echo "gitleaks: $GITLEAKS_VERSION" || echo "gitleaks: install FAILED"
  rm -f "$tgz"
fi

# 3c. A local code graph for each clone beside this one that checks in a spannercg.json (the tool's project
#     config): the pinned spannercg CLI and its MCP server, run through cloud/codegraph.sh, which keeps them local
#     (a SQLite index per clone, no Spanner instance). The session-start hook builds the index. Registered in user
#     scope and in the .mcp.json of the clones' parent, where sessions start: a project thread loads no user scope.
SPANNERCG_VERSION=0.1.19
TOP=$(dirname "$ROOT")
mcp_here() {  # $1 on|off: spannercg in $TOP/.mcp.json, approved in $TOP/.claude/settings.local.json
  python3 - "$TOP" "$ROOT/cloud/codegraph.sh" "$1" <<'PY'
import json, pathlib, sys
top, cmd, on = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3] == "on"
for path, key, value in [(top / ".mcp.json", "mcpServers", {"command": cmd, "args": ["serve", "--mcp"]}),
                         (top / ".claude/settings.local.json", "enabledMcpjsonServers", None)]:
    d = json.loads(path.read_text() or "{}") if path.exists() else {}
    got = d.get(key) or ({} if value else [])
    if value:
        got = {k: v for k, v in got.items() if k != "spannercg"} | ({"spannercg": value} if on else {})
    else:
        got = [n for n in got if n != "spannercg"] + (["spannercg"] if on else [])
    d = d | {key: got} if got else {k: v for k, v in d.items() if k != key}
    if d:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(d, indent=2) + "\n")
    elif path.exists():
        path.unlink()
PY
  [ $? = 0 ] || echo "spannercg: project scope FAILED"
}
if ! ls "$TOP"/*/spannercg.json >/dev/null 2>&1; then
  mcp_here off
  command -v claude >/dev/null && claude mcp remove -s user spannercg >/dev/null 2>&1 && echo "spannercg: removed (no clone opts in)"
elif command -v npm >/dev/null && command -v claude >/dev/null; then
  [ "$(spannercg --version 2>/dev/null)" = "$SPANNERCG_VERSION" ] ||
    npm i -g --silent --ignore-scripts "@google-cloud/spannercg@$SPANNERCG_VERSION" >/dev/null 2>&1 || echo "spannercg: install FAILED"
  claude mcp remove -s user spannercg >/dev/null 2>&1
  claude mcp add -s user spannercg -- "$ROOT/cloud/codegraph.sh" serve --mcp >/dev/null 2>&1 || echo "spannercg: mcp add FAILED"
  mcp_here on
  echo "spannercg: $(spannercg --version 2>/dev/null || echo missing)"
fi

# 4. The target, for the session-start hook (multi-repo sessions skip repo hooks).
[ -n "$REPO" ] && echo "$REPO" > ~/.claude/cloud-target

# 5. Docker Hub rate-limits anonymous pulls (429): use Google's mirror. A running dockerd rereads it on SIGHUP.
if command -v dockerd >/dev/null && [ "$(id -u)" = 0 ] && [ ! -f /etc/docker/daemon.json ]; then
  mkdir -p /etc/docker
  echo '{"registry-mirrors": ["https://mirror.gcr.io"]}' > /etc/docker/daemon.json
  pid=$(cat /var/run/docker.pid 2>/dev/null) && kill -HUP "$pid" 2>/dev/null && echo "docker: mirror reloaded"
fi

# 6. The target's own setup, if it has one (tools only it needs).
if [ -n "$REPO" ] && [ -f "$REPO/docs/agents/cloud-setup.local.sh" ]; then
  bash "$REPO/docs/agents/cloud-setup.local.sh" "$REPO" || echo "target setup: FAILED"
fi

# 7. The stamp; keep its inputs in step with setup_stamp in cloud/hooks/session-start.sh.
cat "$CLOUD/setup.sh" "$CLOUD/plugins.txt" "$CLOUD/hooks/settings-hooks.json" ${REPO:+"$REPO/docs/agents/cloud-setup.local.sh"} \
  "$(dirname "$ROOT")"/*/spannercg.json 2>/dev/null |
  sha256sum | cut -d' ' -f1 > ~/.claude/cloud-setup.stamp

# 8. Run the session-start hook now: a project thread never fires it, and a session started without this setup heals.
if [ -z "${CLOUD_SETUP_REFRESH:-}" ]; then
  bash "$CLOUD/hooks/session-start.sh" </dev/null
  [ -z "${CLAUDECODE:-}" ] || echo "cloud setup: healed this session; read skills from the clone by path until the next session"
fi

echo "cloud setup: done"
exit 0
