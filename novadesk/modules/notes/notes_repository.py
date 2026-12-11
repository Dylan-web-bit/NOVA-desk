"""Modele notes : CRUD SQLite + recherche + categories."""
from novadesk.database.db import Database


class NotesRepository:
    def __init__(self, db: Database):
        self.db = db

    def create(self, title="", body="", category="General") -> int:
        cur = self.db.execute(
            "INSERT INTO notes (title, body, category) VALUES (?, ?, ?)",
            (title, body, category),
        )
        return cur.lastrowid

    def update(self, note_id: int, title: str, body: str, category: str):
        self.db.execute(
            "UPDATE notes SET title=?, body=?, category=?, "
            "updated_at=datetime('now','localtime') WHERE id=?",
            (title, body, category, note_id),
        )

    def delete(self, note_id: int):
        self.db.execute("DELETE FROM notes WHERE id=?", (note_id,))

    def get(self, note_id: int):
        rows = self.db.query("SELECT * FROM notes WHERE id=?", (note_id,))
        return dict(rows[0]) if rows else None

    def list_all(self, search: str = "", category: str = None):
        sql = "SELECT * FROM notes WHERE 1=1"
        params = []
        if search:
            sql += " AND (title LIKE ? OR body LIKE ?)"
            like = f"%{search}%"
            params += [like, like]
        if category and category != "Toutes":
            sql += " AND category=?"
            params.append(category)
        sql += " ORDER BY updated_at DESC"
        return [dict(r) for r in self.db.query(sql, params)]

    def categories(self):
        rows = self.db.query(
            "SELECT DISTINCT category FROM notes ORDER BY category"
        )
        return [r["category"] for r in rows]
