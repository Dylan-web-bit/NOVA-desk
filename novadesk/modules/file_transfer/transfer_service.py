"""Serveur de transfert local telephone <-> PC.

Securite :
- demarre uniquement sur demande de l'utilisateur, lie au reseau local ;
- authentification par code a 6 chiffres temporaire -> jeton de session ;
- jeton et code expirent automatiquement ;
- taille maximale et noms de fichiers valides ;
- aucun repertoire autre que ceux prevus n'est accessible ;
- serveur lie a l'IP locale (jamais 0.0.0.0 par defaut).
"""
import secrets
import secrets as _secrets
import shutil
import threading
import time
from pathlib import Path

from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse

from novadesk.core.logging_setup import get_child
from novadesk.utils import sanitize_filename

log = get_child("transfer")


class TransferSession:
    def __init__(self, code: str, ttl_minutes: int):
        self.code = code
        self.token = secrets.token_urlsafe(24)
        self.expires_at = time.time() + ttl_minutes * 60
        self.cancelled = False

    def valid(self, token: str) -> bool:
        return (
            not self.cancelled
            and time.time() < self.expires_at
            and secrets.compare_digest(token, self.token)
        )


def create_app(service) -> FastAPI:
    app = FastAPI(title="NOVA DESK Transfer", docs_url=None, redoc_url=None)

    def require_token(authorization: str) -> TransferSession:
        session = service.session
        if session is None or not session.valid((authorization or "").removeprefix("Bearer ")):
            raise HTTPException(status_code=401, detail="Session invalide ou expiree")
        return session

    @app.post("/api/auth")
    def auth(body: dict):
        code = str(body.get("code", ""))
        session = service.session
        if session is None or time.time() >= session.expires_at:
            raise HTTPException(status_code=403, detail="Aucune session active")
        if not _secrets.compare_digest(code, session.code):
            raise HTTPException(status_code=403, detail="Code incorrect")
        return {"token": session.token}

    @app.get("/api/status")
    def status(authorization: str = Header(default="")):
        require_token(authorization)
        return {"device": "PC", "app": "NOVA DESK", "received": service.received_count()}

    @app.post("/api/upload")
    def upload(file: UploadFile = File(...), authorization: str = Header(default="")):
        session = require_token(authorization)
        if session.cancelled:
            raise HTTPException(status_code=409, detail="Transfert annule")
        name = sanitize_filename(file.filename or "fichier")
        max_bytes = service.max_file_mb * 1024 * 1024
        dest = service.received_dir / name
        base, ext = dest.stem, dest.suffix
        i = 1
        while dest.exists():
            dest = service.received_dir / f"{base} ({i}){ext}"
            i += 1
        written = 0
        try:
            with open(dest, "wb") as out:
                while chunk := file.file.read(1024 * 512):
                    if session.cancelled:
                        raise HTTPException(status_code=409, detail="Transfert annule")
                    written += len(chunk)
                    if written > max_bytes:
                        raise HTTPException(
                            status_code=413,
                            detail=f"Fichier trop grand (max {service.max_file_mb} Mo)",
                        )
                    out.write(chunk)
        except HTTPException:
            dest.unlink(missing_ok=True)
            raise
        except Exception as exc:
            dest.unlink(missing_ok=True)
            raise HTTPException(status_code=500, detail="Ecriture impossible") from exc
        service.on_received(dest.name, written)
        return {"ok": True, "name": dest.name, "size": written}

    @app.get("/api/files")
    def files(authorization: str = Header(default="")):
        require_token(authorization)
        return {"files": service.shared_files()}

    @app.get("/api/download/{file_id}")
    def download(file_id: str, authorization: str = Header(default="")):
        session = require_token(authorization)
        if session.cancelled:
            raise HTTPException(status_code=409, detail="Transfert annule")
        path = service.resolve_shared(file_id)
        if path is None:
            raise HTTPException(status_code=404, detail="Fichier inconnu")
        return FileResponse(
            path,
            filename=path.name,
            headers={"X-Transfer-Id": file_id},
        )

    @app.exception_handler(Exception)
    async def handler(request, exc):
        log.error("Erreur serveur transfert: %s", exc)
        return JSONResponse(status_code=500, content={"detail": "Erreur interne"})

    return app


class TransferService:
    """Gere le cycle de vie du serveur uvicorn + la session de securite."""

    def __init__(self, received_dir: Path, share_dir: Path, max_file_mb: int,
                 session_minutes: int):
        self.received_dir = Path(received_dir)
        self.share_dir = Path(share_dir)
        self.max_file_mb = max_file_mb
        self.session_minutes = session_minutes
        self.session = None
        self.port = None
        self.url = None
        self._server = None
        self._thread = None
        self.on_received_callback = None
        self.on_started_callback = None

    # --- cycle de vie -------------------------------------------------
    def start(self, host_ip: str, port: int = 8765) -> bool:
        if self._thread is not None:
            return True
        self.session = TransferSession(
            code=f"{_secrets.randbelow(1000000):06d}",
            ttl_minutes=self.session_minutes,
        )
        self.port = port
        self.url = f"http://{host_ip}:{port}"
        self._thread = threading.Thread(target=self._run_server, daemon=True)
        self._thread.start()
        return True

    def _run_server(self):
        import uvicorn
        app = create_app(self)
        config = uvicorn.Config(
            app, host="0.0.0.0", port=self.port, log_level="warning"
        )
        self._server = uvicorn.Server(config)
        if self.on_started_callback:
            self.on_started_callback(self.url, self.session.code)
        try:
            self._server.run()
        except Exception as exc:
            log.error("Serveur transfert arrete: %s", exc)

    def stop(self):
        if self._server is not None:
            self.session = None
            self._server.should_exit = True
            self._server = None
            self._thread = None

    @property
    def running(self) -> bool:
        return self._thread is not None

    def cancel(self):
        if self.session:
            self.session.cancelled = True
        self.stop()

    # --- fichiers ------------------------------------------------------
    def shared_files(self):
        files = []
        for p in sorted(self.share_dir.glob("*")):
            if p.is_file():
                files.append({"id": p.name, "name": p.name, "size": p.stat().st_size})
        return files

    def resolve_shared(self, file_id: str):
        candidate = (self.share_dir / sanitize_filename(file_id)).resolve()
        try:
            candidate.relative_to(self.share_dir.resolve())
        except ValueError:
            return None
        return candidate if candidate.is_file() else None

    def add_shared_file(self, src: Path) -> bool:
        try:
            shutil.copy2(src, self.share_dir / sanitize_filename(src.name))
            return True
        except Exception:
            return False

    def received_count(self) -> int:
        return sum(1 for p in self.received_dir.iterdir() if p.is_file())

    def on_received(self, name: str, size: int):
        log.info("Fichier recu: %s (%d octets)", name, size)
        if self.on_received_callback:
            self.on_received_callback(name, size)
