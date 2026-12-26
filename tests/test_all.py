import os, tempfile
os.environ["SG_API_KEY"] = "test-key-0123456789"
os.environ["SG_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
import numpy as np
from pathlib import Path
from fastapi.testclient import TestClient
from surfaceguard import iv, svi
from surfaceguard.api import app

def test_iv_recovers_vol():
    for K, call in ((22000, False), (24000, True), (26000, True)):
        p = iv.price(24000, K, .1, .065, .18, call)
        assert abs(iv.implied_vol(p, 24000, K, .1, .065, call) - .18) < 1e-5

def test_svi_recovers_smile():
    true, k = (.002, .03, -.4, 0, .1), np.linspace(-.1, .1, 25)
    vol = np.sqrt(svi.total_var(true, k) / .1)
    p = svi.fit(k, vol, .1, np.ones(25))
    assert np.abs(np.sqrt(svi.total_var(p, k) / .1) - vol).max() < 1e-3

def test_api_security_and_run():
    import runpy
    root = Path(__file__).resolve().parent.parent
    os.chdir(root); runpy.run_path("make_sample.py")
    c, ok = TestClient(app), {"X-API-Key": "test-key-0123456789"}
    assert c.post("/api/runs", content="x").status_code == 401
    assert c.post("/api/runs", content="bad", headers=ok).status_code == 422
    assert c.post("/api/runs", content="a" * 2_000_001, headers=ok).status_code == 413
    res = c.post("/api/runs", content=Path("sample.csv").read_bytes(), headers=ok)
    assert res.status_code == 200 and len(res.json()["slices"]) == 6
    assert c.get(f"/api/runs/{res.json()['id']}", headers=ok).status_code == 200
