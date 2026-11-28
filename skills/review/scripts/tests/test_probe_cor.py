import pytest
from pathlib import Path
from test_plan import *  # noqa
from test_review_scripts import World, w, env  # noqa

NAMES = ["src/app.py", "src/my app.py", "src/café.py", "src/a\tb.py", "src/q\"x.py"]

@pytest.mark.parametrize("name", NAMES)
def test_probe_name(w, tmp_path, name):
    sha = w.commit({name: "x = 11\n"})
    assert verdict(w, tmp_path, sha, [COR, VER], "standard", "FAIL").returncode == 0
    w.commit({name: "x = 12\n"})
    code, p, err = plan(w)
    print(name, code, p.get("round"), lenses_of(p) if p else None, err[-300:])
    assert code == 0 and (p["round"], lenses_of(p), p["verifier"]) == ("fix", [], VER), (p, err)

def test_probe_binary(w, tmp_path):
    p_ = w.repo / "src/blob.bin"; p_.parent.mkdir(parents=True, exist_ok=True); p_.write_bytes(b"\0\1\2")
    sha = w.commit({})
    assert verdict(w, tmp_path, sha, [COR, VER], "standard", "FAIL").returncode == 0
    p_.write_bytes(b"\0\1\3"); w.commit({})
    code, p, err = plan(w)
    assert code == 0 and (p["round"], lenses_of(p)) == ("fix", []), (p, err)

def test_probe_empty_new(w, tmp_path):
    sha = w.commit({"src/new.py": ""})
    assert verdict(w, tmp_path, sha, [COR, VER], "standard", "FAIL").returncode == 0
    w.commit({"src/new.py": "x = 1\n"})
    code, p, err = plan(w)
    print("empty", p.get("round"), lenses_of(p))
