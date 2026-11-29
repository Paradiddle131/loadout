from test_review_scripts import w, env, base_has  # noqa
from test_plan import plan, lenses_of, REASON, OWNER
def test_none(w):
    w.commit({"cloud/hooks/x.sh": "x\n"})
    for args in (("--depth", "none", "--reason", REASON), ("--depth", "none", "--owner", OWNER), ("--reason", REASON), ("--owner", OWNER)):
        c, p, e = plan(w, *args); print("NONE", args[:2], c, e.strip()[-140:])
def test_floor(w):
    base_has(w, {"REVIEW.md": "## Sensitive\n- `src/g.py` — g; Depth: light\n"})
    w.commit({"src/g.py": "x\n"})
    c, p, e = plan(w); print("FLOOR", c, p.get("tier"), p.get("floor"), e[-200:])
    c, p, e = plan(w, "--depth", "light", "--reason", REASON); print("FLOORL", c, p.get("depth"), lenses_of(p))
