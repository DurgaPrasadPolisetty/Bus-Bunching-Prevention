import numpy as np

def to_xy(lat, lon):
    return np.column_stack([np.asarray(lon) * 111320 * np.cos(np.radians(28.6)),
                            np.asarray(lat) * 110540])

def along(P, q):
    seg = np.diff(P, axis=0)
    seglen = np.hypot(seg[:, 0], seg[:, 1])
    cum = np.concatenate([[0], np.cumsum(seglen)])
    t = np.clip(((q - P[:-1]) * seg).sum(1) / (seglen ** 2 + 1e-9), 0, 1)
    proj = P[:-1] + t[:, None] * seg
    d = np.hypot(*(q - proj).T)
    i = d.argmin()
    return float(cum[i] + t[i] * seglen[i]), float(d[i]), float(cum[-1])