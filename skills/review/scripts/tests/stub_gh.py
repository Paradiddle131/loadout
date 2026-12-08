#!/usr/bin/env python3
"""A stub `gh api` for the review scripts' and the merge guard's tests, answering from files in $STUB_DIR.

pr.json answers `pulls/<n>`, pulls.json `pulls?...`, branches.json ({name: sha}) `branches/<name>`, comments.json
the PR's comments (a POST appends one by OWNER). calls.jsonl logs every call. STUB_FAIL=<text> fails a matching call.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

d = Path(os.environ["STUB_DIR"])
args = sys.argv[2:] if sys.argv[1:2] == ["api"] else sys.exit(f"stub gh: only `gh api`, got {sys.argv[1:]}")
method, fields, jq, ep, i = None, {}, None, "", 0
while i < len(args):
    a = args[i]
    if a in ("-X", "-f", "-F", "--jq"):
        if a == "-X":
            method = args[i + 1]
        elif a == "--jq":
            jq = args[i + 1]
        else:
            k, v = args[i + 1].split("=", 1)
            fields[k] = Path(v[1:]).read_text() if a == "-F" and v.startswith("@") else v
        i += 2
    else:
        ep, i = a, i + 1
method = method or ("POST" if fields else "GET")
with (d / "calls.jsonl").open("a") as log:
    log.write(json.dumps({"method": method, "endpoint": ep, "fields": fields}) + "\n")
if os.environ.get("STUB_FAIL") and os.environ["STUB_FAIL"] in ep:
    sys.exit("gh: Server Error (HTTP 502)")


def load(name: str, default: object) -> object:
    p = d / name
    return json.loads(p.read_text()) if p.exists() else default


comments = load("comments.json", [])
if method == "POST" and re.search(r"/issues/\d+/comments$", ep):
    n = len(comments)
    out: object = {"id": 1000 + n, "body": fields["body"], "author_association": "OWNER",
                   "created_at": f"2000-01-01T00:{n:02d}:00Z", "updated_at": f"2000-01-01T00:{n:02d}:00Z",
                   "html_url": f"https://github.com/example-owner/example-repo/pull/1#issuecomment-{1000 + n}"}
    (d / "comments.json").write_text(json.dumps([*comments, out]))
elif re.search(r"/issues/\d+/comments\?", ep):
    q = dict(kv.split("=", 1) for kv in ep.split("?", 1)[1].split("&"))
    per, page = int(q.get("per_page", 30)), int(q.get("page", 1))
    out = comments[(page - 1) * per: page * per]
elif "/pulls?" in ep:
    out = load("pulls.json", [])
elif re.search(r"/pulls/\d+$", ep):
    out = load("pr.json", {})
elif m := re.search(r"/branches/([^/?]+)$", ep):
    sha = load("branches.json", {}).get(m.group(1)) or sys.exit("gh: Branch not found (HTTP 404)")
    out = {"name": m.group(1), "commit": {"sha": sha}}
else:
    sys.exit(f"stub gh: no route for {method} {ep}")
text = json.dumps(out)
if jq:
    text = subprocess.run(["jq", "-r", jq], input=text, capture_output=True, text=True, check=True).stdout
print(text.rstrip("\n"))
