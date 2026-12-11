import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from novadesk.modules.file_transfer.transfer_service import TransferService, create_app


def make_service(tmp_path, mb=1, minutes=5):
    received = tmp_path / "received"; received.mkdir()
    share = tmp_path / "share"; share.mkdir()
    svc = TransferService(received, share, max_file_mb=mb, session_minutes=minutes)
    from novadesk.modules.file_transfer.transfer_service import TransferSession
    svc.session = TransferSession(code="123456", ttl_minutes=minutes)
    return svc


def test_auth_flow_and_upload(tmp_path):
    svc = make_service(tmp_path)
    client = TestClient(create_app(svc))

    r = client.post("/api/auth", json={"code": "000000"})
    assert r.status_code == 403
    r = client.post("/api/auth", json={"code": "123456"})
    assert r.status_code == 200
    token = r.json()["token"]

    r = client.get("/api/status")
    assert r.status_code == 401
    r = client.get("/api/status", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200

    r = client.post(
        "/api/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("note.txt", b"contenu de test", "text/plain")},
    )
    assert r.status_code == 200
    assert (svc.received_dir / "note.txt").read_bytes() == b"contenu de test"
    assert svc.received_count() == 1


def test_upload_rejects_bad_name_and_oversize(tmp_path):
    svc = make_service(tmp_path, mb=1)
    client = TestClient(create_app(svc))
    token = client.post("/api/auth", json={"code": "123456"}).json()["token"]
    hdr = {"Authorization": f"Bearer {token}"}

    r = client.post("/api/upload", headers=hdr, files={"file": ("../evil.txt", b"x", "text/plain")})
    assert r.status_code == 200
    assert (svc.received_dir / "evil.txt").exists()

    big = b"0" * (1024 * 1024 + 100)
    r = client.post("/api/upload", headers=hdr, files={"file": ("big.bin", big, "application/octet-stream")})
    assert r.status_code == 413
    assert not (svc.received_dir / "big.bin").exists()


def test_session_expiration(tmp_path):
    svc = make_service(tmp_path, minutes=-1)
    client = TestClient(create_app(svc))
    token = svc.session.token
    r = client.get("/api/status", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_download_shared(tmp_path):
    svc = make_service(tmp_path)
    (svc.share_dir / "partage.txt").write_text("donnees")
    client = TestClient(create_app(svc))
    token = client.post("/api/auth", json={"code": "123456"}).json()["token"]
    r = client.get("/api/files", headers={"Authorization": f"Bearer {token}"})
    assert r.json()["files"][0]["name"] == "partage.txt"
    r = client.get("/api/download/partage.txt", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200
    assert r.content == b"donnees"
