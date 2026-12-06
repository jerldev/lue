"""Independent acceptance probes for HTML notes, quotes and the notes modal.

Pins the PDF-filename mapping, the corrupt-file guard for non-UTF-8 files,
scroll reachability in the notes modal, Markdown preservation and herdr
parity for quote input.
"""

import hashlib
import io

import pytest
from rich.console import Console

from lue import input_handler, notes, notes_html, ui
from lue.reader import Lue


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class MenuReader:
    pass


def _menu_reader(total=30):
    reader = MenuReader()
    reader.notes_menu_entries = [
        {"id": i, "type": "nota", "text": "entrada %02d" % i, "author": "",
         "position": "", "timestamp": "t"}
        for i in range(1, total + 1)
    ]
    reader.notes_menu_filter = "all"
    reader.notes_menu_selection_idx = 0
    reader.notes_menu_scroll_offset = 0
    reader.notes_menu_error = ""
    reader._filtered_notes_entries = lambda: reader.notes_menu_entries
    return reader


def _render_menu(reader, height=20):
    panel, _, _ = ui.render_notes_menu_overlay(reader, 80, height)
    console = Console(width=80, record=True, file=io.StringIO())
    console.print(panel)
    return console.export_text()


def test_pdf_filename_maps_to_stem_html(tmp_path, monkeypatch):
    """S1: El quijote.pdf -> <Documents>/LUE/El quijote.html."""
    for name in ("_initialize_state", "_initialize_tts", "_load_content",
                 "_initialize_progress", "_initialize_ui_state"):
        monkeypatch.setattr(Lue, name, lambda self, *a, **k: None)
    reader = Lue("/books/El quijote.pdf", None)
    assert reader.book_title == "El quijote"
    path = notes.get_notes_path(reader.book_title, documents_dir=tmp_path)
    assert path == tmp_path / "LUE" / "El quijote.html"


def test_invalid_utf8_notes_file_raises_notesfileerror(tmp_path):
    """S1/T1: an unreadable non-UTF-8 notes file is preserved, not overwritten."""
    path = tmp_path / "LUE" / "Libro roto.html"
    path.parent.mkdir()
    path.write_bytes(b"\xff\xfe<html><body>notas</body></html>")
    before = _hash(path)
    with pytest.raises(notes.NotesFileError):
        notes.load_notes("Libro roto", documents_dir=tmp_path)
    with pytest.raises(notes.NotesFileError):
        notes.append_note("Libro roto", "texto", documents_dir=tmp_path)
    assert _hash(path) == before


def test_note_save_reports_invalid_utf8_without_crashing(tmp_path, monkeypatch):
    """S1/T1: the reader keeps the note text and shows the corrupt-file error."""
    path = tmp_path / "LUE" / "Libro roto.html"
    path.parent.mkdir()
    path.write_bytes(b"\xff\xfe<html><body>notas</body></html>")
    before = _hash(path)
    monkeypatch.setattr(notes, "get_documents_dir", lambda: tmp_path)
    reader = Lue.__new__(Lue)
    reader.book_title = "Libro roto"
    reader.note_input_mode = True
    reader.note_buffer = "no perder"
    reader.note_error = ""
    reader.chapter_idx = 0
    reader.paragraph_idx = 0
    reader.is_paused = True
    reader._set_status = lambda message: None
    reader._handle_note_save()
    assert reader.note_input_mode is True
    assert reader.note_buffer == "no perder"
    assert "dañado" in reader.note_error
    assert _hash(path) == before


def test_notes_modal_scroll_reaches_every_entry(monkeypatch):
    """S7: at a common 80x20 terminal every entry must become visible."""
    reader = _menu_reader()
    monkeypatch.setattr(ui, "get_terminal_size", lambda: (80, 20))
    seen = set()
    text = ""
    for index in range(30):
        reader.notes_menu_selection_idx = index
        Lue._update_notes_menu_scroll(reader)
        text = _render_menu(reader, 20)
        seen.update(i for i in range(1, 31) if "entrada %02d" % i in text)
    assert seen == set(range(1, 31))
    assert "entrada 30" in text


def test_generated_html_is_standalone_tokyo_night_and_semantic():
    """S2/S3/S4/S5: offline shell, palette, tags, semantic cards, copy hooks."""
    entry = {
        "id": 1, "type": "cita", "text": "La libertad es la conciencia.",
        "author": "Hegel", "position": "cap 1", "timestamp": "05/03/2024 14:30:05",
    }
    html = notes_html.generate_html("El quijote", [entry], file_name="El quijote.html",
                                    file_id="abc123", generated_at_ms=1700000000000)
    assert "http://" not in html and "https://" not in html
    assert "<link" not in html and "src=" not in html
    assert "<article" in html and "<figure" in html and "<blockquote>" in html
    assert "<figcaption" in html and "<cite>" in html
    assert "#nota" in html and "#citas" in html and "btn-copy" in html
    for color in ("#1a1b26", "#16161e", "#24283b", "#c0caf5", "#565f89",
                  "#414868", "#7aa2f7", "#bb9af7", "#7dcfff", "#9ece6a",
                  "#e0af68", "#ff9e64", "#f7768e"):
        assert color in html
    assert "localStorage" in html and "showOpenFilePicker" in html
    assert "createWritable" in html


def test_old_markdown_notes_are_never_touched(tmp_path):
    """S8: old .md notes (plain or inside LUE) survive new HTML writes."""
    plain = tmp_path / "El quijote.md"
    in_lue = tmp_path / "LUE" / "El quijote.md"
    in_lue.parent.mkdir()
    plain.write_text("# viejo\n", encoding="utf-8")
    in_lue.write_text("# viejo lue\n", encoding="utf-8")
    before = (_hash(plain), _hash(in_lue))
    notes.append_note("El quijote", "nueva", documents_dir=tmp_path)
    notes.append_note("El quijote", "cita", note_type="cita", author="X",
                      documents_dir=tmp_path)
    assert (_hash(plain), _hash(in_lue)) == before


class InputStub:
    def __init__(self, **overrides):
        self.note_input_mode = False
        self.show_search = False
        self.search_input_mode = False
        self.quote_input_mode = False
        self.show_notes_menu = False
        self.show_bookmark_menu = False
        self.show_recent_menu = False
        self.show_chapter_index = False
        self.show_voice_menu = False
        self.commands = []
        for key, value in overrides.items():
            setattr(self, key, value)

    def post_command(self, cmd):
        self.commands.append(cmd)


def _quote_commands(monkeypatch, herdr):
    if herdr:
        monkeypatch.setenv("HERDR_ENV", "1")
    else:
        monkeypatch.delenv("HERDR_ENV", raising=False)
    stub = InputStub(quote_input_mode=True)
    for key in ("H", "e", "g", "e", "l", " ", "ñ", "😀", "\x7f", "\r", "\x1b"):
        input_handler._process_normal_key(stub, key)
    return stub.commands


def test_quote_input_is_identical_inside_and_outside_herdr(monkeypatch):
    """S9: quote typing/backspace/Enter/Esc does not depend on HERDR_ENV."""
    outside = _quote_commands(monkeypatch, False)
    inside = _quote_commands(monkeypatch, True)
    expected = [("quote_char", c) for c in ("H", "e", "g", "e", "l", " ", "ñ", "😀")]
    expected += ["quote_backspace", "quote_save", "quote_cancel"]
    assert outside == expected
    assert inside == expected
