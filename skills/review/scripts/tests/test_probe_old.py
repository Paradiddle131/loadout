from test_plan import plan, base_has
from test_review_scripts import World, w, env  # noqa: F401
def test_old(w: World) -> None:
    base_has(w, {"REVIEW.md": "Depth: full\n\n## Sensitive\n- `src/**` — app; lenses: data-reviewer; waivable\n"})
    w.commit({"src/a.py": "x\n"})
    code, p, err = plan(w)
    print("OLD", code, p["tier"] if "tier" in p else p.get("tier"), p["floor"], p.get("planned"), err.strip()[-120:])
