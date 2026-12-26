"""Black-76 pricing and implied volatility."""
import numpy as np
from scipy.optimize import brentq
from scipy.stats import norm

def price(F, K, T, r, s, call):
    d1 = (np.log(F / K) + 0.5 * s * s * T) / (s * np.sqrt(T))
    d2 = d1 - s * np.sqrt(T)
    q = 1 if call else -1
    return np.exp(-r * T) * q * (F * norm.cdf(q * d1) - K * norm.cdf(q * d2))

def delta(F, K, T, r, s, call):
    d1 = (np.log(F / K) + 0.5 * s * s * T) / (s * np.sqrt(T))
    return np.exp(-r * T) * (norm.cdf(d1) - (0 if call else 1))

def implied_vol(p, F, K, T, r, call, tol=1e-8):
    """Newton-Raphson, falling back to Brent. Returns None if no solution."""
    lo, hi = 1e-4, 5.0
    if not price(F, K, T, r, lo, call) < p < price(F, K, T, r, hi, call):
        return None
    s = 0.2
    for _ in range(20):
        diff = price(F, K, T, r, s, call) - p
        if abs(diff) < tol:
            return float(s)
        d1 = (np.log(F / K) + 0.5 * s * s * T) / (s * np.sqrt(T))
        vega = np.exp(-r * T) * F * norm.pdf(d1) * np.sqrt(T)
        if vega < 1e-8:
            break
        s -= diff / vega
        if not lo < s < hi:
            break
    return float(brentq(lambda x: price(F, K, T, r, x, call) - p, lo, hi, xtol=1e-10))
