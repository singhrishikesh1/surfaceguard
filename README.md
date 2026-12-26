# SurfaceGuard
Arbitrage-checked implied volatility surface engine for NIFTY-style index options.

![demo](docs/demo.png)

[Demo video](docs/demo.mp4). All figures and videos use **synthetic data**, not market data.

## Method
1. **Forward:** implied from put-call parity (median over near-ATM strikes).
2. **Implied volatility:** Black-76 inversion, Newton-Raphson with Brent fallback, on OTM quotes.
3. **Calibration:** raw SVI in total variance, `w(k) = a + b(ρ(k−m) + √((k−m)² + σ²))`, weighted by inverse spread, multi-start, `σ ≥ 0.02`.
4. **No-arbitrage:** soft penalties and checks for butterfly (Durrleman `g(k) ≥ 0`) and calendar (non-decreasing total variance) arbitrage.
5. **Validation:** held-out strikes, SVI against a cubic spline.
6. **Signal:** quotes outside model value after fees; next-snapshot, delta-hedged backtest entering and exiting at bid/ask.

## Layout
    surfaceguard/  iv, svi, engine, store, api (FastAPI)
    static/        dashboard: smile, 3D surface, flagged quotes
    scripts/       video renderer
    tests/         solver, calibration and API security tests

## Run
    pip install -r requirements.txt
    python make_sample.py
    python -m pytest -q
    export SG_API_KEY=$(python -c "import secrets;print(secrets.token_urlsafe(32))"); echo $SG_API_KEY
    uvicorn surfaceguard.api:app     # http://127.0.0.1:8000

Docker: `docker build -t sg . && docker run -e SG_API_KEY -p 127.0.0.1:8000:8000 sg`
Batch run: `python cli.py quotes.csv`. Videos: `python scripts/render_videos.py` (needs ffmpeg).

## Input
CSV header `ts,expiry,strike,type,bid,ask`; ISO times in IST without offset; type CE or PE.

## Limitations
- Arbitrage constraints are soft and checked only for log-moneyness in [-0.4, 0.4].
- Surface between expiries is linear interpolation in total variance.
- Fixed rate (6.5%) and fee (0.5 points per option per side).
- Backtest ignores hedge costs, margin, taxes, slippage and size.
- No market data downloader. Single API key and in-memory rate limit; use HTTPS if exposed.
