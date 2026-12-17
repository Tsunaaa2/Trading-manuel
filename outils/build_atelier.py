"""Fichiers mensuels continus (bougies 5 min, float32 O,H,L,C, base64) pour l'atelier de replay.
Usage : python build_atelier.py DOSSIER_ZIPS_BINANCE SORTIE SYMBOLE"""
import sys, json, zipfile, glob, base64, calendar, numpy as np, pandas as pd
raw, out, sym = sys.argv[1:4]
import os; os.makedirs(f"{out}/{sym}", exist_ok=True)
months = []
for f in sorted(glob.glob(f"{raw}/{sym}-5m-*.zip")):
    ym = f[-11:-4]
    with zipfile.ZipFile(f) as z:
        df = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 1, 2, 3, 4])
    t = df[0].astype("int64").values
    t = np.where(t > 1e14, t // 1000, t) // 1000  # secondes
    y, m = int(ym[:4]), int(ym[5:])
    start = calendar.timegm((y, m, 1, 0, 0, 0))
    n = calendar.monthrange(y, m)[1] * 288
    arr = np.full((n, 4), np.nan, dtype="<f4")
    k = (t - start) // 300
    ok = (k >= 0) & (k < n)
    arr[k[ok]] = df[[1, 2, 3, 4]].values[ok]
    open(f"{out}/{sym}/{ym}.txt", "w").write(base64.b64encode(arr.tobytes()).decode())
    months.append(ym)
json.dump({"sym": sym, "months": months}, open(f"{out}/{sym}/index.json", "w"))
print(sym, len(months), months[0], months[-1])
