"""Asian box : teste quelques stratégies simples, avec la structure de marché comme contexte.
Lit les bougies 5 min continues de data/atelier/SYM/AAAA-MM.txt et écrit data/strategie.json.
- Séance : 18h -> 17h New York. Box : 18h -> 00h New York (00h -> 06h Paris).
- Structure (connue à 00h New York, sans regarder le futur) : swings fractals (2 bougies de chaque côté) en 1h et 4h.
- Recherche = tout sauf les 12 derniers mois ; vérification = 12 derniers mois, jamais utilisés pour choisir."""
import json, base64, glob, os, calendar
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import numpy as np

NY, PAR = ZoneInfo("America/New_York"), ZoneInfo("Europe/Paris")
N, BOX, R = 276, 72, 1.5
LAST_ENTRY_PARIS = 14

def load(sym):
    T, X = [], []
    for f in sorted(glob.glob(f"data/atelier/{sym}/[0-9][0-9][0-9][0-9]-[0-9][0-9].txt")):
        ym = os.path.basename(f)[:7]
        a = np.frombuffer(base64.b64decode(open(f).read()), dtype="<f4").reshape(-1, 4).astype(float)
        st = calendar.timegm((int(ym[:4]), int(ym[5:]), 1, 0, 0, 0))
        T.append(st + 300 * np.arange(len(a))); X.append(a)
    T, X = np.concatenate(T), np.concatenate(X)
    ok = ~np.isnan(X[:, 0])
    return T[ok], X[ok]

def resample(T, X, sec):
    k = T // sec
    idx = np.flatnonzero(np.diff(k, prepend=k[0] - 1))
    o = X[idx, 0]; h = np.maximum.reduceat(X[:, 1], idx); l = np.minimum.reduceat(X[:, 2], idx)
    c = X[np.append(idx[1:], len(X)) - 1, 3]
    return k[idx] * sec, np.stack([o, h, l, c], 1)

def structure(t, B, sec, upto):
    """Structure connue à `upto` (bougies fermées seulement, swing confirmé 2 bougies après)."""
    n = np.searchsorted(t, upto - sec, side="right")  # bougies fermées avant upto
    if n < 30:
        return None
    H, L, C = B[:n, 1], B[:n, 2], B[:n, 3]
    sh = [i for i in range(max(2, n - 120), n - 2) if H[i] == H[i - 2:i + 3].max()]
    sl = [i for i in range(max(2, n - 120), n - 2) if L[i] == L[i - 2:i + 3].min()]
    if len(sh) < 2 or len(sl) < 2:
        return None
    hh, hl = H[sh[-1]] > H[sh[-2]], L[sl[-1]] > L[sl[-2]]
    trend = "H" if hh and hl else "B" if (not hh and not hl) else "R"
    # dernier BOS / CHoCH : clôture au-delà du dernier swing confirmé
    ev, last_dir = None, None
    swh = swl = None; i_h = i_l = 0
    for i in range(max(2, n - 120), n):
        while i_h < len(sh) and sh[i_h] + 2 <= i: swh = H[sh[i_h]]; i_h += 1
        while i_l < len(sl) and sl[i_l] + 2 <= i: swl = L[sl[i_l]]; i_l += 1
        d = 1 if (swh is not None and C[i] > swh) else -1 if (swl is not None and C[i] < swl) else 0
        if d:
            ev = ("BOS" if last_dir == d else "CHoCH") + (" haussier" if d > 0 else " baissier")
            last_dir = d
            if d > 0: swh = None
            else: swl = None
    pdz = "P" if C[-1] > (H[sh[-1]] + L[sl[-1]]) / 2 else "D"
    return {"t": trend, "ev": ev or "aucun", "pd": pdz, "sh": [int(i) for i in sh[-4:]], "sl": [int(i) for i in sl[-4:]]}

def sessions(T, X):
    pos = {int(t): i for i, t in enumerate(T)}
    d0 = datetime.fromtimestamp(T[0], timezone.utc).astimezone(NY).date() + timedelta(days=1)
    d1 = datetime.fromtimestamp(T[-1], timezone.utc).astimezone(NY).date()
    d = d0
    while d <= d1:
        if d.weekday() < 5:
            p = d - timedelta(days=1)
            st = int(datetime(p.year, p.month, p.day, 18, tzinfo=NY).timestamp())
            idx = [pos.get(st + 300 * k, -1) for k in range(N)]
            if sum(i >= 0 for i in idx) >= N * 0.75 and sum(i >= 0 for i in idx[:BOX]) >= BOX * 0.5:
                arr = np.full((N, 4), np.nan)
                for k, i in enumerate(idx):
                    if i >= 0: arr[k] = X[i]
                yield d.isoformat(), st, arr
        d += timedelta(days=1)

def hour_paris(t):
    x = datetime.fromtimestamp(t, timezone.utc).astimezone(PAR)
    return x.hour + x.minute / 60

def sim(d, k, en, stop, dirn):
    risk = dirn * (en - stop)
    if not risk > 0: return None, None
    tp = en + dirn * R * risk
    for q in range(k + 1, N):
        H, L = d[q, 1], d[q, 2]
        if np.isnan(H): continue
        if (L <= stop) if dirn > 0 else (H >= stop): return -1.0, q
        if (H >= tp) if dirn > 0 else (L <= tp): return R, q
    last = np.flatnonzero(~np.isnan(d[:, 3]))[-1]
    return float(dirn * (d[last, 3] - en) / risk), int(last)

STOPS = {"fade": {"serré": 0.0, "normal": 0.1, "large": 0.5}, "cont": {"serré": 0.25, "normal": 0.5, "large": 1.0}}

def days(sym):
    T, X = load(sym)
    t1, B1 = resample(T, X, 3600); t4, B4 = resample(T, X, 14400)
    out = []
    for date, st, d in sessions(T, X):
        t0 = st + BOX * 300
        s1, s4 = structure(t1, B1, 3600, t0), structure(t4, B4, 14400, t0)
        if not s1 or not s4: continue
        bh, bl = np.nanmax(d[:BOX, 1]), np.nanmin(d[:BOX, 2]); h = bh - bl
        if not h > 0: continue
        r = {"date": date, "st": st, "s1": s1, "s4": s4, "first": None, "trades": {}}
        k0 = next((k for k in range(BOX, N) if not np.isnan(d[k, 1]) and (d[k, 1] > bh or d[k, 2] < bl)), None)
        if k0 is not None:
            H, L = d[k0, 1], d[k0, 2]
            r["first"] = "both" if (H > bh and L < bl) else ("H" if H > bh else "B")
            r["hour"] = hour_paris(st + 300 * k0)
        if r["first"] in ("H", "B"):
            sg = 1 if r["first"] == "H" else -1
            lvl, other = (bh, bl) if sg > 0 else (bl, bh)
            ext = d[k0, 1] if sg > 0 else d[k0, 2]
            ret = acc = None; cnt = 0
            for k in range(k0, N):
                C = d[k, 3]
                if np.isnan(C): continue
                ext = max(ext, d[k, 1]) if sg > 0 else min(ext, d[k, 2])
                if ret is None and k - k0 <= 12 and ((C < lvl) if sg > 0 else (C > lvl)): ret = (k, C, ext)
                cnt = cnt + 1 if ((C > lvl) if sg > 0 else (C < lvl)) else 0
                if acc is None and cnt >= 3: acc = (k, C)
            r["ret1h"] = ret is not None
            r["other"] = bool(np.nanmin(d[k0:, 2]) < other) if sg > 0 else bool(np.nanmax(d[k0:, 1]) > other)
            early = r["hour"] < LAST_ENTRY_PARIS
            if ret and early:
                k, C, e = ret
                for nm, m in STOPS["fade"].items():
                    res, kx = sim(d, k, C, e + sg * m * h, -sg)
                    if res is not None: r["trades"][("fade", nm)] = (res, -sg, k, float(C), float(e + sg * m * h), kx)
            if acc and early and hour_paris(st + 300 * acc[0]) < LAST_ENTRY_PARIS + 2:
                k, C = acc
                for nm, m in STOPS["cont"].items():
                    stop = lvl - sg * m * h
                    res, kx = sim(d, k, C, stop, sg)
                    if res is not None: r["trades"][("cont", nm)] = (res, sg, k, float(C), float(stop), kx)
        r["box"] = (float(bh), float(bl)); r["d"] = d
        out.append(r)
    return out, (t1, B1)

KIND = {"fade": "Retour dans la box (fade)", "cont": "Cassure de la box (continuation)"}
RULES = {"fade": ["Attends que le prix prenne le haut ou le bas de la box asiatique (00h-06h Paris).",
                  "Si une bougie 5 min clôture de nouveau DANS la box moins d'1 h après, entre à sa clôture, dans le sens du retour (haut pris = vente, bas pris = achat)."],
         "cont": ["Attends que le prix sorte de la box asiatique (00h-06h Paris).",
                  "Entre quand 3 bougies 5 min d'affilée clôturent dehors, dans le sens de la sortie."]}
STOPTXT = {("fade", "serré"): "Stop juste derrière la mèche qui a pris la liquidité.",
           ("fade", "normal"): "Stop derrière la mèche, plus 10 % de la hauteur de la box.",
           ("fade", "large"): "Stop derrière la mèche, plus la moitié de la hauteur de la box.",
           ("cont", "serré"): "Stop à un quart de la box, côté intérieur.",
           ("cont", "normal"): "Stop au milieu de la box.",
           ("cont", "large"): "Stop de l'autre côté de la box."}
NOT = ["Pas de trade si la box n'est pas cassée avant 14h (Paris).",
       "Un seul trade par jour : seulement la première prise de liquidité.",
       "Si ni le stop ni l'objectif ne sont touchés, sors à 23h (Paris)."]
TR = {"H": "haussière", "B": "baissière", "R": "en range"}

def condition_filters():
    yield ("tout", "Tous les jours", lambda r, dirn: True)
    yield ("avec4h", "Dans le sens de la structure 4h", lambda r, dirn: r["s4"]["t"] == ("H" if dirn > 0 else "B"))
    yield ("contre4h", "Contre la structure 4h", lambda r, dirn: r["s4"]["t"] == ("B" if dirn > 0 else "H"))
    yield ("range4h", "Structure 4h en range", lambda r, dirn: r["s4"]["t"] == "R")
    yield ("avec1h", "Dans le sens de la structure 1h", lambda r, dirn: r["s1"]["t"] == ("H" if dirn > 0 else "B"))
    yield ("zone", "Achat en discount / vente en premium (4h)", lambda r, dirn: r["s4"]["pd"] == ("D" if dirn > 0 else "P"))
    yield ("choch", "Juste après un CHoCH 1h dans le sens du trade", lambda r, dirn: r["s1"]["ev"] == ("CHoCH haussier" if dirn > 0 else "CHoCH baissier"))

def stats(x):
    x = [v for v in x if v is not None]
    if not x: return None
    streak = best = 0
    for v in x:
        streak = streak + 1 if v < 0 else 0; best = max(best, streak)
    return {"n": len(x), "wr": round(float(np.mean([v > 0 for v in x])), 3), "avg": round(float(np.mean(x)), 3),
            "total": round(float(np.sum(x)), 1), "pertes_max": best}

def verdict(sR, sV):
    if not (sR and sV and sV["n"] >= 15): return "ko"
    if sR["wr"] >= .55 and sV["wr"] >= .55 and sR["avg"] > 0 and sV["avg"] > 0: return "ok"
    if sR["avg"] > 0 and sV["avg"] > 0: return "moyen"
    return "ko"

def example(r, tr, h1):
    t1, B1 = h1; res, dirn, k, en, stop, kx = tr
    d = r["d"]; st = r["st"]
    # 1h : 36 h avant la box + la séance
    a = np.searchsorted(t1, st - 36 * 3600); b = np.searchsorted(t1, st + N * 300)
    bars = [[int(t1[i]), *[round(float(v), 6) for v in B1[i]]] for i in range(a, b)]
    sw = []
    for i in range(a + 2, b - 2):
        if B1[i, 1] == B1[i - 2:i + 3, 1].max(): sw.append([int(t1[i]), round(float(B1[i, 1]), 6), "h"])
        if B1[i, 2] == B1[i - 2:i + 3, 2].min(): sw.append([int(t1[i]), round(float(B1[i, 2]), 6), "l"])
    return {"date": r["date"], "res": res, "sens": dirn, "bars": bars, "swings": sw, "box": [st, st + BOX * 300, *r["box"]],
            "entree": [st + 300 * k, en], "stop": stop, "obj": en + dirn * R * abs(en - stop), "sortie": st + 300 * kx,
            "s4": r["s4"]["t"], "s1": r["s1"]["t"], "ev": r["s1"]["ev"], "pd": r["s4"]["pd"]}

def market(sym, name):
    rows, h1 = days(sym)
    cut = rows[-1]["date"]; cut = f"{int(cut[:4]) - 1}{cut[4:]}"
    sw = [r for r in rows if r["first"] in ("H", "B")]
    hrs = np.array([r["hour"] for r in sw])
    obs = {"jours": len(rows), "haut": round(float(np.mean([r["first"] == "H" for r in rows])), 3),
           "bas": round(float(np.mean([r["first"] == "B" for r in rows])), 3),
           "avant9": round(float(np.mean(hrs < 9)), 3), "9a14": round(float(np.mean((hrs >= 9) & (hrs < 14))), 3),
           "retour": round(float(np.mean([r["ret1h"] for r in sw])), 3), "autre": round(float(np.mean([r["other"] for r in sw])), 3)}
    # structure : sur les jours avec prise du haut, % retour selon structure 4h
    struct_obs = []
    for code, lab in (("H", "haussière"), ("B", "baissière"), ("R", "en range")):
        g = [r for r in sw if r["s4"]["t"] == code]
        if g: struct_obs.append({"s4": lab, "jours": len(g), "autre": round(float(np.mean([r["other"] for r in g])), 3),
                                 "haut": round(float(np.mean([r["first"] == "H" for r in g])), 3)})
    months = max(1, len({r["date"][:7] for r in rows if r["date"] <= cut}))
    combos = []
    for kind in ("fade", "cont"):
        for stop in STOPS[kind]:
            for fc, flab, flt in condition_filters():
                g = [(r, r["trades"][(kind, stop)]) for r in sw if (kind, stop) in r["trades"] and flt(r, r["trades"][(kind, stop)][1])]
                sR = stats([tr[0] for r, tr in g if r["date"] <= cut]); sV = stats([tr[0] for r, tr in g if r["date"] > cut])
                if sR: sR["par_mois"] = round(sR["n"] / months, 1)
                combos.append({"kind": kind, "stop": stop, "cond": fc, "cond_txt": flab, "recherche": sR, "verif": sV,
                               "verdict": verdict(sR, sV), "_g": g})
    elig = [c for c in combos if c["recherche"] and c["recherche"]["n"] >= 60]
    best = max(elig, key=lambda c: c["recherche"]["avg"])  # choisi sur la recherche seulement
    gv = [(r, tr) for r, tr in best["_g"] if r["date"] > cut] or best["_g"]
    wins = [x for x in gv if x[1][0] > 0][-2:]; losses = [x for x in gv if x[1][0] < 0][-2:]
    ex = [example(r, tr, h1) for r, tr in wins + losses]
    for c in combos: c.pop("_g")
    bestc = {**best, "titre": KIND[best["kind"]], "regles": RULES[best["kind"]] + [STOPTXT[(best["kind"], best["stop"])], "Objectif : 1,5 fois le risque (1,5R)."]
             + ([] if best["cond"] == "tout" else [f"Seulement : {best['cond_txt'].lower()}."]), "pas": NOT, "exemples": ex}
    return {"sym": sym, "nom": name, "du": rows[0]["date"], "au": rows[-1]["date"], "coupure": cut, "observations": obs,
            "structure": struct_obs, "retenue": bestc, "combos": combos, "testees": len(elig)}

if __name__ == "__main__":
    mk = [("US100", "Nasdaq (NQ)"), ("US500", "S&P 500 (ES)"), ("XAUUSD", "Or (GC)"), ("BTCUSDT", "Bitcoin"), ("ETHUSDT", "Ethereum")]
    out = [market(s, n) for s, n in mk if os.path.isdir(f"data/atelier/{s}")]
    json.dump({"cible": {"wr": .55, "R": R}, "marches": out}, open("data/strategie.json", "w"), ensure_ascii=False, separators=(",", ":"))
    for m in out:
        b = m["retenue"]
        print(m["nom"], m["testees"], "retenue:", b["kind"], b["stop"], b["cond"], b["verdict"], b["recherche"], b["verif"])
        for c in sorted(m["combos"], key=lambda c: -(c["verif"] or {"avg": -9})["avg"])[:4]:
            print("   top verif:", c["kind"], c["stop"], c["cond"], c["verdict"], c["recherche"], c["verif"])
