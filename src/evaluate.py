import pathlib
import pandas as pd
from sim_ctrl import BASE_RATE
from env2 import BusEnv2, no_op
from policies import headway_rule, make_multi

ROOT = pathlib.Path(__file__).resolve().parent.parent
TEST_SEEDS = range(100, 130)
POLICIES = {
    "no control": no_op,
    "headway holding": headway_rule,
    "multi (hold+skip+speed)": make_multi(True, True),
    "multi without skip": make_multi(False, True),
    "multi without speed": make_multi(True, False),
}

rows = []
for demand in (0.6, 1.0):
    for name, pol in POLICIES.items():
        res = pd.DataFrame([BusEnv2(BASE_RATE * demand, s, pol).run() for s in TEST_SEEDS])
        m = res.mean()
        rows.append(dict(demand=demand, policy=name, cv=m.cv, bunched=m.bunched, wait=m.wait,
                         left=m.left, hold=m.hold, run=m.run,
                         skips=m.skips_per_trip, skipped_pax=m.skipped_pax))
out = pd.DataFrame(rows).round(2)
print(out.to_string(index=False))
out.to_csv(ROOT / "docs" / "policy_results.csv", index=False)
print("Saved docs/policy_results.csv")