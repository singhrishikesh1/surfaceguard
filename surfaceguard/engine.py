"""CSV validation, surface building, mispricing flags and backtest."""
import csv, io, math
from collections import defaultdict
from datetime import datetime
import numpy as np
from scipy.interpolate import CubicSpline
from . import iv, svi

COLS = ["ts", "expiry", "strike", "type", "bid", "ask"]
MAX_ROWS = 20000

def parse_csv(text):
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames != COLS:
        raise ValueError("header must be " + ",".join(COLS))
    rows = []
    for n, r in enumerate(reader, 2):
        if len(rows) >= MAX_ROWS:
            raise ValueError("too many rows")
        try:
            row = dict(ts=datetime.fromisoformat(r["ts"]), expiry=datetime.fromisoformat(r["expiry"]),
                       strike=float(r["strike"]), type=r["type"], bid=float(r["bid"]), ask=float(r["ask"]))
            nums = (row["strike"], row["bid"], row["ask"])
            assert row["type"] in ("CE", "PE") and all(map(math.isfinite, nums)) and row["strike"] > 0
            assert row["ts"].tzinfo is None and row["expiry"].tzinfo is None
        except (ValueError, TypeError, AssertionError):
            raise ValueError(f"bad row at line {n}") from None
        rows.append(row)
    return rows

def liquid(r):
    mid = (r["bid"] + r["ask"]) / 2
    return r["bid"] > 0 and r["ask"] >= r["bid"] and (r["ask"] - r["bid"]) / mid < 0.25

def holdout(k, vol, T, weight):
    """RMSE on every 4th interior strike: SVI against a cubic spline."""
    test = np.zeros(len(k), bool)
    test[2:-1:4] = True
    if test.sum() < 2:
        return None
    p = svi.fit(k[~test], vol[~test], T, weight[~test])
    s = CubicSpline(k[~test], vol[~test])
    rmse = lambda m: float(np.sqrt(np.mean((m - vol[test]) ** 2)))
    return {"svi": rmse(np.sqrt(np.maximum(svi.total_var(p, k[test]), 0) / T)), "spline": rmse(s(k[test]))}

def build(rows, r=0.065, fee=0.5):
    groups = defaultdict(dict)
    for x in rows:
        if liquid(x):
            groups[(x["ts"], x["expiry"])][(x["strike"], x["type"])] = x
    slices, prev = [], {}
    for (ts, exp), q in sorted(groups.items()):
        T = (exp - ts).total_seconds() / (365 * 86400)
        if T <= 1 / 365:
            continue
        mid = {key: (v["bid"] + v["ask"]) / 2 for key, v in q.items()}
        pairs = sorted((abs(mid[K, "CE"] - mid[K, "PE"]), K) for K, t in mid if t == "CE" and (K, "PE") in mid)
        if not pairs:
            continue
        F = float(np.median([K + math.exp(r * T) * (mid[K, "CE"] - mid[K, "PE"]) for _, K in pairs[:5]]))
        pts = []
        for (K, t), v in sorted(q.items()):
            if (t == "CE") != (K >= F):  # out-of-the-money only
                continue
            vol = iv.implied_vol(mid[K, t], F, K, T, r, t == "CE")
            if vol:
                pts.append((math.log(K / F), vol, 1 / max(v["ask"] - v["bid"], 0.05), K, t, v))
        if len(pts) < 7:
            continue
        k, vol, weight = (np.array([p[i] for p in pts]) for i in range(3))
        before = prev.get(ts)
        p = svi.fit(k, vol, T, weight, before)
        prev[ts] = p
        fitted = np.sqrt(np.maximum(svi.total_var(p, k), 1e-10) / T)
        points, flags = [], []
        for (kk, v, _, K, t, quote), f in zip(pts, fitted):
            points.append({"strike": K, "k": kk, "iv": v, "fit": float(f)})
            model = float(iv.price(F, K, T, r, f, t == "CE"))
            side = "buy" if model - quote["ask"] > fee else "sell" if quote["bid"] - model > fee else None
            if side:
                flags.append({"strike": K, "type": t, "side": side, "model": model, "bid": quote["bid"],
                              "ask": quote["ask"], "delta": float(iv.delta(F, K, T, r, f, t == "CE"))})
        slices.append({"ts": ts.isoformat(), "expiry": exp.isoformat(), "T": T, "forward": F,
                       "params": p.tolist(), "rmse": float(np.sqrt(np.mean((fitted - vol) ** 2))),
                       "holdout": holdout(k, vol, T, weight), "violations": svi.violations(p, before),
                       "points": points, "flags": flags})
    return slices

def backtest(slices, rows, fee=0.5):
    """Enter at the touch, exit next snapshot, delta-hedged with the forward."""
    quotes = {(x["ts"].isoformat(), x["expiry"].isoformat(), x["strike"], x["type"]): x for x in rows}
    by_exp = defaultdict(list)
    for s in slices:
        by_exp[s["expiry"]].append(s)
    pnl = []
    for series in by_exp.values():
        for a, b in zip(series, series[1:]):
            for f in a["flags"]:
                x = quotes.get((b["ts"], b["expiry"], f["strike"], f["type"]))
                if not x or x["bid"] <= 0 or x["ask"] < x["bid"]:
                    continue
                hedge = f["delta"] * (b["forward"] - a["forward"])
                gross = x["bid"] - f["ask"] - hedge if f["side"] == "buy" else f["bid"] - x["ask"] + hedge
                pnl.append(gross - 2 * fee)
    n = len(pnl)
    return {"trades": n, "mean_pnl": sum(pnl) / n if n else None,
            "hit_rate": sum(v > 0 for v in pnl) / n if n else None}
