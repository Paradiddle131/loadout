#!/usr/bin/env bash
# Fails when a plugin skill path holds no skill, or a skill whose name differs from its folder or has no description
# (Claude Code then refuses the whole plugin), or a plugin agent is
# not a read-only review agent with full frontmatter. A broken agent loads silently with every tool, on the
# session's model.
# Usage: bin/check-plugins.sh (run by the pre-commit hook, .githooks/)
set -euo pipefail
cd "$(dirname "$0")/.."
python3 - .claude-plugin/marketplace.json <<'EOF'
import json, pathlib, re, sys
m = json.loads(pathlib.Path(sys.argv[1]).read_text())
REQUIRED = ("name", "description", "tools", "model", "effort")
MODELS = {"sonnet", "opus", "haiku", "fable"}
EFFORTS = {"low", "medium", "high", "xhigh", "max"}
EDITING = {"Edit", "Write", "NotebookEdit"}


def frontmatter(text):
    head = re.match(r"---\n(.*?)\n---\n", text, re.S)
    keys, last = {}, None
    for line in (head.group(1).splitlines() if head else []):
        if (kv := re.match(r"^([A-Za-z]+):[ \t]*(.*?)\s*$", line)):
            last = kv.group(1)
            keys[last] = kv.group(2).strip("'\"")
        elif last and (item := re.match(r"^\s+-\s+(.*?)\s*$", line)):
            keys[last] = (keys[last] + ", " if keys[last] else "") + item.group(1)  # YAML block list
    return keys


bad, agents = [] if m["plugins"] else ["the marketplace lists no plugins"], 0
for p in m["plugins"]:
    root = pathlib.Path(p.get("source", "./"))
    for s in p.get("skills", []):
        d = root / s
        folders = [d] if (d / "SKILL.md").is_file() else sorted(x for x in d.glob("*") if x.is_dir())
        bad += [f"{p['name']}: no skill at {x}" for x in folders if not (x / "SKILL.md").is_file()]
        if not folders:
            bad.append(f"{p['name']}: no skill at {s}")
        for f in [x / "SKILL.md" for x in folders if (x / "SKILL.md").is_file()]:
            keys = frontmatter(f.read_text())
            if keys.get("name") != f.parent.name or not keys.get("description", "").strip():
                bad.append(f"{p['name']}: skill {f.parent} lacks a description or a name matching its folder")
    if not p.get("skills"):
        bad.append(f"{p['name']}: lists no skills")
    listed = p.get("agents")
    files = [root / a for a in ([listed] if isinstance(listed, str) else listed)] if listed else sorted((root / "agents").rglob("*.md"))
    for f in files:
        agents += 1
        text = f.read_text() if f.is_file() else ""
        keys = frontmatter(text)
        why = [f"lacks {k}" for k in REQUIRED if not keys.get(k, "").strip()]
        if ":" in keys.get("name", ""):
            why.append("has a ':' in name")
        model, effort = keys.get("model", ""), keys.get("effort", "")
        if model and model not in MODELS and not re.fullmatch(r"claude-[a-z0-9.-]+", model):
            why.append(f"names model {model!r}")
        if effort and effort not in EFFORTS:
            why.append(f"names effort {effort!r}")
        tools = {re.sub(r"\(.*", "", t).strip() for t in keys.get("tools", "").strip("[]").split(",")}
        if tools & EDITING:
            why.append(f"grants {', '.join(sorted(tools & EDITING))}")
        bad += [f"{p['name']}: agent {f} {w}" for w in why]
if bad:
    print("check-plugins:", *bad, sep="\n  ", file=sys.stderr)
    print("check-plugins: fix the path or the agent in place, or drop it.", file=sys.stderr)
    sys.exit(1)
print(f"check-plugins: {len(m['plugins'])} plugins, every skill path holds a skill, {agents} read-only agents")
EOF
