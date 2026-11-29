from test_review_scripts import w, env, review_file, base_has  # noqa
from test_plan import plan, lenses_of, first_round, SENSITIVE, VER, OWNER
def test_grd1(w, tmp_path):
    first_round(w, tmp_path, {"cloud/hooks/x.sh": "x\n"}, "sensitive", SENSITIVE + [VER], ids=("GRD-1",))
    w.commit({"src/app.py": "x = 2\n"})
    code, p, err = plan(w); print("UNSET", p["depth"], p["round"], lenses_of(p))
    code, p, err = plan(w, "--depth", "light", "--reason", "test-only change: adds two plan cases and touches no script"); print("SETR", code, err[-200:])
    code, p, err = plan(w, "--depth", "light", "--owner", OWNER); print("SETO", code, p.get("depth"), p.get("round"), lenses_of(p) if p else err)
def test_clm3(w):
    base_has(w, {"REVIEW.md": "## Sensitive\n- `src/guard.py` — the guard; lenses: control-prober, leak-hunter\n"})
    w.commit({"src/guard.py": "x = 2\n"})
    c, p, e = plan(w, "--depth", "light", "--owner", OWNER); print("OWNER light", c, p.get("depth"), sorted(lenses_of(p)))
