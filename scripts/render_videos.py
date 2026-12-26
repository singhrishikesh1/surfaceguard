"""Render demo videos from sample.csv (synthetic data). Needs ffmpeg and matplotlib."""
import subprocess, sys
from pathlib import Path
import numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FFMpegWriter
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from surfaceguard import engine, svi

slices = engine.build(engine.parse_csv((ROOT / "sample.csv").read_text()))
first = [s for s in slices if s["ts"] == slices[0]["ts"]]
T = np.array([s["T"] for s in first]); k = np.linspace(-.05, .045, 60); Ts = np.linspace(T[0], T[-1], 60)
W = np.array([svi.total_var(s["params"], k) for s in first])
Wg = np.array([np.interp(Ts, T, W[:, i]) for i in range(len(k))]).T
K, D = np.meshgrid(k * 100, Ts * 365); Z = np.sqrt(Wg / Ts[:, None]) * 100
BG, FG, AC, MU = "#ffffff", "#0f172a", "#1d4ed8", "#475569"
plt.rcParams.update({"text.color": FG, "axes.labelcolor": MU, "xtick.color": MU, "ytick.color": MU, "font.size": 15})
fig = plt.figure(figsize=(10.8, 10.8), dpi=100, facecolor=BG)
FPS = 24
ease = lambda x: 3 * x**2 - 2 * x**3 if x < 1 else 1.0

def head(title, sub):
    fig.text(.07, .93, title, size=36, weight="bold"); fig.text(.07, .885, sub, size=19, color=AC)
    fig.text(.07, .035, "SurfaceGuard  |  demo on synthetic sample data, not market data", size=14, color=MU)

def smile(t):
    fig.text(.09, .925, "Fitting the NIFTY-style smile", size=32, weight="bold")
    fig.text(.09, .88, "SVI calibration across three expiries", size=18, color=MU)
    ax = fig.add_axes([.11, .11, .83, .68], facecolor=BG)
    for j, (s, c) in enumerate(zip(first, ["#1d4ed8", "#d97706", "#0f766e"])):
        x = np.array([p["k"] for p in s["points"]]) * 100
        iv = np.array([p["iv"] for p in s["points"]]) * 100
        n = int(len(x) * ease(min(1, t / .3)))
        ax.scatter(x[:n], iv[:n], s=42, facecolor=BG, edgecolor=c, lw=1.6, zorder=3)
        g = ease(min(1, max(0, (t - .25 - j * .12) / .35)))
        xx = np.linspace(x.min(), x.max(), 200)
        yy = np.sqrt(svi.total_var(s["params"], xx / 100) / s["T"]) * 100
        m = int(200 * g)
        ax.plot(xx[:m], yy[:m], color=c, lw=3, label=f"{s['T'] * 365:.0f} days")
    pts = [p["iv"] * 100 for s in first for p in s["points"]]
    ax.set(xlim=(-5.5, 5.3), ylim=(min(pts) - 1, max(pts) + 1))
    ax.set_xlabel("Log-moneyness (%)", labelpad=12); ax.set_ylabel("Implied volatility (%)", labelpad=12)
    ax.grid(axis="y", color="#e2e8f0"); ax.tick_params(length=0, pad=8)
    ax.spines[["top", "right", "left"]].set_visible(False); ax.spines["bottom"].set_color("#94a3b8")
    ax.legend(loc="lower left", bbox_to_anchor=(-.01, 1.01), ncol=3, frameon=False)

def axes():
    ax = fig.add_axes([-.06, .02, 1.02, .86], projection="3d", facecolor=BG, computed_zorder=False)
    ax.set_xlabel("Log-moneyness (%)", labelpad=12); ax.set_ylabel("Days to expiry", labelpad=12); ax.set_zlabel("IV (%)", labelpad=8)
    for a in (ax.xaxis, ax.yaxis, ax.zaxis):
        a.set_pane_color((0, 0, 0, 0)); a._axinfo["grid"]["color"] = "#e2e8f0"
    return ax

quotes = [(np.array([p["k"] for p in s["points"]]) * 100, s["T"] * 365, np.array([p["iv"] for p in s["points"]]) * 100) for s in first]
every = np.concatenate([q[2] for q in quotes])
lo, hi, floor = Z.min(), max(Z.max(), every.max()), Z.min() - 7

def surface(t):
    fig.text(.07, .935, "Volatility surface", size=34, weight="bold")
    fig.text(.07, .895, "SVI fit, market-style quotes and moving smile cross-section", size=17, color=MU)
    ax = axes(); g = ease(min(1, t / .25)); Zg = lo + (Z - lo) * g
    ax.contourf(K, D, Z, 16, zdir="z", offset=floor, cmap="turbo", alpha=.55 * g, zorder=0)
    surf = ax.plot_surface(K, D, Zg, cmap="turbo", vmin=lo, vmax=hi, rcount=60, ccount=60, linewidth=.15, edgecolor="#ffffff", alpha=.93, zorder=1)
    if t > .25:
        for x, d, iv in quotes:
            ax.plot(k * 100, np.full(len(k), d), Z[np.abs(Ts * 365 - d).argmin()], color="#0f172a", lw=1.8, zorder=3)
            ax.scatter(x, [d] * len(x), iv, s=16, color="#ffffff", edgecolor="#0f172a", depthshade=False, zorder=4)
    if t > .4:
        i = int((len(Ts) - 1) * (.5 - .5 * np.cos(2 * np.pi * (t - .4) / .6)))
        ax.plot(k * 100, np.full(len(k), Ts[i] * 365), Z[i], color="#e11d48", lw=4, zorder=5)
        fig.text(.07, .845, f"Cross-section: {Ts[i] * 365:.0f} days  |  ATM IV {np.interp(0, k, Z[i]):.1f}%", size=18, color="#e11d48", weight="bold")
    ax.set(xlim=(-5.5, 5), ylim=(Ts[0] * 365, Ts[-1] * 365), zlim=(floor, hi))
    ax.view_init(24 + 6 * np.sin(np.pi * t), -140 + 100 * t)
    cax = fig.add_axes([.92, .25, .018, .4]); fig.colorbar(surf, cax=cax).outline.set_visible(False); cax.set_title("IV %", size=13)

def render(name, scene, seconds):
    w = FFMpegWriter(fps=FPS, codec="libx264", extra_args=["-pix_fmt", "yuv420p", "-crf", "22"])
    with w.saving(fig, str(ROOT / "docs" / name), 100):
        for i in range(seconds * FPS):
            fig.clear(); scene(i / (seconds * FPS - 1)); w.grab_frame(facecolor=BG)

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "smile"):
        render("smile.mp4", smile, 9)
    if which in ("all", "surface"):
        render("surface.mp4", surface, 12)
    if which in ("all", "combine"):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(ROOT / "docs/smile.mp4"), "-i", str(ROOT / "docs/surface.mp4"),
                        "-filter_complex", "[0:v]tpad=stop_mode=clone:stop_duration=3[a];[a][1:v]hstack=inputs=2",
                        "-t", "12", "-crf", "22", "-pix_fmt", "yuv420p", str(ROOT / "docs/demo.mp4")], check=True)
