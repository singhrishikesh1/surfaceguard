"""Raw SVI calibration with butterfly and calendar constraints."""
import numpy as np
from scipy.optimize import least_squares

GRID = np.linspace(-0.4, 0.4, 161)

def total_var(p, k):
    a, b, rho, m, sig = p
    return a + b * (rho * (k - m) + np.sqrt((k - m) ** 2 + sig ** 2))

def butterfly_g(p, k):
    """Durrleman's function; negative values mean butterfly arbitrage."""
    a, b, rho, m, sig = p
    x = k - m
    root = np.sqrt(x * x + sig * sig)
    w = np.maximum(total_var(p, k), 1e-10)
    w1 = b * (rho + x / root)
    w2 = b * sig * sig / root ** 3
    return (1 - k * w1 / (2 * w)) ** 2 - w1 ** 2 / 4 * (1 / w + 0.25) + w2 / 2

def fit(k, iv, T, weight, prev=None):
    weight = np.sqrt(weight / weight.mean())
    def resid(p):
        w = total_var(p, GRID)
        err = weight * (np.sqrt(np.maximum(total_var(p, k), 1e-10) / T) - iv)
        pen = [10 * np.maximum(1e-4 - butterfly_g(p, GRID), 0), 10 * np.maximum(1e-8 - w, 0)]
        if prev is not None:
            pen.append(1000 * np.maximum(total_var(prev, GRID) + 1e-6 - w, 0))
        return np.concatenate([err, *pen])
    bounds = ([-1, 1e-6, -0.999, -0.5, 0.02], [1, 2, 0.999, 0.5, 1])
    level = float(np.median(iv) ** 2 * T)
    starts = [[level / 2, 0.1, r, 0.0, 0.1] for r in (-0.6, -0.2, 0.2)]
    return min((least_squares(resid, x, bounds=bounds) for x in starts), key=lambda s: s.cost).x

def violations(p, prev=None):
    out = []
    if butterfly_g(p, GRID).min() < -1e-6:
        out.append("butterfly")
    if prev is not None and (total_var(p, GRID) - total_var(prev, GRID)).min() < -1e-6:
        out.append("calendar")
    return out
