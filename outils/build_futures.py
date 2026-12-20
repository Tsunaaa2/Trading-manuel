"""Futures Dukascopy (CSV .gz : timestamp ms UTC, open, high, low, close, côté bid) → fichiers mensuels de l'app.
Même format que build_atelier.py (bougies 5 min, float32 O,H,L,C, base64, NaN quand le marché est fermé).
Usage : python build_futures.py FICHIER.csv.gz SYMBOLE"""
import sys, os, json, base64, calendar, numpy as np, pandas as pd
src, sym = sys.argv[1:3]
out = f"data/atelier/{sym}"; os.makedirs(out, exist_ok=True)
df = pd.read_csv(src, compression="gzip")
df.columns = [c.lower() for c in df.columns]
# Dukascopy remplit les heures de marché fermé par des bougies plates au même prix : on les retire
flat = (df.open == df.high) & (df.high == df.low) & (df.low == df.close) & (df.close == df.close.shift())
df = df[~flat]
t = df["timestamp"].astype("int64").values // 1000
X = df[["open", "high", "low", "close"]].values.astype("<f4")
d = pd.to_datetime(t, unit="s", utc=True)
months = []
for ym in sorted(set(d.strftime("%Y-%m"))):
    y, m = int(ym[:4]), int(ym[5:])
    start = calendar.timegm((y, m, 1, 0, 0, 0)); n = calendar.monthrange(y, m)[1] * 288
    arr = np.full((n, 4), np.nan, dtype="<f4"); k = (t - start) // 300; ok = (k >= 0) & (k < n)
    arr[k[ok]] = X[ok]
    open(f"{out}/{ym}.txt", "w").write(base64.b64encode(arr.tobytes()).decode()); months.append(ym)
json.dump({"sym": sym, "months": months}, open(f"{out}/index.json", "w"))
print(sym, len(months), months[0], months[-1])
