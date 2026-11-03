from fastapi.testclient import TestClient

from app.benchmark.generator import generate_doc
from app.database import Base, engine
from app.main import app


def setup_module():
    Base.metadata.drop_all(bind=engine)


def test_submit_review_flow():
    with TestClient(app) as client:  # startup seeds demo docs
        doc = generate_doc(5, 1, n_injections=1)
        r = client.post("/documents", json={"text": doc.text, "filename": "t.txt", "mode": "symbolic"})
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "inconsistent"
        assert body["facts"]
        item = body["inconsistencies"][0]

        r = client.post(f"/inconsistencies/{item['id']}/review", json={"decision": "confirmed"})
        assert r.json()["review_status"] == "confirmed"
        assert client.get(f"/documents/{body['id']}").json()["status"] == "reviewed"

        stats = client.get("/stats/dashboard").json()
        assert stats["total_documents"] >= 2
        assert client.get("/benchmark/sample").status_code == 200


def test_upload_rejects_unknown_type():
    with TestClient(app) as client:
        r = client.post("/documents/upload", files={"file": ("x.exe", b"abc")}, data={"mode": "symbolic"})
        assert r.status_code == 415
