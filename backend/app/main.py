import hashlib, io, math, os, secrets, sqlite3, time, uuid
from pathlib import Path
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image
from .ml import classify, dhash, similar
from .domain.core import State, priority, transition

DATA = Path(os.getenv("DATA_DIR", "data")); DATA.mkdir(parents=True, exist_ok=True)
app = FastAPI(title="NAGARIX")

def db():
    c = sqlite3.connect(DATA / "app_v2.db", timeout=10, check_same_thread=False)
    c.row_factory = sqlite3.Row
    try:
        with c:  # one transaction per request
            yield c
    finally:
        c.close()

FAILS = {}  # per process, resets on restart

def hashed(pw, salt): return hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1)

def add_user(c, tenant, name, pw, role):
    salt = secrets.token_bytes(16)
    c.execute("INSERT OR IGNORE INTO users(tenant,name,salt,hash,role) VALUES(?,?,?,?,?)",
              (tenant, name, salt, hashed(pw, salt), role))

with sqlite3.connect(DATA / "app_v2.db") as c:
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, tenant TEXT, name TEXT UNIQUE, salt BLOB, hash BLOB, role TEXT);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user INTEGER, expires REAL);
    CREATE TABLE IF NOT EXISTS incidents(id INTEGER PRIMARY KEY, tenant TEXT, reporter INTEGER, key TEXT, description TEXT,
      category TEXT, lat REAL, lon REAL, score REAL, state TEXT, photo TEXT, after_photo TEXT, duplicate_of INTEGER, phash TEXT, created REAL, due REAL,
      UNIQUE(reporter,key));
    CREATE TABLE IF NOT EXISTS feedback(incident INTEGER PRIMARY KEY, rating INTEGER, comment TEXT);
    CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, incident INTEGER, actor INTEGER, state TEXT, at REAL);
    """)
    if os.getenv("DEMO") == "1":
        for n, r in [("citizen", "citizen"), ("supervisor", "supervisor"), ("worker", "field_worker")]:
            add_user(c, "demo-city", n, "demo-pass-123", r)

@app.get("/")
def home(): return FileResponse(Path(__file__).with_name("index.html"))

@app.post("/api/v1/login")
def login(name: str = Form(), password: str = Form(), c=Depends(db)):
    recent = [t for t in FAILS.get(name, []) if t > time.time() - 300]
    if len(recent) >= 5: raise HTTPException(429, "Too many attempts, try later")
    u = c.execute("SELECT * FROM users WHERE name=?", (name,)).fetchone()
    if not u or not secrets.compare_digest(u["hash"], hashed(password, u["salt"])):
        FAILS[name] = recent + [time.time()]
        raise HTTPException(401, "Wrong name or password")
    token = secrets.token_urlsafe(32)
    c.execute("INSERT INTO sessions VALUES(?,?,?)", (token, u["id"], time.time() + 3600))
    return {"token": token, "role": u["role"]}

def user(authorization: str = Header(""), c=Depends(db)):
    u = c.execute("SELECT u.* FROM sessions s JOIN users u ON u.id=s.user WHERE token=? AND expires>?",
                  (authorization.removeprefix("Bearer "), time.time())).fetchone()
    if not u: raise HTTPException(401, "Sign in again")
    return dict(u)

def metres(a, b, x, y):
    a, b, x, y = map(math.radians, (a, b, x, y))
    h = math.sin((x-a)/2)**2 + math.cos(a)*math.cos(x)*math.sin((y-b)/2)**2
    return 12742000 * math.asin(math.sqrt(h))

def save(photo):
    raw = photo.file.read(5_000_001)
    if len(raw) > 5_000_000: raise HTTPException(413, "Photo over 5 MB")
    try:
        img = Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception:
        raise HTTPException(422, "Not a valid image")
    name = f"{uuid.uuid4().hex}.jpg"
    img.save(DATA / name)  # re-encoding drops EXIF metadata
    return name, dhash(img)

def log(c, incident, actor, state):
    c.execute("INSERT INTO audit(incident,actor,state,at) VALUES(?,?,?,?)", (incident, actor, state, time.time()))

@app.post("/api/v1/incidents", status_code=201)
def report(description: str = Form(min_length=5, max_length=1000), lat: float = Form(ge=-90, le=90),
           lon: float = Form(ge=-180, le=180), severity: int = Form(ge=1, le=5), photo: UploadFile = File(),
           idempotency_key: str = Header(), u=Depends(user), c=Depends(db)):
    if u["role"] != "citizen": raise HTTPException(403, "Citizens only")
    old = c.execute("SELECT id FROM incidents WHERE reporter=? AND key=?", (u["id"], idempotency_key)).fetchone()
    if old: return {"id": old["id"]}
    cat = classify(description)
    name, ph = save(photo)
    near = [r for r in c.execute("SELECT * FROM incidents WHERE tenant=? AND state NOT IN ('verified','rejected')", (u["tenant"],))
            if (d := metres(lat, lon, r["lat"], r["lon"])) <= 200
            and ((r["category"] == cat and d <= 30) or similar(ph, r["phash"]))]
    s = severity / 5
    score, _ = priority({"severity": s, "safety": s, "recurrence": min(len(near)/3, 1), "reach": min(len(near)/5, 1), "age": 0})
    i = c.execute("INSERT INTO incidents(tenant,reporter,key,description,category,lat,lon,score,state,photo,duplicate_of,phash,created,due) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                  (u["tenant"], u["id"], idempotency_key, description, cat, lat, lon, score, "triaged", name,
                   near[0]["id"] if near else None, ph, time.time(), time.time() + 3600 * (24 if score >= 70 else 72 if score >= 40 else 168))).lastrowid
    log(c, i, u["id"], "submitted"); log(c, i, u["id"], "triaged")
    return {"id": i}

@app.get("/api/v1/incidents")
def incidents(u=Depends(user), c=Depends(db)):
    sql, args = "SELECT * FROM incidents WHERE tenant=?", [u["tenant"]]
    if u["role"] == "citizen": sql += " AND reporter=?"; args.append(u["id"])
    if u["role"] == "field_worker": sql += " AND state IN ('assigned','in_progress')"
    return [{k: r[k] for k in r.keys() if k not in ("key", "photo", "after_photo", "phash")}
            | {"overdue": r["state"] not in ("verified", "rejected") and time.time() > r["due"]} for r in c.execute(sql + " ORDER BY score DESC", args)]

@app.post("/api/v1/incidents/{i}/state")
def move(i: int, target: State = Form(), photo: UploadFile | None = File(None), u=Depends(user), c=Depends(db)):
    r = c.execute("SELECT * FROM incidents WHERE id=? AND tenant=?", (i, u["tenant"])).fetchone()
    if not r: raise HTTPException(404, "Not found")
    try: transition(State(r["state"]), target, u["role"])
    except PermissionError as e: raise HTTPException(409, str(e))
    if target == State.COMPLETED:
        if not photo: raise HTTPException(422, "After photo required")
        c.execute("UPDATE incidents SET after_photo=? WHERE id=?", (save(photo)[0], i))
    done = c.execute("UPDATE incidents SET state=? WHERE id=? AND state=?", (target.value, i, r["state"]))
    if not done.rowcount: raise HTTPException(409, "State changed, refresh")
    log(c, i, u["id"], target.value)
    return {"state": target}

@app.get("/api/v1/incidents/{i}/photo/{kind}")
def photo(i: int, kind: str, u=Depends(user), c=Depends(db)):
    r = c.execute("SELECT * FROM incidents WHERE id=? AND tenant=?", (i, u["tenant"])).fetchone()
    name = r and r["after_photo" if kind == "after" else "photo"]
    if not name or (u["role"] == "citizen" and r["reporter"] != u["id"]): raise HTTPException(404, "Not found")
    return FileResponse(DATA / name)

def supervisor(u=Depends(user)):
    if u["role"] != "supervisor": raise HTTPException(403, "Supervisors only")
    return u

@app.get("/api/v1/stats")
def stats(u=Depends(supervisor), c=Depends(db)):
    def q(sql, *a): return c.execute(sql, (u["tenant"], *a)).fetchall()
    return {
        "by_state": {r[0]: r[1] for r in q("SELECT state,COUNT(*) FROM incidents WHERE tenant=? GROUP BY state")},
        "overdue": q("SELECT COUNT(*) FROM incidents WHERE tenant=? AND state NOT IN ('verified','rejected') AND due<?", time.time())[0][0],
        "avg_resolution_hours": q("SELECT ROUND(AVG(a.at-i.created)/3600,1) FROM incidents i JOIN audit a ON a.incident=i.id AND a.state='verified' WHERE i.tenant=?")[0][0],
        "hotspots": [dict(r) for r in q("SELECT ROUND(lat,3) lat, ROUND(lon,3) lon, COUNT(*) reports FROM incidents WHERE tenant=? AND state!='rejected' GROUP BY 1,2 HAVING COUNT(*)>1 ORDER BY 3 DESC LIMIT 5")],
    }

@app.get("/api/v1/incidents/{i}/history")
def history(i: int, u=Depends(supervisor), c=Depends(db)):
    return [dict(r) for r in c.execute("SELECT a.state,a.at,x.name actor FROM audit a JOIN incidents i ON i.id=a.incident JOIN users x ON x.id=a.actor WHERE i.id=? AND i.tenant=? ORDER BY a.id", (i, u["tenant"]))]

@app.get("/health")
def health(c=Depends(db)):
    c.execute("SELECT 1")
    return {"status": "ok"}

@app.post("/api/v1/incidents/{i}/feedback", status_code=201)
def feedback(i: int, rating: int = Form(ge=1, le=5), comment: str = Form("", max_length=500), u=Depends(user), c=Depends(db)):
    r = c.execute("SELECT state FROM incidents WHERE id=? AND tenant=? AND reporter=?", (i, u["tenant"], u["id"])).fetchone()
    if not r: raise HTTPException(404, "Not found")
    if r["state"] != "verified": raise HTTPException(409, "Only verified work can be rated")
    done = c.execute("INSERT OR IGNORE INTO feedback VALUES(?,?,?)", (i, rating, comment))
    if not done.rowcount: raise HTTPException(409, "Already rated")
    return {"rating": rating}
