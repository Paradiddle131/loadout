import json
from test_review_scripts import w, env, review_file, base_has  # noqa
from test_plan import plan, lenses_of, first_round, verdict, SENSITIVE, VER, REASON, OWNER, COR, owner_round, merge_main

def test_grd1(w, tmp_path):
    first_round(w, tmp_path, {"cloud/hooks/x.sh": "x\n"}, "sensitive", SENSITIVE + [VER], ids=("GRD-1",))
    w.commit({"src/app.py": "x = 2\n"})
    code, p, err = plan(w); print("UNSET", p["depth"], p["round"], lenses_of(p))
    code, p, err = plan(w, "--depth", "light", "--reason", REASON); print("SETR", code, p.get("depth"), p.get("round"), lenses_of(p) if p else err)
    code, p, err = plan(w, "--depth", "light", "--owner", OWNER); print("SETO", code, p.get("depth"), p.get("round"), lenses_of(p) if p else err)

def test_clm1(w, tmp_path):
    base_has(w, {"REVIEW.md": "## Sensitive\n- `ways/**` — practices; lenses: claims-auditor\n"})
    head = w.commit({"ways/x.md": "x\n", "src/app.py": "x = 1\n"})
    code, p, err = plan(w, "--depth", "light", "--reason", REASON); print("FIRST", p["round"], lenses_of(p))
    assert verdict(w, tmp_path, head, lenses_of(p) + [VER], "sensitive", "FAIL", depth="light", effort={x: "medium" for x in lenses_of(p) + [VER]}, extra=("--reason", REASON)).returncode == 0
    w.commit({"src/app.py": "x = 2\n"})
    code, p, err = plan(w, "--depth", "light", "--reason", REASON); print("FIX", code, p["round"], p["tier"], lenses_of(p))

def test_clm2(w, tmp_path):
    head = w.commit({"cloud/hooks/x.sh": "x\n"})
    assert owner_round(w, tmp_path, head, result="PASS").returncode == 0
    cs = w.comments()
    print("HASPLANNED", "planned=correctness-reviewer,guardrail-reviewer,finding-verifier" in cs[-1]["body"])
    cs[-1]["body"] = cs[-1]["body"].replace("planned=correctness-reviewer,guardrail-reviewer,finding-verifier", "planned=correctness-reviewer,finding-verifier")
    (w.fx / "comments.json").write_text(json.dumps(cs))
    merge_main(w)
    d = w.verdict("12", "--tier", "sensitive", "--reviewers", f"{COR}, {VER}", "--reviewed", head, "--file", review_file(tmp_path, head), "--repost", cost=False)
    print("REPOST rc", d.returncode, d.stderr[-300:])

def test_clm3(w):
    base_has(w, {"REVIEW.md": "## Sensitive\n- `src/guard.py` — the guard; lenses: control-prober, leak-hunter\n"})
    w.commit({"src/guard.py": "x = 2\n"})
    for d in ("light", "focused"):
        c, p, e = plan(w, "--depth", d, "--owner", OWNER); print("OWNER", d, c, p.get("depth"), sorted(lenses_of(p)))
    c, p, e = plan(w); print("UNSETNAMED", p["depth"], sorted(lenses_of(p)))
