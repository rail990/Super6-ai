"""Run the live model on two odds sources side by side: median of all books
('main', the picks Steve enters) and sharp books only ('sharp', tracked for
comparison). Started Round 26, Dec 2026."""
from super6 import odds_model as om

def both(fixtures):
    out = {}
    rows, picks, ep, p13 = om.pick_round(fixtures)
    out["main"] = {"picks": [list(p[0]) for p in picks], "ep": round(ep, 3), "p13": round(p13, 4)}
    sfx = [{**f, **f["sharp"]} if f.get("sharp") else f for f in fixtures]
    rows, picks, ep, p13 = om.pick_round(sfx)
    out["sharp"] = {"picks": [list(p[0]) for p in picks], "ep": round(ep, 3), "p13": round(p13, 4),
                    "fallback_to_main": [f["home"] for f in fixtures if not f.get("sharp")]}
    return out

def score(pick, actual):
    s = lambda x: (x[0] > x[1]) - (x[0] < x[1])
    return 5 if tuple(pick) == tuple(actual) else (2 if s(pick) == s(actual) else 0)
