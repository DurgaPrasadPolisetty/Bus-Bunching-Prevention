import heapq
import numpy as np
from sim_ctrl import (km, n, names, SPEED, SIGMA, HEADWAY, N_BUSES, WARMUP, MIN_GAP,
                      BASE_DWELL, BOARD_S, ALIGHT_S, ALIGHT_FRAC, CAPACITY,
                      CONTROL, BASE_RATE, SCHED_RUN)

HOLDS = [0, 15, 30, 60, 90, 120]
SPEEDS = [0.9, 1.0, 1.1]
MAX_TRIP_HOLD, MAX_SKIPS = 360, 3
SKIP_WAIT_MAX, SKIP_BACK_MAX = 15, 300
INTER = np.array(["Metro" in s for s in names])


class BusEnv2:
    def __init__(self, rate, seed=0, policy=None, jitter=0.0):
        self.rate, self.policy, self.jitter = rate, policy, jitter
        self.rng = np.random.default_rng(seed)

    def _back(self, b, i, now):
        if b + 1 >= N_BUSES:
            return 2 * HEADWAY
        k = self.lastk[b + 1]
        if k < 0:
            est = (b + 1) * HEADWAY + km[i] / SPEED * 3600 + i * 15
        else:
            est = self.lastdep[b + 1] + (km[i] - km[k]) / SPEED * 3600 + (i - k) * 15
        return max(est - now, 0.0)

    def _observe(self, b, i, ready):
        j = i + 1
        fwd = (ready - self.dep[b - 1, i]) / HEADWAY if b > 0 else 1.0
        back = self._back(b, i, ready) / HEADWAY
        dev = (ready - (b * HEADWAY + km[i] / km[-1] * SCHED_RUN)) / 300
        lt = self.last_t[j]
        g = HEADWAY if np.isnan(lt) else ready - lt
        w_next = self.queue[j] + self.rate[j] * g / 60
        obs = np.array([fwd, back, dev, self.onboard[b] / CAPACITY, self.queue[i] / 30,
                        w_next / 30, i / (n - 1), float(i in CONTROL), float(INTER[i]),
                        self.skips[b] / MAX_SKIPS])
        can_skip = (0 < j < n - 1 and not INTER[j] and self.skips[b] < MAX_SKIPS
                    and w_next <= SKIP_WAIT_MAX and back * HEADWAY <= SKIP_BACK_MAX
                    and (b == 0 or self.done[b - 1, j]))
        mask = dict(hold=np.array([self.trip_hold[b] + h <= MAX_TRIP_HOLD for h in HOLDS]),
                    skip=np.array([True, bool(can_skip)]),
                    speed=np.array([True] * len(SPEEDS)))
        self.last_obs = obs
        return obs, mask

    def run(self):
        rng, rate = self.rng, self.rate
        self.dep = dep = np.zeros((N_BUSES, n))
        self.arr = arr = np.zeros((N_BUSES, n))
        sched = np.zeros((N_BUSES, n))
        self.queue = queue = np.zeros(n)
        self.last_t = last_t = np.full(n, np.nan)
        self.onboard = onboard = np.zeros(N_BUSES, dtype=int)
        self.skips = skips = np.zeros(N_BUSES, dtype=int)
        self.trip_hold = trip_hold = np.zeros(N_BUSES)
        self.lastk = np.full(N_BUSES, -1)
        self.lastdep = np.zeros(N_BUSES)
        self.done = done = np.zeros((N_BUSES, n), dtype=bool)
        waitp = boarded = holdp = left = skipped = 0.0
        maxload = 0
        noise = lambda: rng.lognormal(-SIGMA ** 2 / 2, SIGMA)

        starts = np.arange(N_BUSES) * float(HEADWAY)
        if self.jitter > 0:
            starts = np.sort(starts + rng.normal(0, self.jitter, N_BUSES))
            for b in range(1, N_BUSES):
                starts[b] = max(starts[b], starts[b - 1] + MIN_GAP)
        heap = [(float(starts[b]), b, 0) for b in range(N_BUSES)]
        heapq.heapify(heap)
        while heap:
            t, b, i = heapq.heappop(heap)
            if b > 0 and not done[b - 1, i]:
                heapq.heappush(heap, (t + 1, b, i))
                continue
            if i > 0 and b > 0:
                t = max(t, dep[b - 1, i] + MIN_GAP)
            arr[b, i] = t
            gap = HEADWAY if np.isnan(last_t[i]) else t - last_t[i]
            new = rng.poisson(rate[i] * gap / 60)
            old_q = queue[i]
            waiting = old_q + new
            alight = onboard[b] if i == n - 1 else rng.binomial(onboard[b], ALIGHT_FRAC)
            onboard[b] -= alight
            board = min(waiting, CAPACITY - onboard[b])
            q_after = waiting - board
            onboard[b] += board
            ready = t + (0 if i == 0 else BASE_DWELL + BOARD_S * board + ALIGHT_S * alight)
            queue[i] = q_after

            sk, f, h = 0, 1.0, 0
            if i < n - 1:
                obs, mask = self._observe(b, i, ready)
                hi, sk, si = self.policy(obs, mask)
                assert mask["hold"][hi] and mask["skip"][sk] and mask["speed"][si]
                h, f = HOLDS[hi], SPEEDS[si]
            dep[b, i] = ready + h
            trip_hold[b] += h
            last_t[i] = dep[b, i]
            done[b, i] = True
            self.lastk[b], self.lastdep[b] = i, dep[b, i]
            if b >= WARMUP:
                waitp += old_q * gap + new * gap / 2
                boarded += board
                left += q_after
                holdp += onboard[b] * h
                maxload = max(maxload, onboard[b])
            if i == n - 1:
                continue

            j = i + 1
            t1 = dep[b, i] + (km[j] - km[i]) / (SPEED * f) * 3600 * noise()
            if sk:
                if b > 0:
                    t1 = max(t1, dep[b - 1, j] + MIN_GAP)
                arr[b, j] = dep[b, j] = t1
                done[b, j] = True
                lt = last_t[j]
                g = HEADWAY if np.isnan(lt) else t1 - lt
                if b >= WARMUP:
                    skipped += queue[j] + rate[j] * g / 60
                skips[b] += 1
                nxt, tgt = t1 + (km[j + 1] - km[j]) / (SPEED * f) * 3600 * noise(), j + 1
            else:
                nxt, tgt = t1, j
            if b > 0:
                nxt = max(nxt, sched[b - 1, tgt] + MIN_GAP)
            sched[b, tgt] = nxt
            heapq.heappush(heap, (nxt, b, tgt))

        gaps = np.diff(dep[WARMUP:, 3:], axis=0)
        return dict(cv=float(np.mean(gaps.std(axis=0) / gaps.mean(axis=0))),
                    bunched=float((gaps < 0.25 * HEADWAY).mean()),
                    wait=waitp / max(boarded, 1) / 60,
                    left=left / (N_BUSES - WARMUP),
                    hold=holdp / max(boarded, 1) / 60,
                    run=float((arr[WARMUP:, -1] - dep[WARMUP:, 0]).mean() / 60),
                    skips_per_trip=float(skips[WARMUP:].mean()),
                    skipped_pax=skipped / (N_BUSES - WARMUP),
                    max_skips=int(skips.max()), max_hold=float(trip_hold.max()),
                    order_violations=int((np.diff(dep, axis=0) <= 0).sum()))


def no_op(obs, mask):
    return 0, 0, 1


def make_random(seed):
    r = np.random.default_rng(seed + 1000)
    pick = lambda m: int(r.choice(np.flatnonzero(m)))
    return lambda obs, mask: (pick(mask["hold"]), pick(mask["skip"]), pick(mask["speed"]))


if __name__ == "__main__":
    import pandas as pd
    for name, mk in (("no_op", lambda s: no_op), ("random+rules", make_random)):
        runs = [BusEnv2(BASE_RATE * 0.6, s, mk(s)) for s in range(30)]
        res = pd.DataFrame([e.run() for e in runs])
        print("\n" + name)
        print(res.mean().round(2).to_string())
    print("\nSample observation:", np.round(runs[-1].last_obs, 2))