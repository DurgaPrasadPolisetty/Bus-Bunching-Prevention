import pathlib
import numpy as np
import pandas as pd
from sim_ctrl import BASE_RATE
from env2 import BusEnv2, no_op
from policies import make_headway, make_multi

ROOT = pathlib.Path(__file__).resolve().parent.parent
SEEDS = range(500, 530)
POL = {"no control": no_op, "headway (tuned)": make_headway(1.0),
       "multi": make_multi(True, True), "multi no skip": make_multi(False, True),
       "multi no speed": make_multi(True, False)}

def ci(x):
    return 1.96 * np.std(x, ddof=1) / np.sqrt(len(x))

rows = []
for jit in (0, 120):
    for demand in (0.6, 1.0):
        for name, pol in POL.items():
            res = pd.DataFrame([BusEnv2(BASE_RATE * demand, s, pol, jitter=jit).run() for s in SEEDS])
            rows.append(dict(jitter=jit, demand=demand, policy=name,
                             cv=f"{res.cv.mean():.2f} ± {ci(res.cv):.2f}",
                             wait=f"{res.wait.mean():.2f} ± {ci(res.wait):.2f}",
                             left=f"{res.left.mean():.2f}",
                             skipped_pax=f"{res.skipped_pax.mean():.1f}"))
out = pd.DataFrame(rows)
print(out.to_string(index=False))
out.to_csv(ROOT / "docs" / "final_results_v2.csv", index=False)