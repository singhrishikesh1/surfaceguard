"""FastAPI backend: API key, rate limit, size limit, security headers."""
import hmac, os, time
from collections import defaultdict, deque
from pathlib import Path
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from . import engine, store

MAX_BYTES = 2_000_000
STATIC = Path(__file__).resolve().parent.parent / "static"
KEY = os.getenv("SG_API_KEY", "")
if len(KEY) < 16:
    raise RuntimeError("Set SG_API_KEY to at least 16 characters")

app = FastAPI(title="SurfaceGuard", docs_url=None, redoc_url=None, openapi_url=None)
hits = defaultdict(deque)

def guard(request: Request, x_api_key: str = Header("")):
    now, q = time.monotonic(), hits[request.client.host]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= 30:
        raise HTTPException(429, "Too many requests. Wait a minute.")
    q.append(now)
    if not hmac.compare_digest(x_api_key.encode(), KEY.encode()):
        raise HTTPException(401, "Invalid API key")

@app.middleware("http")
async def headers(request, call_next):
    res = await call_next(request)
    res.headers.update({
        "Content-Security-Policy": "default-src 'self'; script-src 'self' https://cdn.plot.ly; "
                                   "style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'",
        "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"})
    return res

def process(text):
    rows = engine.parse_csv(text)
    slices = engine.build(rows)
    if not slices:
        raise ValueError("no expiry had enough liquid quotes")
    result = {"slices": slices, "backtest": engine.backtest(slices, rows)}
    result["id"] = store.save(result)
    return result

@app.post("/api/runs", dependencies=[Depends(guard)])
async def create(request: Request):
    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BYTES:
            raise HTTPException(413, "File is larger than 2 MB")
    try:
        return await run_in_threadpool(process, body.decode("utf-8-sig"))
    except ValueError as e:
        raise HTTPException(422, str(e))

@app.get("/api/runs/{run_id}", dependencies=[Depends(guard)])
def read(run_id: int):
    if not 0 < run_id < 2**31 or not (result := store.load(run_id)):
        raise HTTPException(404, "Run not found")
    return result

@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")

@app.get("/app.js")
def script():
    return FileResponse(STATIC / "app.js", media_type="text/javascript")
