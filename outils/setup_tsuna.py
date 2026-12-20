"""Le setup de Tsuna, en automatique :
- Structure 4h (gros swings k=5, BOS à la clôture). La jambe du BOS donne le fibo : 1 = départ, 0 = extrême.
- Premium / discount coupés à 0,5. Golden zone = 0,618-0,786 ; silver zone = 0,786-0,886.
- OB : dernière bougie 1h de sens opposé dans la jambe, suivie d'une bougie qui clôture au-delà de son extrême
  (déplacement), dont le corps touche la golden zone. Zone d'attente = le haut/bas de l'OB.
- Quand le prix entre dans l'OB, on attend une confirmation en 15 min :
  A) CHoCH : clôture au-delà du dernier swing 15 min (2 bougies de chaque côté) formé pendant le retour ;
  B) pin bar (mèche ≥ 2 corps et ≥ 60 % de la bougie, dans le sens du trade) puis englobante.
  Entrée à la clôture de la confirmation, stop derrière le plus bas / plus haut depuis l'entrée dans l'OB
  (+ 5 % de la hauteur de l'OB), objectif le 0. Même bougie stop + objectif = perte.
- Annulé si le prix clôture au-delà de l'OB (côté stop) ou casse le 1 avant confirmation, ou après 10 jours.
- Recherche = tout sauf les 12 derniers mois ; vérification = 12 derniers mois. Écrit data/setup.json."""
import sys, json, glob, os
import numpy as np
sys.path.insert(0, "outils")
from strategie import load, resample
from structure_tsuna import legs, htf_dir, dir_at, stats

GOLD, SILV = (0.618, 0.786), (0.786, 0.886)

def find_ob(t1, B1, t_one, t_bos, one, zero, d):
    """OB 1h dans la jambe, corps dans la golden zone, suivi d'un déplacement."""
    leg = zero - one; g_lo, g_hi = sorted((zero - GOLD[0] * leg, zero - GOLD[1] * leg))
    a, b = np.searchsorted(t1, t_one), np.searchsorted(t1, t_bos)
    best = None
    for j in range(a, min(b, len(B1) - 1)):
        o, h, l, c = B1[j]; nx = B1[j + 1]
        opp = c < o if d > 0 else c > o
        disp = nx[3] > h if d > 0 else nx[3] < l
        if opp and disp and max(o, c) >= g_lo and min(o, c) <= g_hi:
            best = (h, l)  # on garde le dernier (le plus proche du BOS)
    return best

def run(sym):
    T, X = load(sym)
    t4, B4 = resample(T, X, 14400); t1, B1 = resample(T, X, 3600); tq, BQ = resample(T, X, 900)
    hd = htf_dir(T, X, 86400, 5)
    out = []
    for (tc, d, st, ib, kind) in legs(t4, B4, 5):
        one = B4[st, 2] if d > 0 else B4[st, 1]
        zero = B4[st:ib + 1, 1].max() if d > 0 else B4[st:ib + 1, 2].min()
        ob = find_ob(t1, B1, t4[st], t4[ib] + 14400, one, zero, d)
        if not ob: continue
        oh, ol = ob; edge = oh if d > 0 else ol; far = ol if d > 0 else oh; hob = oh - ol
        j = np.searchsorted(tq, tc); end = tc + 10 * 86400
        inside = None; ext = None; piv = []; pin = None; res = None
        while j < len(tq) and tq[j] < end:
            o, h, l, c = BQ[j]
            if (d > 0 and l <= one) or (d < 0 and h >= one): break
            if inside is None:
                if (d > 0 and h > zero) or (d < 0 and l < zero): zero = h if d > 0 else l
                if (d > 0 and l <= edge) or (d < 0 and h >= edge): inside = j; ext = l if d > 0 else h
                j += 1; continue
            if (d > 0 and c < far) or (d < 0 and c > far): break  # l'OB lâche
            ext = min(ext, l) if d > 0 else max(ext, h)
            # swings 15 min confirmés pendant le retour (2 bougies de chaque côté)
            k = j - 2
            if k - 2 >= inside - 6:
                w = BQ[k - 2:k + 3]
                if d > 0 and BQ[k, 1] == w[:, 1].max(): piv.append(BQ[k, 1])
                if d < 0 and BQ[k, 2] == w[:, 2].min(): piv.append(BQ[k, 2])
            conf = None
            if piv and ((d > 0 and c > piv[-1]) or (d < 0 and c < piv[-1])): conf = "choch"
            body = abs(c - o); rng = h - l
            if pin is not None and j == pin + 1:
                po, pc = BQ[pin, 0], BQ[pin, 3]
                if (d > 0 and c > o and c >= max(po, pc) and o <= min(po, pc)) or (d < 0 and c < o and c <= min(po, pc) and o >= max(po, pc)):
                    conf = conf or "pin"
            wick = (min(o, c) - l) if d > 0 else (h - max(o, c))
            pin = j if rng > 0 and wick >= 2 * body and wick >= 0.6 * rng else pin
            if conf:
                e = c; s = ext - 0.05 * hob * d
                risk = abs(e - s)
                if risk <= 0 or (d > 0 and zero <= e) or (d < 0 and zero >= e): break
                rr = abs(zero - e) / risk; r = None; q = j
                while q + 1 < len(tq):
                    q += 1; hh, ll = BQ[q, 1], BQ[q, 2]
                    if (d > 0 and ll <= s) or (d < 0 and hh >= s): r = -1.0; break
                    if (d > 0 and hh >= zero) or (d < 0 and ll <= zero): r = rr; break
                if r is not None:
                    c20 = B4[max(0, ib - 20):ib + 1, 3]; er = abs(c20[-1] - c20[0]) / max(np.abs(np.diff(c20)).sum(), 1e-9)
                    out.append({"t": int(tq[j]), "d": d, "conf": conf, "al": int(dir_at(hd, tq[j]) == d), "er": round(float(er), 2),
                                "r": round(r, 3), "rr": round(rr, 2), "jours": round((tq[q] - tq[j]) / 86400, 1)})
                break
            j += 1
    return out, int(T[-1])

if __name__ == "__main__":
    syms = sys.argv[1:] or sorted(os.path.basename(d) for d in glob.glob("data/atelier/*") if os.path.isdir(d))
    res = {"zones": {"golden": GOLD, "silver": SILV}, "marches": {}}
    for sym in syms:
        tr, tend = run(sym); cut = tend - 365 * 86400; m = {}
        for name, f in (("tout", lambda x: True), ("choch", lambda x: x["conf"] == "choch"), ("pin", lambda x: x["conf"] == "pin"),
                        ("avec 1D", lambda x: x["al"] == 1), ("contre 1D", lambda x: x["al"] == 0),
                        ("propre", lambda x: x["er"] >= .3), ("haché", lambda x: x["er"] < .3)):
            sel = [x for x in tr if f(x)]
            m[name] = {"recherche": stats([x for x in sel if x["t"] < cut]), "verif": stats([x for x in sel if x["t"] >= cut])}
            print(sym, f"{name:10s}", m[name]["recherche"], "|", m[name]["verif"])
        res["marches"][sym] = {"stats": m, "trades": [[x["t"], x["d"], x["conf"], x["al"], x["er"], x["r"], x["rr"]] for x in tr], "coupure": cut}
    json.dump(res, open("data/setup.json", "w"), ensure_ascii=False)
