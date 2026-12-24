from sim_ctrl import HEADWAY
from env2 import HOLDS


def _hold_index(mask, need):
    ok = [k for k, h in enumerate(HOLDS) if mask["hold"][k] and h <= need]
    return max(ok) if ok else 0


def headway_rule(obs, mask):
    fwd, ctrl = obs[0], obs[7]
    need = max(0.0, (0.9 - fwd) * HEADWAY) if ctrl else 0.0
    return _hold_index(mask, need), 0, 1


def make_multi(use_skip=True, use_speed=True):
    def policy(obs, mask):
        fwd, back = obs[0], obs[1]
        hi = headway_rule(obs, mask)[0]
        sk = 1 if (use_skip and mask["skip"][1] and fwd > 1.0 and back < 0.5) else 0
        si = 1
        if use_speed:
            if fwd < 0.7:
                si = 0            # too close to the bus ahead: slow down
            elif back < 0.6:
                si = 2            # the bus behind is close: speed up
        return hi, sk, si
    return policy

def make_headway(target=0.9):
    def policy(obs, mask):
        fwd, ctrl = obs[0], obs[7]
        need = max(0.0, (target - fwd) * HEADWAY) if ctrl else 0.0
        return _hold_index(mask, need), 0, 1
    return policy