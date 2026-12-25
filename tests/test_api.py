import io, os, tempfile, unittest
os.environ.update(DATA_DIR=tempfile.mkdtemp(), DEMO="1")
from fastapi.testclient import TestClient
from PIL import Image
from backend.app.main import app
from backend.app.ml import classify

class FlowTest(unittest.TestCase):
    def test_report_to_verified(self):
        c = TestClient(app)
        def auth(n):
            t = c.post("/api/v1/login", data={"name": n, "password": "demo-pass-123"}).json()["token"]
            return {"Authorization": f"Bearer {t}"}
        buf = io.BytesIO(); Image.new("RGB", (8, 8)).save(buf, "PNG")
        files = {"photo": ("a.png", buf.getvalue())}
        cit, sup, wrk = auth("citizen"), auth("supervisor"), auth("worker")
        def send(key):
            return c.post("/api/v1/incidents", headers=cit | {"Idempotency-Key": key}, files=files,
                          data={"description": "Large pothole on road", "lat": 19, "lon": 72, "severity": 4}).json()["id"]
        first = send("a")
        self.assertEqual(send("a"), first)
        send("b")
        dup = [r for r in c.get("/api/v1/incidents", headers=sup).json() if r["duplicate_of"] == first]
        self.assertEqual(len(dup), 1)
        def move(h, target, **kw):
            return c.post(f"/api/v1/incidents/{first}/state", headers=h, data={"target": target}, **kw).status_code
        self.assertEqual(move(wrk, "assigned"), 409)
        self.assertEqual(move(sup, "assigned"), 200)
        self.assertEqual(move(wrk, "in_progress"), 200)
        self.assertEqual(move(wrk, "completed"), 422)
        self.assertEqual(move(wrk, "completed", files=files), 200)
        self.assertEqual(move(sup, "verified"), 200)
        def rate(): return c.post(f"/api/v1/incidents/{first}/feedback", headers=cit, data={"rating": 5}).status_code
        self.assertEqual([rate(), rate()], [201, 409])
        self.assertEqual(c.get("/health").json(), {"status": "ok"})
        self.assertEqual(c.get("/api/v1/stats", headers=cit).status_code, 403)
        self.assertEqual(c.get("/api/v1/stats", headers=sup).json()["by_state"]["verified"], 1)
        self.assertEqual(len(c.get(f"/api/v1/incidents/{first}/history", headers=sup).json()), 6)

    def test_login_lockout(self):
        c = TestClient(app)
        codes = [c.post("/api/v1/login", data={"name": "nobody", "password": "x"}).status_code for _ in range(6)]
        self.assertEqual(codes, [401] * 5 + [429])

    def test_classifier_smoke(self):
        self.assertEqual(classify("huge pothole in road"), "pothole")
        self.assertEqual(classify("कचरा जमा है"), "garbage")
