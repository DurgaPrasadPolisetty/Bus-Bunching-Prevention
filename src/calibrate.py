import numpy as np
from sim_ctrl import BASE_RATE, km, WARMUP
from env2 import BusEnv2, no_op

OBS = {(0.5, 7): 0.80, (7, 14): 0.74, (14, 21): 0.82}
print("Observed:", OBS)
best = None
for jit in (0, 60, 120, 180, 240):
    vals = {b: [] for b in OBS}
    for s in range(400, 430):
        e = BusEnv2(BASE_RATE * 0.6, s, no_op, jitter=jit)
        e.run()
        for lo, hi in OBS:
            cvs = []
            for i in range(1, len(km) - 1):
                if lo <= km[i] < hi:
                    g = np.diff(e.dep[WARMUP:, i]) / 60
                    cvs.append(g.std() / g.mean())
            vals[(lo, hi)].append(np.mean(cvs))
    sim = {b: float(np.mean(v)) for b, v in vals.items()}
    err = np.mean([abs(sim[b] - OBS[b]) for b in OBS])
    print(f"jitter {jit:3d}s: " + ", ".join(f"{lo}-{hi} km {sim[(lo, hi)]:.2f}" for lo, hi in OBS)
          + f"   mean error {err:.2f}")
    if best is None or err < best[1]:
        best = (jit, err)
print("\nChosen by the rule:", best[0], "seconds")