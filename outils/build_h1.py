"""Bougies 1h continues sur tout l'historique (float32 O,H,L,C, base64) pour la page Structure libre.
Écrit data/atelier/SYM/h1.txt et h1.json ({"start": temps UTC de la 1re bougie}). Heures sans données = NaN."""
import sys, os, json, base64, glob
import numpy as np
sys.path.insert(0, "outils")
from strategie import load, resample

for sym in sys.argv[1:] or sorted(os.path.basename(d) for d in glob.glob("data/atelier/*") if os.path.isdir(d)):
    T, X = load(sym); t, B = resample(T, X, 3600)
    start = int(t[0]); n = int((t[-1] - start) // 3600 + 1)
    A = np.full((n, 4), np.nan, dtype="<f4"); A[(t - start) // 3600] = B
    open(f"data/atelier/{sym}/h1.txt", "w").write(base64.b64encode(A.tobytes()).decode())
    json.dump({"start": start, "n": n}, open(f"data/atelier/{sym}/h1.json", "w"))
    print(sym, n, os.path.getsize(f"data/atelier/{sym}/h1.txt") // 1024, "Ko")
