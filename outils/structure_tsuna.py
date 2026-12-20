"""Méthode de Tsuna en automatique : gros swings, BOS à la clôture, fibo sur la jambe du BOS, entrée dans 0,618-0,886.
- Structure sur l'UT haute (4h par défaut) : pivots confirmés k bougies après (pas de regard vers le futur).
  BOS = clôture au-delà du dernier pivot non cassé dans le sens de la tendance ; CHoCH = clôture au-delà de l'extrême protégé.
- Jambe : 1 = extrême protégé (départ de la jambe), 0 = plus haut/plus bas atteint depuis. Elle s'allonge tant que
  l'ordre n'est pas rempli ; annulée si le 1 est cassé.
- Entrée : ordre limite au niveau fibo choisi (ou sur le haut/bas de l'OB s'il est dans 0,618-0,886), suivi en 1h.
  Stop : derrière le 1 (+2 % de la jambe). Objectif : le 0. Même bougie stop + objectif = perte.
- Recherche = tout sauf les 12 derniers mois ; vérification = 12 derniers mois."""
import sys, json
import numpy as np
sys.path.insert(0, "outils")
from strategie import load, resample

def pivots(H, L, k):
    n = len(H); ph = np.zeros(n, bool); pl = np.zeros(n, bool)
    for i in range(k, n - k):
        ph[i] = H[i] == H[i - k:i + k + 1].max(); pl[i] = L[i] == L[i - k:i + k + 1].min()
    return ph, pl

def legs(t4, B4, k):
    """Liste des BOS : (t_confirmation, sens, i_départ, i_bos) avec l'état connu à la clôture de la bougie i_bos."""
    O, H, L, C = B4.T; n = len(C); ph, pl = pivots(H, L, k)
    out = []; d = 0; lvl_h = lvl_l = None; ih = il = None; prot = None
    for i in range(k, n):
        j = i - k  # pivot confirmé maintenant
        if ph[j]: lvl_h, ih = H[j], j
        if pl[j]: lvl_l, il = L[j], j
        if lvl_h is not None and C[i] > lvl_h:
            s = ih if il is None or ih is None else min(ih, il)
            st = int(np.argmin(L[ih:i + 1]) + ih)  # creux de la jambe entre le pivot cassé et le BOS
            kind = "BOS" if d == 1 else "CHoCH"; d = 1
            out.append((int(t4[i]) + (t4[1] - t4[0]), 1, st, i, kind)); lvl_h = None
        elif lvl_l is not None and C[i] < lvl_l:
            st = int(np.argmax(H[il:i + 1]) + il)
            kind = "BOS" if d == -1 else "CHoCH"; d = -1
            out.append((int(t4[i]) + (t4[1] - t4[0]), -1, st, i, kind)); lvl_l = None
    return out

def ob_level(B4, st, i, d):
    """OB : dernière bougie de sens opposé avant le départ de l'impulsion (autour du 1). Renvoie son bord d'entrée."""
    O, H, L, C = B4.T
    for j in range(st, max(st - 6, -1), -1):
        if (d > 0 and C[j] < O[j]) or (d < 0 and C[j] > O[j]):
            return H[j] if d > 0 else L[j]
    return None

def run(sym, k=5, sec=14400, entree=0.705, only="all", ob=False):
    T, X = load(sym)
    t4, B4 = resample(T, X, sec); t1, B1 = resample(T, X, 3600)
    trades = []
    for (tc, d, st, ib, kind) in legs(t4, B4, k):
        if only != "all" and kind != only: continue
        one = B4[st, 2] if d > 0 else B4[st, 1]
        zero = B4[st:ib + 1, 1].max() if d > 0 else B4[st:ib + 1, 2].min()
        j = np.searchsorted(t1, tc); filled = None
        obl = ob_level(B4, st, ib, d) if ob else None
        # drapeaux du contexte, connus à la confirmation du BOS
        ob0 = ob_level(B4, st, ib, d); leg0 = zero - one
        f_ob = ob0 is not None and leg0 != 0 and 0.618 <= (zero - ob0) / leg0 <= 0.886
        f_lq = False
        for q in range(max(3, st - 60), st - 2):
            w = B4[q - 3:q + 4]
            if d > 0 and B4[q, 2] == w[:, 2].min() and one < B4[q, 2]: f_lq = True; break
            if d < 0 and B4[q, 1] == w[:, 1].max() and one > B4[q, 1]: f_lq = True; break
        c = B4[max(0, ib - 20):ib + 1, 3]
        er = abs(c[-1] - c[0]) / max(np.abs(np.diff(c)).sum(), 1e-9)
        while j < len(t1):
            h, l = B1[j, 1], B1[j, 2]
            leg = zero - one
            lvl = zero - entree * leg if not ob else obl
            if ob and (obl is None or not (0.618 <= (zero - obl) / leg <= 0.886)): break
            stop = one - 0.02 * leg
            if (d > 0 and l <= one) or (d < 0 and h >= one): break  # 1 cassé avant entrée
            if (d > 0 and l <= lvl) or (d < 0 and h >= lvl):
                filled = (j, lvl, stop, zero); break
            if (d > 0 and h > zero) or (d < 0 and l < zero): zero = h if d > 0 else l
            if t1[j] - tc > 20 * 86400: break  # 20 jours max
            j += 1
        if not filled: continue
        j, e, s, z = filled; risk = abs(e - s); res = None; jj = j
        if (d > 0 and B1[j, 2] <= s) or (d < 0 and B1[j, 1] >= s): res = -1.0
        while res is None and jj + 1 < len(t1):
            jj += 1; h, l = B1[jj, 1], B1[jj, 2]
            hs = (d > 0 and l <= s) or (d < 0 and h >= s); ht = (d > 0 and h >= z) or (d < 0 and l <= z)
            if hs: res = -1.0
            elif ht: res = abs(z - e) / risk
        if res is None: continue
        trades.append({"t": int(t1[j]), "d": d, "kind": kind, "ob": int(f_ob), "lq": int(f_lq), "er": round(float(er), 2), "r": round(res, 3), "rr": round(abs(z - e) / risk, 2), "jours": round((t1[jj] - t1[j]) / 86400, 1)})
    return trades, int(T[-1])

def stats(tr):
    if not tr: return {"n": 0}
    r = np.array([x["r"] for x in tr]); w = r > 0; s = 0; m = 0
    for x in r: s = s + 1 if x < 0 else 0; m = max(m, s)
    return {"n": len(r), "wr": round(float(w.mean()), 3), "avg": round(float(r.mean()), 3), "total": round(float(r.sum()), 1), "rr": round(float(np.mean([x["rr"] for x in tr])), 2), "pertes_max": m, "jours": round(float(np.median([x["jours"] for x in tr])), 1)}

def htf_dir(T, X, sec, k):
    """Sens du dernier BOS/CHoCH de l'UT supérieure, connu à chaque instant : liste triée (t_confirmation, sens)."""
    t, B = resample(T, X, sec)
    return [(x[0], x[1]) for x in legs(t, B, k)]

def dir_at(hd, ts):
    i = np.searchsorted([x[0] for x in hd], ts, side="right") - 1
    return hd[i][1] if i >= 0 else 0

if __name__ == "__main__":
    import glob, os
    out = {"note": "Méthode de Tsuna en automatique (gros swings k=5, BOS à la clôture, fibo, stop derrière le 1 + 2 %, objectif le 0).", "marches": {}}
    syms = [s for s in sys.argv[1:]] or sorted(os.path.basename(d) for d in glob.glob("data/atelier/*") if os.path.isdir(d))
    for sym in syms:
        T, X = load(sym); res = {}
        for ut, sec, hsec in (("1h", 3600, 14400), ("4h", 14400, 86400)):
            hd = htf_dir(T, X, hsec, 5)
            for ent in (0.618, 0.705, 0.786):
                tr, tend = run(sym, 5, sec, ent)
                cut = tend - 365 * 86400
                for x in tr: x["al"] = int(dir_at(hd, x["t"]) == x["d"])
                for al, lab in ((None, "tout"), (1, "avec"), (0, "contre")):
                    sel = [x for x in tr if al is None or x["al"] == al]
                    res[f"{ut}|{ent}|{lab}"] = {"recherche": stats([x for x in sel if x["t"] < cut]), "verif": stats([x for x in sel if x["t"] >= cut])}
                if ent == 0.786:
                    out.setdefault("trades", {}).setdefault(sym, {})[ut] = {"coupure": int(cut), "t": [[x["t"], x["d"], x["al"], x["ob"], x["lq"], x["er"], x["r"]] for x in tr]}
                print(sym, ut, ent, res[f"{ut}|{ent}|avec"], res[f"{ut}|{ent}|contre"])
        out["marches"][sym] = res
    json.dump(out, open("data/methode.json", "w"), ensure_ascii=False, default=float)
