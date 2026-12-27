import pytest

from financial_app_server import FinancialAppServer
from note_repository import NoteRepository


@pytest.fixture
def client(database_url):
    """Keep test notes and memberships in a temporary database."""
    server = FinancialAppServer()
    server.app.config.update(TESTING=True, DATABASE=database_url)
    watchlists = server.get_watchlist_repository()
    watchlists.save_stock("resources", "002648", "卫星化学")
    watchlists.save_stock("info_gap", "002648", "卫星化学")
    watchlists.save_stock("resources", "300014", "亿纬锂能")
    return server.app.test_client()


def test_note_lifecycle(client):
    """Share notes across categories and require confirmation before deleting."""
    base = "/watchlists/resources/002648"
    url = base + "/info?section=notes"
    assert f'href="{base}/notes/new"' in client.get(url).text
    assert "New Note" in client.get(base + "/notes/new").text
    response = client.post(base + "/notes/new", data={
        "title": "第一篇", "content": "第一行\n<b>第二行</b>",
    })
    assert response.location == url
    page = client.get("/watchlists/info_gap/002648/info?section=notes").text
    assert "第一篇" in page and "第一行\n&lt;b&gt;第二行&lt;/b&gt;" in page
    assert "<b>第二行</b>" not in page

    edit_url = base + "/notes/1/edit"
    editor = client.get(edit_url).text
    assert 'value="第一篇"' in editor and 'href="' + url + '">Cancel' in editor
    edited = client.post(edit_url, data={"title": "Updated", "content": "New text"},
                         follow_redirects=True)
    assert "Updated" in edited.text and "第一篇" not in edited.text

    delete_url = base + "/notes/1/delete"
    assert client.get(delete_url).status_code == 405
    assert client.post(delete_url).status_code == 400
    assert "New text" in client.get(url).text
    deleted = client.post(delete_url, data={"confirm": "yes"}, follow_redirects=True)
    assert "No notes yet" in deleted.text
    assert client.get(edit_url).status_code == 404


def test_notes_survive_reopening(database_url):
    """Keep new notes first even after editing an older note."""
    path = database_url
    notes = NoteRepository(path)
    first = notes.add_note("002648", "One", "Original")
    second = notes.add_note("002648", "Two", "Another")
    created_at = notes.get_note("002648", first)["created_at"]
    notes.update_note("002648", first, "Edited", "Revised")

    rows = NoteRepository(path).list_notes("002648")
    assert [row["id"] for row in rows] == [second, first]
    assert rows[1]["created_at"] == created_at
    assert rows[1]["content"] == "Revised"


@pytest.mark.parametrize("title, content", [("  ", "Draft"), ("Title", " \n ")])
def test_required_note_fields(client, title, content):
    """Reject blank fields and preserve the submitted text in the editor."""
    base = "/watchlists/resources/002648"
    page = client.post(base + "/notes/new", data={"title": title, "content": content})
    assert page.status_code == 400
    assert "Enter both a title and content." in page.text
    assert (title.strip() or content) in page.text
    assert "No notes yet" in client.get(base + "/info?section=notes").text


def test_other_stock_cannot_access_note(client):
    """Check both the stock code and membership before reading or changing a note."""
    base = "/watchlists/resources/002648"
    data = {"title": "Private", "content": "Original note"}
    client.post(base + "/notes/new", data=data)
    assert client.post("/watchlists/recent_ipos/002648/notes/new", data=data).status_code == 404
    other = "/watchlists/resources/300014"
    assert "Original note" not in client.get(other + "/info?section=notes").text
    assert client.get(other + "/notes/1/edit").status_code == 404
    assert client.post(other + "/notes/1/edit", data=data).status_code == 404
    assert client.post(other + "/notes/1/delete", data={"confirm": "yes"}).status_code == 404
    client.post(base + "/remove")
    assert "Original note" in client.get("/watchlists/info_gap/002648/info?section=notes").text
