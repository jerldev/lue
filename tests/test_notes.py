"""Tests for HTML notes storage in <Documents>/LUE.

One standalone HTML file per book, named after the book. Notes and quotes
live together in the embedded JSON block; timestamps keep the configurable
12h/24h format and every entry carries its reading position.
"""

from datetime import datetime

import pytest

from lue import notes, notes_html


class TestNotesPath:
    def test_notes_live_in_lue_folder_as_html(self, tmp_path):
        path = notes.get_notes_path("El quijote", documents_dir=tmp_path)
        assert path == tmp_path / "LUE" / "El quijote.html"
        assert path.parent.is_dir()

    def test_notes_path_sanitizes_invalid_filename_chars(self, tmp_path):
        path = notes.get_notes_path('Mi Libro: cap 1/2 "especial"?', documents_dir=tmp_path)
        assert "/" not in path.name
        assert ":" not in path.name
        assert path.suffix == ".html"

    def test_book_file_name_maps_to_the_same_stem(self, tmp_path):
        assert notes.get_notes_path("El quijote.pdf", documents_dir=tmp_path).name == "El quijote.html"
        assert notes.get_notes_path("El quijote.EPUB", documents_dir=tmp_path).name == "El quijote.html"

    def test_notes_path_keeps_readable_spacing(self, tmp_path):
        path = notes.get_notes_path("Mi  Libro", documents_dir=tmp_path)
        assert path.name == "Mi Libro.html"

    def test_unusable_title_falls_back_to_generic_name(self, tmp_path):
        path = notes.get_notes_path("///", documents_dir=tmp_path)
        assert path.name.endswith(".html")
        assert len(path.stem) > 0

    def test_notes_path_blocks_path_traversal(self, tmp_path):
        for hostile in ("../evil", "/etc/passwd", "..", "a/b/c"):
            path = notes.get_notes_path(hostile, documents_dir=tmp_path)
            assert path.resolve().parent == (tmp_path / "LUE").resolve(), f"escaped for {hostile!r}"
            assert path.name.endswith(".html")

    def test_lue_folder_is_created_once_never_duplicated(self, tmp_path):
        first = notes.get_lue_dir(tmp_path)
        second = notes.get_lue_dir(tmp_path)
        assert first == second == tmp_path / "LUE"
        assert [p.name for p in tmp_path.iterdir()] == ["LUE"]


class TestNoteTimestamp:
    def test_24h_format(self):
        ts = notes.format_note_timestamp(datetime(2024, 3, 5, 14, 30, 5), "24h")
        assert ts == "05/03/2024 14:30:05"

    def test_12h_format_with_am_pm(self):
        ts = notes.format_note_timestamp(datetime(2024, 3, 2, 13, 30, 5), "12h")
        assert ts == "02/03/2024 01:30:05 PM"

    def test_default_comes_from_config(self, monkeypatch):
        monkeypatch.setattr(notes.config, "NOTES_TIME_FORMAT", "12h")
        ts = notes.format_note_timestamp(datetime(2024, 3, 2, 13, 30, 5))
        assert ts.endswith("PM")


class TestHtmlStorage:
    def test_first_note_creates_html_with_embedded_data(self, tmp_path):
        entry = notes.append_note(
            "Mi Libro", "Primera nota", "cap 1, párrafo 2",
            timestamp_str="05/03/2024 14:30:05", documents_dir=tmp_path,
        )
        path = notes.get_notes_path("Mi Libro", documents_dir=tmp_path)
        assert path.suffix == ".html"
        data = notes_html.extract_data(path.read_text(encoding="utf-8"))
        assert data["bookTitle"] == "Mi Libro"
        assert data["notes"] == [entry]
        assert entry["type"] == "nota"
        assert entry["id"] == 1
        assert entry["position"] == "cap 1, párrafo 2"
        assert entry["timestamp"] == "05/03/2024 14:30:05"

    def test_second_note_increments_id_and_preserves_file_identity(self, tmp_path):
        first = notes.append_note("Mi Libro", "Primera", documents_dir=tmp_path)
        file_id = notes_html.extract_data(
            notes.get_notes_path("Mi Libro", documents_dir=tmp_path).read_text(encoding="utf-8")
        )["fileId"]
        second = notes.append_note("Mi Libro", "Segunda", documents_dir=tmp_path)
        assert second["id"] == first["id"] + 1
        data = notes_html.extract_data(
            notes.get_notes_path("Mi Libro", documents_dir=tmp_path).read_text(encoding="utf-8")
        )
        assert data["fileId"] == file_id
        assert len(data["notes"]) == 2

    def test_quote_keeps_author_and_type(self, tmp_path):
        entry = notes.append_note(
            "Mi Libro", "La libertad es la conciencia de la necesidad.",
            "cap 2, párrafo 7", note_type="cita", author="  G. W. F. Hegel  ",
            documents_dir=tmp_path,
        )
        assert entry["type"] == "cita"
        assert entry["author"] == "G. W. F. Hegel"
        loaded = notes.load_notes("Mi Libro", documents_dir=tmp_path)
        assert loaded == [entry]

    def test_special_text_roundtrips(self, tmp_path):
        hostile = 'línea </script> & "comillas" ñ'
        notes.append_note("Mi Libro", hostile, documents_dir=tmp_path)
        assert notes.load_notes("Mi Libro", documents_dir=tmp_path)[0]["text"] == hostile

    def test_save_is_atomic_and_leaves_no_temp_files(self, tmp_path):
        notes.append_note("Mi Libro", "uno", documents_dir=tmp_path)
        notes.append_note("Mi Libro", "dos", documents_dir=tmp_path)
        names = sorted(p.name for p in (tmp_path / "LUE").iterdir())
        assert names == ["Mi Libro.html"]

    def test_corrupt_file_is_never_overwritten(self, tmp_path):
        path = notes.get_notes_path("Mi Libro", documents_dir=tmp_path)
        path.write_text("<html>archivo roto sin datos</html>", encoding="utf-8")
        before = path.read_bytes()
        with pytest.raises(notes.NotesFileError):
            notes.append_note("Mi Libro", "no debe pisar", documents_dir=tmp_path)
        assert path.read_bytes() == before
        with pytest.raises(notes.NotesFileError):
            notes.load_notes("Mi Libro", documents_dir=tmp_path)

    def test_missing_file_loads_empty(self, tmp_path):
        assert notes.load_notes("Nunca escrito", documents_dir=tmp_path) == []

    def test_empty_text_is_rejected(self, tmp_path):
        with pytest.raises(ValueError):
            notes.append_note("Mi Libro", "   ", documents_dir=tmp_path)

    def test_invalid_type_is_rejected(self, tmp_path):
        with pytest.raises(ValueError):
            notes.append_note("Mi Libro", "texto", note_type="otra", documents_dir=tmp_path)


class TestOpenInBrowser:
    def test_missing_file_returns_false(self, tmp_path):
        assert notes.open_notes_in_browser("Nope", documents_dir=tmp_path) is False

    def test_spawns_detached_default_browser(self, tmp_path, monkeypatch):
        notes.append_note("Mi Libro", "texto", documents_dir=tmp_path)
        calls = {}

        def fake_popen(argv, **kwargs):
            calls["argv"] = argv
            calls["kwargs"] = kwargs
            return object()

        monkeypatch.setattr(notes.subprocess, "Popen", fake_popen)
        monkeypatch.setattr(notes.sys, "platform", "linux")
        assert notes.open_notes_in_browser("Mi Libro", documents_dir=tmp_path) is True
        assert calls["argv"][0] == "xdg-open"
        assert calls["argv"][1].endswith("Mi Libro.html")
        assert calls["kwargs"].get("start_new_session") is True
        assert calls["kwargs"].get("stdout") is notes.subprocess.DEVNULL


class TestShortcuts:
    def _shortcuts(self, name):
        import json
        from pathlib import Path
        root = Path(__file__).parent.parent / "lue" / name
        return json.loads(root.read_text(encoding="utf-8"))

    @staticmethod
    def _duplicates(sections):
        owners = {}
        for section, entries in sections.items():
            for action, value in entries.items():
                values = value if isinstance(value, list) else [value]
                for key in values:
                    owners.setdefault(key, []).append(f"{section}.{action}")
        return {key: names for key, names in owners.items() if len(names) > 1}

    def test_both_keymaps_register_note_and_notes_menu_keys(self):
        assert self._shortcuts("keys_default.json")["display_controls"]["add_note"] == ["N", "g"]
        assert self._shortcuts("keys_vim.json")["display_controls"]["add_note"] == ["N", "n"]
        for name in ("keys_default.json", "keys_vim.json"):
            display = self._shortcuts(name)["display_controls"]
            assert display["toggle_notes_menu"] == "e"

    def test_no_keymap_binds_one_key_to_two_actions(self):
        for name in ("keys_default.json", "keys_vim.json"):
            duplicates = self._duplicates(self._shortcuts(name))
            assert duplicates == {}, f"{name} collides: {duplicates}"

    def test_builtin_defaults_do_not_collide(self):
        from lue.input_handler import DEFAULT_KEYBOARD_SHORTCUTS
        duplicates = self._duplicates(DEFAULT_KEYBOARD_SHORTCUTS)
        assert duplicates == {}, f"built-in defaults collide: {duplicates}"

    def test_default_scroll_down_stays_n(self):
        # The note opener is uppercase N: lowercase n keeps scrolling.
        assert self._shortcuts("keys_default.json")["navigation"]["scroll_down"] == "n"

    def test_e_is_free_in_both_keymaps(self):
        for name in ("keys_default.json", "keys_vim.json"):
            sections = self._shortcuts(name)
            owners = [key for section in sections.values()
                      for key, value in section.items() if value == "e"]
            assert owners == ["toggle_notes_menu"], f"e collision in {name}: {owners}"
