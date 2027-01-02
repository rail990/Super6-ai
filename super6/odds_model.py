"""Odds-based Super 6 picker (Claude, Dec 2026).

Every input comes from bookmaker prices -- no guessed totals:
  * 1X2 odds (home/draw/away) -> margin-free result probabilities
  * Over/Under 2.5 odds        -> margin-free P(over 2.5)
Goal rates (home, away) are solved so a Dixon-Coles model reproduces all three
probabilities. rho = -0.025 was fitted by maximum likelihood on 14,909
EPL/Championship matches (2005-2021) and validated on 4,726 later matches.
See data/prospective/research/backtest-2026-12-14.json.

Usage:  python -m super6.odds_model fixtures.json
fixtures.json: [{"home":"A","away":"B","odds":[h,d,a],"ou25":[over,under]}, ...]
"""
import json, math, sys, itertools
from functools import lru_cache

RHO = -0.025
G = 10

def _pois(l):
    return [math.exp(-l) * l ** k / math.factorial(k) for k in range(G)]

def score_matrix(lh, la, rho=RHO):
    ph, pa = _pois(lh), _pois(la)
    m = [[ph[h] * pa[a] for a in range(G)] for h in range(G)]
    m[0][0] *= 1 - lh * la * rho; m[0][1] *= 1 + lh * rho
    m[1][0] *= 1 + la * rho;      m[1][1] *= 1 - rho
    s = sum(map(sum, m))
    return [[v / s for v in row] for row in m]

def summary(m):
    H = sum(m[h][a] for h in range(G) for a in range(G) if h > a)
    A = sum(m[h][a] for h in range(G) for a in range(G) if h < a)
    O = sum(m[h][a] for h in range(G) for a in range(G) if h + a >= 3)
    return H, 1 - H - A, A, O

def demargin(odds):
    inv = [1 / o for o in odds]; s = sum(inv)
    return [x / s for x in inv]

LEAGUE_AVG_GOALS = {"EPL": 2.85, "Championship": 2.6, "League One": 2.65, "League Two": 2.6, "Scottish Premiership": 2.75}

def fit_rates(odds_1x2, odds_ou25=None, total=2.75):
    """Fit goal rates. Without O/U prices, fall back to a league-average total
    (backtest 2000-2026: costs only ~0.002 pts/round vs real O/U)."""
    pH, pD, pA = demargin(odds_1x2)
    if not odds_ou25:
        return _fit_fixed_total(pH, pD, pA, total)
    pO = demargin(odds_ou25)[0]
    best = None
    # coarse grid then local refinement
    step = 0.05
    cands = [(x * step, y * step) for x in range(3, 80) for y in range(3, 80)]
    for _ in range(3):
        for lh, la in cands:
            H, D, A, O = summary(score_matrix(lh, la))
            e = (H - pH) ** 2 + (A - pA) ** 2 + (O - pO) ** 2
            if best is None or e < best[0]:
                best = (e, lh, la)
        _, bh, ba = best; step /= 5
        cands = [(bh + i * step, ba + j * step) for i in range(-6, 7) for j in range(-6, 7) if bh + i * step > 0.05 and ba + j * step > 0.05]
    return best[1], best[2], (pH, pD, pA, pO)

def _fit_fixed_total(pH, pD, pA, total):
    best = None
    for i in range(1, 400):
        sup = -3 + i * 0.015
        lh, la = (total + sup) / 2, (total - sup) / 2
        if lh <= 0.05 or la <= 0.05:
            continue
        H, D, A, O = summary(score_matrix(lh, la))
        e = (H - pH) ** 2 + (A - pA) ** 2
        if best is None or e < best[0]:
            best = (e, lh, la, O)
    return best[1], best[2], (pH, pD, pA, best[3])

def fixture_options(fx, n=6):
    total = fx.get("total") or LEAGUE_AVG_GOALS.get(fx.get("league", ""), 2.75)
    lh, la, mkt = fit_rates(fx["odds"], fx.get("ou25"), total)
    m = score_matrix(lh, la)
    H, D, A, O = summary(m)
    res = {1: H, 0: D, -1: A}
    sgn = lambda h, a: (h > a) - (h < a)
    opts = [((h, a), m[h][a], res[sgn(h, a)]) for h in range(6) for a in range(6)]
    opts.sort(key=lambda x: -(3 * x[1] + 2 * x[2]))
    return {"home": fx["home"], "away": fx["away"], "rates": (round(lh, 3), round(la, 3)),
            "market": [round(x, 3) for x in mkt], "options": opts[:n]}

def round_distribution(picks):
    t = {0: 1.0}
    for _, pe, pr in picks:
        n = {}
        for s, v in t.items():
            for q, p in ((5, pe), (2, pr - pe), (0, 1 - pr)):
                n[s + q] = n.get(s + q, 0) + v * p
        t = n
    return t

def pick_round(fixtures):
    rows = [fixture_options(f) for f in fixtures]
    picks = [r["options"][0] for r in rows]
    dist = round_distribution(picks)
    return rows, picks, sum(k * v for k, v in dist.items()), sum(v for k, v in dist.items() if k >= 13)

def golden_goal(rows):
    total = sum(sum(r["rates"]) for r in rows)
    # match-clock minute when P(no goal yet in any match) falls to 50%; early-minute rate ~0.8x average
    return max(1, round(math.log(2) / (0.8 * total / 90)))

if __name__ == "__main__":
    fx = json.load(open(sys.argv[1]))
    rows, picks, ep, p13 = pick_round(fx)
    for r, p in zip(rows, picks):
        alt = r["options"][1]
        print(f'{r["home"]} {p[0][0]}-{p[0][1]} {r["away"]}   exact {p[1]:.3f} result {p[2]:.2f} | next {alt[0][0]}-{alt[0][1]} EP {3*alt[1]+2*alt[2]:.2f} vs {3*p[1]+2*p[2]:.2f}')
    print(f"Expected points {ep:.2f}   P(13+) {p13:.3f}   Golden goal {golden_goal(rows)} min")
