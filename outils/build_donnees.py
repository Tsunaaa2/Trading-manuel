"""Construit les fichiers de séances (18h New York -> 17h New York, bougies 5 min) pour la page Asian box."""
import sys, json, zipfile, glob, numpy as np, pandas as pd
from zoneinfo import ZoneInfo
NY = ZoneInfo("America/New_York")
raw, out, sym, name, tick = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], float(sys.argv[5])
N = 276  # 23 h x 12 bougies
frames = []
for f in sorted(glob.glob(f"{raw}/{sym}-5m-*.zip")):
    with zipfile.ZipFile(f) as z:
        df = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 1, 2, 3, 4])
    t = df[0].astype("int64")
    t = np.where(t > 1e14, t // 1000, t)  # µs -> ms (Binance 2025+)
    df[0] = t
    frames.append(df)
df = pd.concat(frames).drop_duplicates(0).sort_values(0)
tmin = (df[0].values // 60000).astype(np.int64)
o, h, l, c = (df[i].values for i in (1, 2, 3, 4))
pos = {int(m): i for i, m in enumerate(tmin)}
d0 = pd.Timestamp(tmin[0] * 60000, unit="ms", tz="UTC").tz_convert(NY).normalize().date()
d1 = pd.Timestamp(tmin[-1] * 60000, unit="ms", tz="UTC").tz_convert(NY).normalize().date()
dates, starts, bases, blocks, clipped = [], [], [], [], 0
for d in pd.date_range(d0, d1, freq="D"):
    if d.weekday() >= 5:
        continue
    prev = (d - pd.Timedelta(days=1)).date()
    st = pd.Timestamp(prev.year, prev.month, prev.day, 18, tz=NY)
    sm = int(st.tz_convert("UTC").timestamp() // 60)
    idx = [pos.get(sm + 5 * k, -1) for k in range(N)]
    have = [i for i in idx if i >= 0]
    if len(have) < N * 0.8:
        continue
    base = round(o[have[0]] / tick)
    arr = np.full((N, 4), -32768, dtype=np.int16)
    for k, i in enumerate(idx):
        if i < 0:
            continue
        v = np.round(np.array([o[i], h[i], l[i], c[i]]) / tick) - base
        if np.abs(v).max() > 32000:
            clipped += 1
            v = np.clip(v, -32000, 32000)
        arr[k] = v
    dates.append(d.strftime("%Y-%m-%d")); starts.append(sm); bases.append(int(base)); blocks.append(arr)
np.concatenate(blocks).astype("<i2").tofile(f"{out}/{sym}.bin")
json.dump({"sym": sym, "name": name, "tick": tick, "step": 5, "n": N, "date": dates, "start": starts, "base": bases},
          open(f"{out}/{sym}.json", "w"), separators=(",", ":"))
print(sym, len(dates), "séances", dates[0], dates[-1], "écrêtées", clipped)
