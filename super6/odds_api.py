"""Pull 1X2 + over/under 2.5 prices from The Odds API for a Super 6 round.

Key is read from $ODDS_API_KEY or ~/.secrets/odds_api_key (never committed).
Usage: python -m super6.odds_api "Home v Away" ... > fixtures.json
       then: python -m super6.odds_model fixtures.json
Each call to /odds costs credits (markets x regions); free plan = 500/month.
"""
import json, os, statistics, sys, urllib.request, urllib.parse

BASE = "https://api.the-odds-api.com/v4"
SPORTS = ["soccer_epl", "soccer_efl_champ", "soccer_england_league1", "soccer_england_league2",
          "soccer_spl", "soccer_fa_cup", "soccer_uefa_champs_league", "soccer_uefa_europa_league"]
LEAGUE = {"soccer_epl": "EPL", "soccer_efl_champ": "Championship", "soccer_england_league1": "League One",
          "soccer_england_league2": "League Two", "soccer_spl": "Scottish Premiership"}

def key():
    k = os.environ.get("ODDS_API_KEY")
    if not k:
        with open(os.path.expanduser("~/.secrets/odds_api_key")) as f:
            k = f.read().strip()
    return k

def get(path, **params):
    params["apiKey"] = key()
    with urllib.request.urlopen(f"{BASE}{path}?{urllib.parse.urlencode(params)}", timeout=30) as r:
        print(f"credits remaining: {r.headers.get('x-requests-remaining')}", file=sys.stderr)
        return json.load(r)

ALIASES = {"mancity": "manchestercity", "manutd": "manchesterunited", "manunited": "manchesterunited",
           "spurs": "tottenhamhotspur", "tottenham": "tottenhamhotspur", "nottmforest": "nottinghamforest",
           "forest": "nottinghamforest", "wolves": "wolverhamptonwanderers", "brighton": "brightonandhovealbion",
           "westham": "westhamunited", "newcastle": "newcastleunited", "leeds": "leedsunited",
           "sheffutd": "sheffieldunited", "sheffwed": "sheffieldwednesday", "qpr": "queensparkrangers",
           "westbrom": "westbromwichalbion", "psg": "parissaintgermain", "inter": "intermilan"}

def norm(s):
    k = "".join(c for c in s.lower() if c.isalnum())
    k = ALIASES.get(k, k)
    return k[:-2] if k.endswith("fc") and len(k) > 4 else k

def match(name, wanted):
    a, b = [norm(x) for x in wanted.replace(" vs ", " v ").split(" v ")]
    h, w = norm(name[0]), norm(name[1])
    return (a in h or h in a) and (b in w or w in b)

SHARP = {"pinnacle", "betfair_ex_uk", "betfair_ex_eu", "matchbook", "smarkets"}

def consensus(event, only=None):
    """Median prices across books (or only the named books)."""
    H, D, A, O, U = [], [], [], [], []
    for bk in event.get("bookmakers", []):
        if only and bk["key"] not in only:
            continue
        for m in bk["markets"]:
            if m["key"] == "h2h":
                p = {o["name"]: o["price"] for o in m["outcomes"]}
                if event["home_team"] in p and event["away_team"] in p and "Draw" in p:
                    H.append(p[event["home_team"]]); D.append(p["Draw"]); A.append(p[event["away_team"]])
            if m["key"] == "totals":
                o = {(x["name"], x.get("point")): x["price"] for x in m["outcomes"]}
                if ("Over", 2.5) in o and ("Under", 2.5) in o:
                    O.append(o[("Over", 2.5)]); U.append(o[("Under", 2.5)])
    med = lambda v: round(statistics.median(v), 3) if v else None
    return {"odds": [med(H), med(D), med(A)], "ou25": [med(O), med(U)] if O else None, "books": len(H)}

def round_fixtures(wanted, sports=SPORTS):
    out = {}
    for sp in sports:
        try:
            events = get(f"/sports/{sp}/odds", regions="uk,eu", markets="h2h,totals", oddsFormat="decimal")
        except Exception as e:
            print(f"{sp}: {e}", file=sys.stderr); continue
        for ev in events:
            for w in wanted:
                if w not in out and match((ev["home_team"], ev["away_team"]), w):
                    c = consensus(ev)
                    sh = consensus(ev, SHARP)
                    if sh["books"] and sh["ou25"]:
                        c["sharp"] = {"odds": sh["odds"], "ou25": sh["ou25"], "books": sh["books"],
                                      "names": sorted(b["key"] for b in ev["bookmakers"] if b["key"] in SHARP)}
                    out[w] = {"home": ev["home_team"], "away": ev["away_team"], "kickoff": ev["commence_time"],
                              "league": LEAGUE.get(sp, ""), **c}
        if len(out) == len(wanted):
            break
    missing = [w for w in wanted if w not in out]
    if missing:
        print("NOT FOUND:", missing, file=sys.stderr)
    return [out[w] for w in wanted if w in out]

if __name__ == "__main__":
    json.dump(round_fixtures(sys.argv[1:]), sys.stdout, indent=2)
