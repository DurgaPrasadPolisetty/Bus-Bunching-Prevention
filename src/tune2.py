import pandas as pd
from sim_ctrl import BASE_RATE
from env2 import BusEnv2
from policies import make_headway

for jit in (0, 60, 120):
    print(f"\njitter {jit}s")
    for target in (0.8, 0.9, 1.0, 1.1, 1.2):
        rows = []
        for demand in (0.6, 1.0):
            res = pd.DataFrame([BusEnv2(BASE_RATE * demand, s, make_headway(target),
                                        jitter=jit).run() for s in range(30)])
            rows.append(res[["cv", "wait"]].mean())
        m = pd.concat(rows, axis=1).mean(axis=1)
        print(f"  target {target}: cv {m.cv:.3f}  wait {m.wait:.3f}")