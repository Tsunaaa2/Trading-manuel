"""Teste 7 stratégies simples sur l'Asian box et écrit data/strategie.json pour la page.
Séances : 18h -> 17h New York, bougies 5 min (fichiers data/SYM.json + SYM.b64.txt).
Recherche = tout sauf les 12 derniers mois ; vérification = 12 derniers mois (jamais utilisés pour choisir)."""
import json, base64, sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
N, BOX, R = 276, 72, 1.5
PAR = ZoneInfo("Europe/Paris")
LAST_ENTRY_PARIS = 14  # pas de trade si la box n'est pas cassée avant 14h Paris

def load(sym):
    j = json.load(open(f"data/{sym}.json"))
    a = np.frombuffer(base64.b64decode(open(f"data/{sym}.b64.txt").read()), dtype="<i2").reshape(-1, N, 4).astype(float)
    a[a == -32768] = np.nan
    return j, (a + np.array(j["base"])[:, None, None]) * j["tick"]

def hour_paris(start_min, k):
    t = datetime.fromtimestamp((start_min + 5 * k) * 60, timezone.utc).astimezone(PAR)
    return t.hour + t.minute / 60

def sim(d, k, en, stop, dirn):
    risk = dirn * (en - stop)
    if not risk > 0:
        return None
    tp = en + dirn * R * risk
    for q in range(k + 1, N):
        H, L = d[q, 1], d[q, 2]
        if np.isnan(H):
            continue
        if (L <= stop) if dirn > 0 else (H >= stop):
            return -1.0
        if (H >= tp) if dirn > 0 else (L <= tp):
            return R
    c = d[~np.isnan(d[:, 3]), 3][-1]
    return float(dirn * (c - en) / risk)

def days(sym):
    j, px = load(sym)
    out = []
    hist = []  # (close, high, low, box h) des séances précédentes
    for s in range(len(j["date"])):
        d = px[s]
        bh, bl = np.nanmax(d[:BOX, 1]), np.nanmin(d[:BOX, 2])
        h = bh - bl
        valid = h > 0 and not np.isnan(h)
        cl = d[~np.isnan(d[:, 3]), 3]
        rec = None
        if valid and len(hist) >= 20:
            prev = hist[-20:]
            trend = 1 if prev[-1][0] > np.mean([p[0] for p in prev]) else -1
            med = float(np.median([p[3] for p in prev]))
            pdh, pdl = prev[-1][1], prev[-1][2]
            rec = {"date": j["date"][s], "trend": trend, "rbox": h / med, "first": None}
            k0 = None
            for k in range(BOX, N):
                H, L = d[k, 1], d[k, 2]
                if np.isnan(H):
                    continue
                if H > bh or L < bl:
                    k0 = k
                    rec["first"] = "both" if (H > bh and L < bl) else ("H" if H > bh else "B")
                    break
            if k0 is not None:
                rec["hour"] = hour_paris(j["start"][s], k0)
                if rec["first"] in ("H", "B"):
                    sg = 1 if rec["first"] == "H" else -1
                    lvl, other = (bh, bl) if sg > 0 else (bl, bh)
                    ext = d[k0, 1] if sg > 0 else d[k0, 2]
                    ret = acc = None
                    cnt = 0
                    for k in range(k0, N):
                        C = d[k, 3]
                        if np.isnan(C):
                            continue
                        ext = max(ext, d[k, 1]) if sg > 0 else min(ext, d[k, 2])
                        if ret is None and k - k0 <= 12 and ((C < lvl) if sg > 0 else (C > lvl)):
                            ret = (k, C, ext)
                        cnt = cnt + 1 if ((C > lvl) if sg > 0 else (C < lvl)) else 0
                        if acc is None and cnt >= 3:
                            acc = (k, C)
                    rec["ret1h"] = ret is not None
                    rec["other"] = bool(np.nanmin(d[k0:, 2]) < other) if sg > 0 else bool(np.nanmax(d[k0:, 1]) > other)
                    rec["pd"] = bool(np.nanmax(d[k0:(ret[0] if ret else k0) + 1, 1]) > pdh) if sg > 0 else bool(np.nanmin(d[k0:(ret[0] if ret else k0) + 1, 2]) < pdl)
                    early = rec["hour"] < LAST_ENTRY_PARIS
                    if ret and early:
                        k, C, e = ret
                        rec["fade"] = sim(d, k, C, e + sg * 0.1 * h, -sg)
                        rec["fade_dir"] = -sg
                    if acc and early and hour_paris(j["start"][s], acc[0]) < LAST_ENTRY_PARIS + 2:
                        k, C = acc
                        rec["cont"] = sim(d, k, C, (bh + bl) / 2, sg)
                        rec["cont_dir"] = sg
            out.append(rec)
        if valid and len(cl):
            hist.append((float(cl[-1]), float(np.nanmax(d[:, 1])), float(np.nanmin(d[:, 2])), float(h)))
    return out

STRATS = [
 ("F1", "fade", "Retour dans la box (fade)", lambda r: True, []),
 ("F2", "fade", "Retour dans la box, dans le sens de la tendance", lambda r: r["fade_dir"] == r["trend"], ["Seulement si le trade va dans le sens de la tendance (prix d'hier au-dessus de sa moyenne 20 jours = haussière)."]),
 ("F3", "fade", "Retour dans la box après avoir pris le haut/bas d'hier", lambda r: r["pd"], ["Seulement si la mèche a aussi pris le plus haut d'hier (ou le plus bas d'hier)."]),
 ("F4", "fade", "Retour dans la box, box large", lambda r: r["rbox"] > 1.2, ["Seulement si la box est large (au moins 1,2 fois sa taille habituelle sur 20 jours)."]),
 ("C1", "cont", "Cassure de la box (continuation)", lambda r: True, []),
 ("C2", "cont", "Cassure dans le sens de la tendance", lambda r: r["cont_dir"] == r["trend"], ["Seulement si la cassure va dans le sens de la tendance."]),
 ("C3", "cont", "Cassure d'une box serrée", lambda r: r["rbox"] < 0.8, ["Seulement si la box est serrée (moins de 0,8 fois sa taille habituelle)."]),
]
BASE = {
 "fade": ["Attends que le prix prenne le haut ou le bas de la box asiatique (00h-06h Paris).",
          "Si une bougie 5 min clôture de nouveau DANS la box moins d'1 h après, entre à la clôture de cette bougie, dans le sens du retour (haut pris = vente, bas pris = achat).",
          "Stop : derrière la mèche qui a pris la liquidité, plus 10 % de la hauteur de la box.",
          "Objectif : 1,5 fois le risque (1,5R)."],
 "cont": ["Attends que le prix sorte de la box asiatique (00h-06h Paris).",
          "Entre quand 3 bougies 5 min d'affilée clôturent dehors, dans le sens de la sortie.",
          "Stop : au milieu de la box.",
          "Objectif : 1,5 fois le risque (1,5R)."],
}
NOT = ["Pas de trade si la box n'est pas cassée avant 14h (Paris).",
       "Un seul trade par jour : seulement la première prise de liquidité.",
       "Si ni le stop ni l'objectif ne sont touchés, sors à 23h (Paris)."]

def stats(x):
    x = [v for v in x if v is not None]
    if not x:
        return None
    streak = best = 0
    for v in x:
        streak = streak + 1 if v < 0 else 0
        best = max(best, streak)
    return {"n": len(x), "wr": round(float(np.mean([v > 0 for v in x])), 3), "avg": round(float(np.mean(x)), 3),
            "total": round(float(np.sum(x)), 1), "pertes_max": best}

def market(sym, name):
    rows = days(sym)
    cut = rows[-1]["date"]
    cut = f"{int(cut[:4]) - 1}{cut[4:]}"
    sw = [r for r in rows if r["first"] in ("H", "B")]
    hrs = np.array([r["hour"] for r in sw])
    obs = {"jours": len(rows), "haut": round(float(np.mean([r["first"] == "H" for r in rows])), 3),
           "bas": round(float(np.mean([r["first"] == "B" for r in rows])), 3),
           "avant9": round(float(np.mean(hrs < 9)), 3), "9a14": round(float(np.mean((hrs >= 9) & (hrs < 14))), 3),
           "retour": round(float(np.mean([r["ret1h"] for r in sw])), 3), "autre": round(float(np.mean([r["other"] for r in sw])), 3)}
    res = []
    for code, kind, title, flt, extra in STRATS:
        g = [r for r in sw if kind in r and flt(r)]
        rs, vs = [r[kind] for r in g if r["date"] <= cut], [r[kind] for r in g if r["date"] > cut]
        sR, sV = stats(rs), stats(vs)
        months = max(1, len({r["date"][:7] for r in rows if r["date"] <= cut}))
        if sR:
            sR["par_mois"] = round(sR["n"] / months, 1)
        verdict = "ko"
        if sR and sV and sV["n"] >= 20:
            if sR["wr"] >= .55 and sV["wr"] >= .55 and sR["avg"] > 0 and sV["avg"] > 0:
                verdict = "ok"
            elif sR["avg"] > 0 and sV["avg"] > 0:
                verdict = "moyen"
        res.append({"code": code, "titre": title, "regles": BASE[kind] + extra, "pas": NOT, "recherche": sR,
                    "verif": sV, "verdict": verdict})
    elig = [s for s in res if s["recherche"] and s["recherche"]["n"] >= 50]
    best = max(elig, key=lambda s: s["recherche"]["avg"])  # choisi sur la recherche seulement
    return {"sym": sym, "nom": name, "du": rows[0]["date"], "au": rows[-1]["date"], "coupure": cut,
            "observations": obs, "strategies": res, "retenue": best["code"]}

if __name__ == "__main__":
    mk = [("BTCUSDT", "Bitcoin"), ("ETHUSDT", "Ethereum"), ("US100", "Nasdaq (NQ)"), ("US500", "S&P 500 (ES)"), ("XAUUSD", "Or (GC)")]
    import os
    out = [market(s, n) for s, n in mk if os.path.exists(f"data/{s}.json")]
    json.dump({"cible": {"wr": .55, "R": R}, "marches": out}, open("data/strategie.json", "w"), ensure_ascii=False, indent=1)
    for m in out:
        print(m["nom"], "retenue", m["retenue"], m["observations"])
        for s in m["strategies"]:
            print(" ", s["code"], s["verdict"], s["recherche"], s["verif"])
