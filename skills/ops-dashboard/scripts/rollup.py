"""Roll raw daily rows into the day, week and month files a dashboard page reads.

    python3 rollup.py <spec.json> <raw dir> <out dir>

spec.json holds "dim" (the row field to split by) and "measures": {name: {kind: path}}.
Kinds: sum, mean, max, last, count, rate ([passed, judged] or {p, n}), quantile ({hist, q}).
"""
import collections, datetime as dt, json, math, pathlib, sys

# Days and weeks older than the page ever draws are dropped, so the files stay bounded.
KEEP = {"day": 130, "week": 110, "month": 0}
BUCKET = 1.02  # histogram bucket i holds values in [1.02**i, 1.02**(i+1))


def get(row, path):
    for k in path.split("."):
        row = row.get(k) if isinstance(row, dict) else None
    return row


def num(v):
    """A list counts its items, an object sums its values, text parses."""
    if isinstance(v, (list, dict)):
        return len(v) if isinstance(v, list) else sum(map(num, v.values()))
    return float(v) if isinstance(v, str) else v


def wilson(k, n, z=1.96):
    p = k / n; den = 1 + z * z / n; c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, round(c - h, 4)), min(1.0, round(c + h, 4))


def aggregate(rows, measures):
    out = {"n": len(rows)}
    for name, m in measures.items():
        (kind, arg), = m.items()
        if kind == "rate":
            if isinstance(arg, dict):  # only a share and its count are recorded
                n = sum(get(r, arg["n"]) or 0 for r in rows); k = round(sum((get(r, arg["p"]) or 0) * (get(r, arg["n"]) or 0) for r in rows))
            else:
                n = sum(get(r, arg[1]) or 0 for r in rows); k = sum(get(r, arg[0]) or 0 for r in rows)
            out[name] = round(k / n, 4) if n else None
            out[name + "_lo"], out[name + "_hi"] = wilson(k, n) if n else (None, None)
        elif kind == "quantile":  # percentiles merge only through histograms, never by averaging
            hist = collections.Counter()
            for r in rows:
                hist.update({int(i): c for i, c in (get(r, arg["hist"]) or {}).items()})
            seen, total, out[name] = 0, sum(hist.values()), None
            for i in sorted(hist):
                seen += hist[i]
                if seen >= arg["q"] * total:
                    out[name] = round(BUCKET ** (i + 0.5), 3)
                    break
        else:
            vals = [num(v) for r in rows if (v := get(r, arg)) is not None]
            pick = {"sum": lambda: round(sum(vals), 4), "mean": lambda: round(sum(vals) / len(vals), 4),
                    "max": lambda: max(vals), "last": lambda: vals[-1], "count": lambda: len(vals)}[kind]
            out[name] = pick() if vals else None
    return out


def period(day, grain):
    d = dt.date.fromisoformat(day)
    return {"day": d, "week": d - dt.timedelta(d.weekday()), "month": d.replace(day=1)}[grain].isoformat()


def main(spec_path, raw_dir, out_dir):
    spec = json.loads(pathlib.Path(spec_path).read_text())
    rows = []
    for f in sorted(pathlib.Path(raw_dir).glob("*.json")):
        x = json.loads(f.read_text())
        rows += x if isinstance(x, list) else [x]
    groups = collections.defaultdict(list)
    for r in sorted(rows, key=lambda r: r["day"]):
        groups[r.get(spec.get("dim"), "")].append(r)
    out = pathlib.Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    for grain, keep in KEEP.items():
        recs = []
        for g, rs in groups.items():
            per = collections.OrderedDict()
            for r in rs:
                per.setdefault(period(r["day"], grain), []).append(r)
            mine = [{"t": t, "dim": g, **aggregate(p, spec["measures"])} for t, p in per.items()]
            recs += mine[-keep:] if keep else mine
        (out / f"{grain}.json").write_text(json.dumps(recs, separators=(",", ":")))


if __name__ == "__main__":
    main(*sys.argv[1:4])
