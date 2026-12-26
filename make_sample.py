"""Write synthetic quotes (NOT market data) to sample.csv."""
import numpy as np
from surfaceguard import iv, svi

rng = np.random.default_rng(7)
lines = ["ts,expiry,strike,type,bid,ask"]
for ts, F in (("2026-01-05T10:00", 24000), ("2026-01-05T11:00", 24040)):
    for exp, T, a in (("2026-01-13T15:30", 8/365, .0003), ("2026-02-03T15:30", 29/365, .0017), ("2026-03-03T15:30", 57/365, .0040)):
        for K in range(22800, 25300, 100):
            vol = np.sqrt(svi.total_var((a, .02 + T / 10, -.4, 0, .08), np.log(K / F)) / T)
            for t in ("CE", "PE"):
                mid = iv.price(F, K, T, .065, vol, t == "CE") * (1 + rng.normal(0, .008))
                half = max(.05, mid * .004)
                if mid > 1:
                    lines.append(f"{ts},{exp},{K},{t},{mid-half:.2f},{mid+half:.2f}")
open("sample.csv", "w").write("\n".join(lines))
