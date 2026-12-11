import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from novadesk.core.settings import Settings
from novadesk.database.db import Database
from novadesk.modules.notes.notes_repository import NotesRepository
from novadesk.modules.file_transfer.transfer_service import TransferService
from novadesk.utils import sanitize_filename, format_bytes


def test_settings_roundtrip(tmp_path):
    path = tmp_path / "settings.json"
    s = Settings(path)
    assert s.get("general.theme") == "dark"
    s.set("general.theme", "light")
    s2 = Settings(path)
    assert s2.get("general.theme") == "light"
    assert s2.get("transfer.max_file_mb") == 500


def test_notes_crud_and_search(tmp_path):
    db = Database(tmp_path / "test.db")
    repo = NotesRepository(db)
    a = repo.create("Courses", "acheter du pain", "Perso")
    b = repo.create("Reunion", "preparer slides", "Travail")
    assert repo.get(a)["title"] == "Courses"
    assert {n["id"] for n in repo.list_all()} == {a, b}
    assert [n["id"] for n in repo.list_all(search="pain")] == [a]
    assert [n["id"] for n in repo.list_all(category="Travail")] == [b]
    repo.update(a, "Courses", "pain + lait", "Perso")
    assert repo.get(a)["body"] == "pain + lait"
    assert "Perso" in repo.categories()
    repo.delete(b)
    assert repo.get(b) is None


def test_sanitize_filename():
    assert sanitize_filename('../../etc/passwd') == "etcpasswd"
    assert sanitize_filename('a<b>:c?.txt') == "abc.txt"
    assert sanitize_filename('') == "sans_nom"
    assert len(sanitize_filename('x' * 500)) <= 150


def test_format_bytes():
    assert format_bytes(0) == "0.0 o"
    assert "Ko" in format_bytes(1024)
    assert "Mo" in format_bytes(1024 * 1024)


def test_transfer_service_shared_files(tmp_path):
    received = tmp_path / "received"
    share = tmp_path / "share"
    received.mkdir(); share.mkdir()
    (share / "doc.txt").write_text("hello")
    svc = TransferService(received, share, max_file_mb=10, session_minutes=5)
    files = svc.shared_files()
    assert len(files) == 1 and files[0]["name"] == "doc.txt"
    assert svc.resolve_shared("doc.txt") is not None
    assert svc.resolve_shared("../secret.txt") is None
    assert svc.resolve_shared("inconnu.txt") is None
    assert not svc.running


def test_chat_history_persistence(tmp_path):
    from novadesk.core.settings import Settings
    from novadesk.modules.ai_assistant.assistant import AssistantEngine
    from novadesk.core.settings import DEFAULTS

    s = Settings(tmp_path / "settings.json")
    db = Database(tmp_path / "test.db")
    engine = AssistantEngine(s, None, {}, db=db)
    engine._remember("bonjour", "salut !")
    engine._remember("ca va ?", "tres bien")
    engine2 = AssistantEngine(s, None, {}, db=db)
    assert engine2.history[0] == {"role": "user", "content": "bonjour"}
    assert engine2.history[-1]["content"] == "tres bien"
    engine2.clear_history()
    assert engine2.history == []
    engine3 = AssistantEngine(s, None, {}, db=db)
    assert engine3.history == []
