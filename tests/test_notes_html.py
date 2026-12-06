"""Tests for the standalone HTML notes generator (Tokyo Night).

The generated file is a single offline HTML5 document: a static shell with
semantic templates for notes and quotes, an embedded JSON data block, and
an app script that renders, edits and persists entries.
"""

import shutil
import subprocess

import pytest

from lue import notes_html

NOTA = {
    "id": 1,
    "type": "nota",
    "text": "Idea clave sobre el capítulo.",
    "author": "",
    "position": "cap 1, párrafo 2",
    "timestamp": "05/03/2024 14:30:05",
}
CITA = {
    "id": 2,
    "type": "cita",
    "text": "La libertad es la conciencia de la necesidad.",
    "author": "G. W. F. Hegel",
    "position": "cap 2, párrafo 7",
    "timestamp": "05/03/2024 15:31:06",
}


def make_html(entries=None, title="El quijote", time_format="24h"):
    return notes_html.generate_html(
        title,
        list(entries or []),
        time_format=time_format,
        file_name="El quijote.html",
        file_id="abc123",
        generated_at_ms=1700000000000,
    )


class TestStandaloneShell:
    def test_html5_doctype_and_no_external_assets(self):
        html = make_html([NOTA, CITA])
        assert html.lstrip().lower().startswith("<!doctype html>")
        assert '<meta charset="utf-8">' in html
        assert "<style>" in html
        assert "<script>" in html
        assert "<link" not in html
        assert "http://" not in html
        assert "https://" not in html

    def test_templates_use_semantic_html5(self):
        html = make_html([NOTA, CITA])
        assert "<article" in html
        assert "<figure" in html
        assert "<blockquote>" in html
        assert "<figcaption" in html
        assert "<cite" in html

    def test_tags_for_notes_and_quotes(self):
        html = make_html([NOTA, CITA])
        assert "#nota" in html
        assert "#citas" in html

    def test_copy_buttons_exist_for_both_card_types(self):
        html = make_html([NOTA, CITA])
        assert html.count("btn-copy") >= 2
        assert "Copiar" in html

    def test_tokyo_night_palette(self):
        html = make_html().lower()
        for color in ("#1a1b26", "#c0caf5", "#7aa2f7", "#bb9af7", "#7dcfff", "#9ece6a", "#f7768e"):
            assert color in html

    def test_escapes_book_title(self):
        html = make_html(title='<El "quijote"> & cía')
        assert '<El "quijote">' not in html
        assert "&lt;El &quot;quijote&quot;&gt;" in html

    def test_embedding_survives_script_tags_in_note_text(self):
        hostile = dict(NOTA, text="antes </script><script>alert(1)</script> después")
        html = make_html([hostile])
        assert "</script><script>alert(1)" not in html
        data = notes_html.extract_data(html)
        assert data["notes"][0]["text"] == hostile["text"]

    def test_time_format_is_embedded(self):
        html = make_html(time_format="12h")
        assert notes_html.extract_data(html)["timeFormat"] == "12h"


class TestPersistenceHooks:
    def test_includes_file_system_access_and_fallback(self):
        js = notes_html.APP_JS
        assert "showOpenFilePicker" in js
        assert "createWritable" in js
        assert "navigator.clipboard" in js
        assert "localStorage" in js
        assert "Blob" in js
        assert "textContent" in js

    def test_links_by_file_identity_not_only_name(self):
        js = notes_html.APP_JS
        assert "fileId" in js
        assert "no es el que est" in js


class TestDataExtraction:
    def test_roundtrip_entries(self):
        data = notes_html.extract_data(make_html([NOTA, CITA]))
        assert data["bookTitle"] == "El quijote"
        assert data["fileName"] == "El quijote.html"
        assert data["fileId"] == "abc123"
        assert data["notes"] == [NOTA, CITA]

    def test_missing_data_script_raises(self):
        with pytest.raises(ValueError):
            notes_html.extract_data("<html><body>nada</body></html>")

    def test_broken_json_raises(self):
        html = '<script id="notes-data" type="application/json">{nope}</script>'
        with pytest.raises(ValueError):
            notes_html.extract_data(html)

    def test_invalid_shape_raises(self):
        html = '<script id="notes-data" type="application/json">[]</script>'
        with pytest.raises(ValueError):
            notes_html.extract_data(html)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_app_js_is_valid_javascript(tmp_path):
    source = tmp_path / "app.js"
    source.write_text(notes_html.APP_JS, encoding="utf-8")
    result = subprocess.run(
        [shutil.which("node"), "--check", str(source)],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
