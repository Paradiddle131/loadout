from test_scripts import *  # noqa
from test_scripts import waits, item, comment, run


def test_p_cor1(stub):
    d = waits(stub, [item(5, "needs-owner", pr=True)],
              {5: [comment("2026-01-11T00:00:00Z", "Worker report: ran the local verify, 12 passed.")]})
    print("COR1", d.returncode, repr(d.stdout))


def test_p_cor2(stub):
    d = waits(stub, [item(6, "needs-owner", pr=True)],
              {6: [comment("2026-01-11T00:00:00Z", "Go with B."),
                   comment("2026-01-11T01:00:00Z", "🤖 Gates: success\n<!-- loadout:gates sha=abc state=success -->")]})
    print("COR2", d.returncode, repr(d.stdout))


def test_p_grd1(stub):
    d = waits(stub, [item(1, "needs-owner"), item(2, "needs-owner")],
              {1: [comment("2026-01-11T00:00:00Z", "🤖 Owner's answer still pending: which exporter, A or B?")],
               2: [comment("2026-01-11T00:00:00Z", "🤖 The owner's answer is needed on the exporter before this resumes.")]})
    print("GRD1", d.returncode, repr(d.stdout))


def test_p_trim2(stub):
    waits(stub, [item(1, "needs-owner"), item(2, "blocked")], {1: [comment("2026-01-11T00:00:00Z", "Go with B.")]})
    f = run("stale_waits.sh", env={**stub, "STUB_FAIL_ON": "dependencies"})
    print("TRIM2", f.returncode, repr(f.stdout), repr(f.stderr))
