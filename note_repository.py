from datetime import datetime

from database import connect


class NoteRepository:
    """Store plain-text notes by stock code across all watchlists."""

    def __init__(self, database_url):
        self.database_url = database_url

    def list_notes(self, code):
        """List the company's newest notes first, breaking ties by ID."""
        with connect(self.database_url) as db:
            return db.execute("""
                SELECT * FROM notes WHERE code = %s
                ORDER BY created_at DESC, id DESC
            """, (code,)).fetchall()

    def get_note(self, code, note_id):
        """Find one note belonging to the selected company."""
        with connect(self.database_url) as db:
            return db.execute(
                "SELECT * FROM notes WHERE code = %s AND id = %s", (code, note_id)
            ).fetchone()

    def add_note(self, code, title, content):
        """Save a new note and return its ID."""
        created_at = datetime.now().isoformat(timespec="seconds")
        with connect(self.database_url) as db:
            cursor = db.execute("""
                INSERT INTO notes (code, title, content, created_at) VALUES (%s, %s, %s, %s)
                RETURNING id
            """, (code, title, content, created_at))
            return cursor.fetchone()["id"]

    def update_note(self, code, note_id, title, content):
        """Change the title and body without changing the creation time."""
        with connect(self.database_url) as db:
            cursor = db.execute("""
                UPDATE notes SET title = %s, content = %s WHERE code = %s AND id = %s
            """, (title, content, code, note_id))
            return cursor.rowcount == 1

    def delete_note(self, code, note_id):
        """Delete only the selected company's matching note."""
        with connect(self.database_url) as db:
            cursor = db.execute(
                "DELETE FROM notes WHERE code = %s AND id = %s", (code, note_id)
            )
            return cursor.rowcount == 1
