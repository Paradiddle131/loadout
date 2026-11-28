from test_plan import *  # noqa
from test_plan import plan, lenses_of, verdict, first_round, post, crafted, fail_output, COR, CLM, VER, SENSITIVE
from test_review_scripts import World, w  # noqa


def test_rewrite_after_fail(w, tmp_path):
    sha = first_round(w, tmp_path, {"src/app.py": "x = 11\n"}, "standard", [COR, VER])
    w.commit({"src/app.py": "totally new approach\n" * 50, "src/new_module.py": "def f(): pass\n"})
    code, p, err = plan(w)
    print("REWRITE", p.get("round"), lenses_of(p) if p else None, p.get("verifier"), p.get("planned"), err)


def test_sensitive_path_added_after_standard_fail(w, tmp_path):
    first_round(w, tmp_path, {"src/app.py": "x = 11\n"}, "standard", [COR, VER])
    w.commit({"cloud/hooks/x.sh": "x\n"})
    code, p, err = plan(w)
    print("ADDSENS", code, p.get("tier"), p.get("round"), lenses_of(p) if p else None, err)


def test_untrusted_fail(w, tmp_path):
    sha = w.commit({"src/app.py": "x = 11\n"})
    post(w, crafted(sha, sha, fail_output(sha), tmp=tmp_path), assoc="NONE")
    w.commit({"src/app.py": "x = 12\n"})
    code, p, err = plan(w)
    print("UNTRUSTED", p.get("round"), lenses_of(p), p.get("verifier"))


def test_edited_fail(w, tmp_path):
    sha = w.commit({"src/app.py": "x = 11\n"})
    post(w, crafted(sha, sha, fail_output(sha), tmp=tmp_path), edited=True)
    w.commit({"src/app.py": "x = 12\n"})
    code, p, err = plan(w)
    print("EDITED", p.get("round"), lenses_of(p), p.get("verifier"))


def test_routine_record_for_standard(w, tmp_path):
    sha = w.commit({"src/app.py": "x = 11\n"})
    post(w, crafted(sha, sha, fail_output(sha), tmp=tmp_path, tier="routine", depth="light"))
    w.commit({"src/app.py": "x = 12\n"})
    code, p, err = plan(w)
    print("LOWTIER", p.get("round"), lenses_of(p), p.get("verifier"))


def test_lower_depth_fail(w, tmp_path):
    sha = first_round(w, tmp_path, {"src/app.py": "x = 11\n"}, "standard", [COR, VER])
    w.commit({"src/app.py": "x = 12\n"})
    code, p, err = plan(w, "--depth", "focused")
    print("LOWDEPTH", p.get("round"), lenses_of(p), p.get("verifier"))


def test_full_after_full_fail(w, tmp_path):
    sha = w.commit({"src/app.py": "x = 11\n"})
    assert verdict(w, tmp_path, sha, [COR, VER], "standard", "FAIL", depth="full").returncode == 0
    w.commit({"src/app.py": "x = 12\n"})
    code, p, err = plan(w, "--depth", "full")
    print("FULL", p.get("round"), lenses_of(p), p.get("verifier"))


def test_sensitive_record_change_now_standard(w, tmp_path):
    first_round(w, tmp_path, {"cloud/hooks/x.sh": "x\n", "src/app.py": "x\n"}, "sensitive", SENSITIVE + [VER])
    import subprocess
    subprocess.run(["git", "rm", "-q", "cloud/hooks/x.sh"], cwd=w.repo, check=True)
    subprocess.run(["git", "commit", "-qm", "rm"], cwd=w.repo, check=True, env=w.env)
    code, p, err = plan(w)
    print("SENS2STD", code, p.get("tier"), p.get("round"), lenses_of(p) if p else None, p.get("verifier"), err[-300:])
