"""Batch run for cron: python cli.py quotes.csv"""
import logging, sys
from pathlib import Path
from surfaceguard import engine, store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
rows = engine.parse_csv(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
slices = engine.build(rows)
if not slices:
    sys.exit("No expiry had enough liquid quotes")
for s in slices:
    logging.info("%s exp %s rmse=%.4f violations=%s holdout=%s", s["ts"], s["expiry"], s["rmse"], s["violations"], s["holdout"])
result = {"slices": slices, "backtest": engine.backtest(slices, rows)}
logging.info("saved run %s backtest=%s", store.save(result), result["backtest"])
