"""Notes and quotes inside Lue: selection -> quote, modal, and persistence.

Covers the integration contract: note saves go through the HTML API with the
book title (not a Markdown path), Enter after a drag opens a manual author
prompt and stores a #citas entry in the same file, and the notes modal lists,
filters and opens the HTML with the default browser.
"""

import asyncio
import json
from pathlib import Path

import pytest

from lue import input_handler, notes, notes_html, ui
from lue.reader import Lue


def make_reader(**overrides):
    reader = Lue.__new__(Lue)
    reader.book_title = "El quijote"
    reader.is_paused = True
    reader.chapter_idx = 2
    reader.paragraph_idx = 4
    reader.show_search = False
    reader.search_input_mode = False
    reader.note_input_mode = False
    reader.note_buffer = ""
    reader.note_error = ""
    reader.quote_input_mode = False
    reader.quote_author_buffer = ""
    reader.quote_error = ""
    reader.quote_pending_text = ""
    reader.quote_pending_position = ""
    reader.quote_candidate_text = ""
    reader.quote_candidate_position = ""
    reader.selection_action_active = False
    reader.selection_press_screen = None
    reader.selection_active = False
    reader.selection_start = None
    reader.selection_end = None
    reader.show_notes_menu = False
    reader.notes_menu_entries = []
    reader.notes_menu_filter = "all"
    reader.notes_menu_selection_idx = 0
    reader.notes_menu_scroll_offset = 0
    reader.notes_menu_error = ""
    reader.pending_commands = []
    reader.statuses = []
    reader.status_message = ""
    reader.status_message_until = 0.0

    def set_status(message):
        reader.statuses.append(message)
        reader.status_message = message

    reader._set_status = set_status
    for key, value in overrides.items():
        setattr(reader, key, value)
    return reader


class InputStub:
    def __init__(self, **overrides):
        self.note_input_mode = False
        self.show_search = False
        self.search_input_mode = False
        self.quote_input_mode = False
        self.show_notes_menu = False
        self.show_bookmark_menu = False
        self.running = True
        self.commands = []
        for key, value in overrides.items():
            setattr(self, key, value)

    def post_command(self, cmd):
        self.commands.append(cmd)


@pytest.fixture
def no_render(monkeypatch):
    async def fake_display(reader):
        return None

    monkeypatch.setattr(ui, "display_ui", fake_display)
    return fake_display


@pytest.fixture
def saved(monkeypatch):
    calls = []

    def fake_append(book_title, text, position="", timestamp_str=None,
                    note_type="nota", author="", documents_dir=None):
        entry = {
            "id": len(calls) + 1,
            "type": note_type,
            "text": text,
            "author": author,
            "position": position,
            "timestamp": "ts",
        }
        calls.append({"book_title": book_title, "entry": entry})
        return entry

    monkeypatch.setattr(notes, "append_note", fake_append)
    return calls


class TestNoteSaving:
    def test_save_uses_html_api_with_book_title_and_position(self, no_render, saved):
        reader = make_reader(note_input_mode=True, note_buffer="  idea clave  ")
        reader._handle_note_save()
        assert saved[0]["book_title"] == "El quijote"
        entry = saved[0]["entry"]
        assert entry["text"] == "idea clave"
        assert entry["type"] == "nota"
        assert entry["position"] == "cap 3, párrafo 5"
        assert reader.note_input_mode is False
        assert reader.note_buffer == ""
        assert any("Nota guardada" in status for status in reader.statuses)

    def test_disk_error_keeps_the_text_for_retry(self, no_render, monkeypatch):
        def boom(*args, **kwargs):
            raise OSError("disk full")

        monkeypatch.setattr(notes, "append_note", boom)
        reader = make_reader(note_input_mode=True, note_buffer="no perder")
        reader._handle_note_save()
        assert reader.note_input_mode is True
        assert reader.note_buffer == "no perder"
        assert "No se pudo" in reader.note_error

    def test_corrupt_notes_file_is_never_overwritten(self, no_render, monkeypatch):
        def boom(*args, **kwargs):
            raise notes.NotesFileError("roto")

        monkeypatch.setattr(notes, "append_note", boom)
        reader = make_reader(note_input_mode=True, note_buffer="no pisar")
        reader._handle_note_save()
        assert reader.note_input_mode is True
        assert "dañado" in reader.note_error


class TestSelectionToQuote:
    def test_release_offers_actions_without_copying(self, no_render, monkeypatch):
        reader = make_reader()
        reader.selection_press_screen = (10, 5)
        reader.selection_active = True
        reader.selection_start = (0, 0)
        reader.selection_end = (0, 6)
        copied = []
        monkeypatch.setattr(Lue, "_get_selected_text", lambda self: "texto elegido")
        monkeypatch.setattr(Lue, "_copy_to_clipboard", lambda self, text: copied.append(text) or True)
        asyncio.run(Lue._handle_selection_release(reader, (12, 6)))
        assert copied == []
        assert reader.selection_active is True
        assert reader.selection_action_active is True
        assert reader.quote_candidate_text == "texto elegido"
        assert reader.quote_candidate_position == "cap 3, párrafo 5"

    def test_copy_action_copies_the_kept_selection(self, no_render, monkeypatch):
        reader = make_reader(
            selection_action_active=True,
            quote_candidate_text="texto elegido",
            quote_candidate_position="cap 3, párrafo 5",
        )
        copied = []
        monkeypatch.setattr(Lue, "_copy_to_clipboard", lambda self, text: copied.append(text) or True)

        async def scenario():
            assert reader._handle_selection_copy_action() is True
            await asyncio.sleep(0)

        asyncio.run(scenario())
        assert copied == ["texto elegido"]
        assert reader.selection_action_active is False
        assert reader.quote_candidate_text == ""
        assert "Copiado" in reader.status_message

    def test_escape_cancels_the_selection_action(self, no_render):
        reader = make_reader(
            selection_action_active=True,
            quote_candidate_text="texto elegido",
            quote_candidate_position="cap 3, párrafo 5",
            selection_active=True,
            selection_start=(0, 0),
            selection_end=(0, 6),
        )

        async def scenario():
            assert reader._handle_escape() is True
            await asyncio.sleep(0)

        asyncio.run(scenario())
        assert reader.selection_action_active is False
        assert reader.selection_active is False
        assert reader.quote_candidate_text == ""

    def test_enter_opens_the_author_prompt(self, no_render):
        reader = make_reader(quote_candidate_text="La libertad…", quote_candidate_position="cap 2, párrafo 7")
        started = asyncio.run(Lue._handle_start_quote(reader))
        assert started is True
        assert reader.quote_input_mode is True
        assert reader.quote_pending_text == "La libertad…"
        assert reader.quote_pending_position == "cap 2, párrafo 7"
        assert reader.quote_candidate_text == ""
        assert reader.quote_author_buffer == ""

    def test_save_stores_a_quote_with_the_manual_author(self, no_render, saved):
        reader = make_reader(
            quote_input_mode=True,
            quote_author_buffer="  G. W. F. Hegel ",
            quote_pending_text="La libertad es la conciencia de la necesidad.",
            quote_pending_position="cap 2, párrafo 7",
        )
        reader._save_quote()
        entry = saved[0]["entry"]
        assert entry["type"] == "cita"
        assert entry["author"] == "G. W. F. Hegel"
        assert saved[0]["book_title"] == "El quijote"
        assert entry["position"] == "cap 2, párrafo 7"
        assert reader.quote_input_mode is False
        assert any("Cita guardada" in status for status in reader.statuses)

    def test_empty_author_cancels_without_writing(self, no_render, saved):
        reader = make_reader(
            quote_input_mode=True,
            quote_author_buffer="   ",
            quote_pending_text="texto",
        )
        reader._save_quote()
        assert saved == []
        assert reader.quote_input_mode is False
        assert reader.quote_pending_text == ""

    def test_write_error_keeps_the_author_prompt(self, no_render, monkeypatch):
        def boom(*args, **kwargs):
            raise OSError("disk full")

        monkeypatch.setattr(notes, "append_note", boom)
        reader = make_reader(
            quote_input_mode=True,
            quote_author_buffer="Hegel",
            quote_pending_text="texto",
        )
        reader._save_quote()
        assert reader.quote_input_mode is True
        assert "No se pudo" in reader.quote_error


class TestNotesModal:
    @pytest.fixture
    def entries(self, monkeypatch):
        data = [
            {"id": 1, "type": "nota", "text": "nota uno", "author": "", "position": "cap 1", "timestamp": "t1"},
            {"id": 2, "type": "cita", "text": "cita dos", "author": "Hegel", "position": "cap 2", "timestamp": "t2"},
        ]
        monkeypatch.setattr(notes, "load_notes", lambda title: list(data))
        return data

    def test_toggle_loads_entries_and_filters(self, no_render, entries):
        reader = make_reader()
        asyncio.run(Lue._handle_toggle_notes_menu(reader))
        assert reader.show_notes_menu is True
        assert reader.notes_menu_entries == entries
        assert len(reader._filtered_notes_entries()) == 2

        async def cycle():
            reader._cycle_notes_menu_filter()
            await asyncio.sleep(0)
            assert reader.notes_menu_filter == "nota"
            assert [e["id"] for e in reader._filtered_notes_entries()] == [1]
            reader._cycle_notes_menu_filter()
            await asyncio.sleep(0)
            assert reader.notes_menu_filter == "citas"
            assert [e["id"] for e in reader._filtered_notes_entries()] == [2]
            reader._cycle_notes_menu_filter()
            await asyncio.sleep(0)
            assert reader.notes_menu_filter == "all"
            assert len(reader._filtered_notes_entries()) == 2

        asyncio.run(cycle())

    def test_corrupt_file_shows_an_error_without_crashing(self, no_render, monkeypatch):
        def boom(title):
            raise notes.NotesFileError("roto")

        monkeypatch.setattr(notes, "load_notes", boom)
        reader = make_reader()
        asyncio.run(Lue._handle_toggle_notes_menu(reader))
        assert reader.show_notes_menu is True
        assert reader.notes_menu_entries == []
        assert reader.notes_menu_error

    def test_navigation_wraps_both_ways(self, no_render, entries):
        reader = make_reader(show_notes_menu=True, notes_menu_entries=entries)
        asyncio.run(Lue._handle_notes_menu_command(reader, "prev_sentence"))
        assert reader.notes_menu_selection_idx == 1
        asyncio.run(Lue._handle_notes_menu_command(reader, "next_sentence"))
        assert reader.notes_menu_selection_idx == 0

    def test_enter_opens_the_html_and_reports_missing_file(self, no_render, entries, monkeypatch):
        opened = []
        monkeypatch.setattr(notes, "open_notes_in_browser", lambda title: opened.append(title) or True)
        reader = make_reader(show_notes_menu=True, notes_menu_entries=entries)
        asyncio.run(Lue._handle_notes_menu_command(reader, "select_menu_item"))
        assert opened == ["El quijote"]
        assert any("Abriendo" in status for status in reader.statuses)

        monkeypatch.setattr(notes, "open_notes_in_browser", lambda title: False)
        reader = make_reader(show_notes_menu=True, notes_menu_entries=entries)
        asyncio.run(Lue._handle_notes_menu_command(reader, "select_menu_item"))
        assert any("Todavía no hay" in status for status in reader.statuses)

    def test_opener_key_no_longer_closes_the_modal(self, no_render, entries):
        reader = make_reader(show_notes_menu=True, notes_menu_entries=entries)
        consumed = asyncio.run(Lue._handle_notes_menu_command(reader, "toggle_notes_menu"))
        assert consumed is False
        assert reader.show_notes_menu is True

    def test_escape_closes_the_modal(self, no_render, entries):
        reader = make_reader(show_notes_menu=True, notes_menu_entries=entries)

        async def scenario():
            assert reader._handle_escape() is True
            await asyncio.sleep(0)

        asyncio.run(scenario())
        assert reader.show_notes_menu is False


class TestInputRouting:
    def test_quote_author_mode_takes_text_and_enter(self):
        reader = InputStub(quote_input_mode=True)
        input_handler._process_normal_key(reader, "H")
        input_handler._process_normal_key(reader, "\r")
        input_handler._process_normal_key(reader, "\x1b")
        input_handler._process_normal_key(reader, "\x7f")
        assert reader.commands == [
            ("quote_char", "H"), "quote_save", "escape", "quote_backspace",
        ]

    def test_shift_n_opens_the_note_modal(self):
        reader = InputStub()
        input_handler._process_normal_key(reader, "N")
        assert reader.commands == ["add_note"]

    def test_g_also_opens_the_note_modal(self):
        reader = InputStub()
        input_handler._process_normal_key(reader, "g")
        assert reader.commands == ["add_note"]

    def test_lowercase_n_keeps_scrolling_down(self):
        reader = InputStub()
        input_handler._process_normal_key(reader, "n")
        assert reader.commands == ["scroll_down"]

    def test_n_inside_the_note_is_text(self):
        reader = InputStub(note_input_mode=True)
        input_handler._process_normal_key(reader, "N")
        input_handler._process_normal_key(reader, "n")
        assert reader.commands == [("note_char", "N"), ("note_char", "n")]

    def test_escape_inside_the_note_posts_the_global_escape(self):
        reader = InputStub(note_input_mode=True)
        input_handler._process_normal_key(reader, "\x1b")
        assert reader.commands == ["escape"]

    def test_tab_cycles_the_notes_filter(self):
        reader = InputStub(show_notes_menu=True)
        input_handler._process_normal_key(reader, "\t")
        assert reader.commands == ["notes_menu_cycle_filter"]

    def test_e_opens_the_notes_modal(self, monkeypatch):
        shortcuts = {
            "navigation": {},
            "tts_controls": {},
            "display_controls": {"toggle_notes_menu": "e"},
            "application": {"quit": "q", "select_menu_item": "\n"},
        }
        monkeypatch.setattr(input_handler, "KEYBOARD_SHORTCUTS", shortcuts)
        reader = InputStub()
        input_handler._process_normal_key(reader, "e")
        assert reader.commands == ["toggle_notes_menu"]


class TestHtmlPersistenceEndToEnd:
    def test_note_and_quote_share_one_html_file(self, no_render, monkeypatch, tmp_path):
        monkeypatch.setattr(notes, "get_documents_dir", lambda: tmp_path)
        reader = make_reader(note_input_mode=True, note_buffer="Primera nota")
        reader._handle_note_save()

        reader.quote_input_mode = True
        reader.quote_author_buffer = "Hegel"
        reader.quote_pending_text = "La libertad es la conciencia de la necesidad."
        reader.quote_pending_position = "cap 3, párrafo 5"
        reader._save_quote()

        path = tmp_path / "LUE" / "El quijote.html"
        assert path.is_file()
        data = notes_html.extract_data(path.read_text(encoding="utf-8"))
        assert [entry["type"] for entry in data["notes"]] == ["nota", "cita"]
        assert data["notes"][1]["author"] == "Hegel"
        assert data["bookTitle"] == "El quijote"


class TestOverlayRendering:
    def test_notes_modal_lists_both_tags(self):
        reader = make_reader(
            show_notes_menu=True,
            notes_menu_entries=[
                {"id": 1, "type": "nota", "text": "nota uno", "author": "", "position": "", "timestamp": "t1"},
                {"id": 2, "type": "cita", "text": "cita dos", "author": "Hegel", "position": "", "timestamp": "t2"},
            ],
        )
        from rich.console import Console

        panel, width, height = ui.render_notes_menu_overlay(reader, 100, 30)
        console = Console(width=100, record=True)
        console.print(panel)
        text = console.export_text()
        assert "#nota" in text and "#citas" in text
        assert "nota uno" in text and "Hegel" in text
        assert "Tab filtra" in text

    def test_quote_prompt_shows_author_buffer_and_hint(self):
        reader = make_reader(
            quote_input_mode=True,
            quote_author_buffer="Hege",
            quote_pending_text="La libertad es la conciencia de la necesidad.",
        )
        from rich.console import Console

        panel, width, height = ui.render_quote_input_overlay(reader, 100, 30)
        console = Console(width=100, record=True)
        console.print(panel)
        text = console.export_text()
        assert "Autor:" in text and "Hege" in text
        assert "Nueva cita" in text and "#citas" in text

    def test_empty_modal_explains_the_shortcuts(self):
        reader = make_reader(show_notes_menu=True)
        from rich.console import Console

        panel, width, height = ui.render_notes_menu_overlay(reader, 100, 30)
        console = Console(width=100, record=True)
        console.print(panel)
        text = console.export_text()
        assert "Sin notas" in text
        assert "N o g" in text
        assert "Esc cierra" in text
