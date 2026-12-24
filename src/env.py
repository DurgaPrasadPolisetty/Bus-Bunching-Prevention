import heapq
import numpy as np
from sim_ctrl import (km, n, SPEED, SIGMA, HEADWAY, N_BUSES, WARMUP, MIN_GAP,
                      BASE_DWELL, BOARD_S, ALIGHT_S, ALIGHT_FRAC, CAPACITY,
                      CONTROL, MAX_HOLD, TARGET, BASE_RATE)


def no_control(env, b, i, ready):
    return 0.0


def headway_hold(env, b, i, ready):
    if i not in CONTROL or b == 0:
        return 0.0
    return float(min(max(env.dep[b - 1, i] + TARGET - ready, 0), MAX_HOLD))


class BusEnv:
    def __init__(self, rate, seed=0, policy=no_control):
        self.rate, self.policy = rate, policy
        self.rng = np.random.default_rng(seed)

    def run(self):
        rng = self.rng
        self.dep = np.zeros((N_BUSES, n))
        self.arr = np.zeros((N_BUSES, n))
        sched = np.zeros((N_BUSES, n))
        queue = np.zeros(n)
        onboard = np.zeros(N_BUSES, dtype=int)
        waitp = boarded = holdp = left = 0.0
        maxload = 0

        heap = [(b * HEADWAY, b, 0) for b in range(N_BUSES)]
        heapq.heapify(heap)
        while heap:
            t, b, i = heapq.heappop(heap)
            if i > 0 and b > 0:
                t = max(t, self.dep[b - 1, i] + MIN_GAP)
            self.arr[b, i] = t

            gap = t - (self.dep[b - 1, i] if b > 0 else t - HEADWAY)
            new = rng.poisson(self.rate[i] * gap / 60)
            waiting = queue[i] + new
            alight = onboard[b] if i == n - 1 else rng.binomial(onboard[b], ALIGHT_FRAC)
            onboard[b] -= alight
            board = min(waiting, CAPACITY - onboard[b])
            queue_after = waiting - board
            onboard[b] += board
            ready = t + (0 if i == 0 else BASE_DWELL + BOARD_S * board + ALIGHT_S * alight)

            h = self.policy(self, b, i, ready)
            self.dep[b, i] = ready + h

            if b >= WARMUP:
                waitp += queue[i] * gap + new * gap / 2
                boarded += board
                left += queue_after
                holdp += onboard[b] * h
                maxload = max(maxload, onboard[b])
            queue[i] = queue_after

            if i < n - 1:
                base = (km[i + 1] - km[i]) / SPEED * 3600
                nxt = self.dep[b, i] + base * rng.lognormal(-SIGMA ** 2 / 2, SIGMA)
                if b > 0:
                    nxt = max(nxt, sched[b - 1, i + 1] + MIN_GAP)
                sched[b, i + 1] = nxt
                heapq.heappush(heap, (nxt, b, i + 1))

        gaps = np.diff(self.dep[WARMUP:, 3:], axis=0)
        return dict(cv=float(np.mean(gaps.std(axis=0) / gaps.mean(axis=0))),
                    bunched=float((gaps < 0.25 * HEADWAY).mean()),
                    wait=waitp / max(boarded, 1) / 60,
                    left=left / (N_BUSES - WARMUP),
                    hold=holdp / max(boarded, 1) / 60,
                    run=float((self.arr[WARMUP:, -1] - self.dep[WARMUP:, 0]).mean() / 60),
                    load=maxload,
                    order_violations=int((np.diff(self.dep, axis=0) <= 0).sum()))


if __name__ == "__main__":
    import pandas as pd
    ref = {"none": (0.68, 3.46, 68.99), "headway": (0.35, 2.67, 70.34)}
    for name, pol in (("none", no_control), ("headway", headway_hold)):
        res = pd.DataFrame([BusEnv(BASE_RATE * 0.6, s, pol).run() for s in range(30)])
        m = res.mean()
        print(f"{name:8s} new: cv {m.cv:.2f}  wait {m.wait:.2f}  run {m.run:.2f}   "
              f"| old: cv {ref[name][0]}  wait {ref[name][1]}  run {ref[name][2]}   "
              f"| order violations: {int(res.order_violations.sum())}")