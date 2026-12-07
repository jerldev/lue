"""Input routing regression tests for the search and note input modes.

These use a minimal reader stub: _process_normal_key only touches the
input-mode flags, running, command_received_event, and post_command.
"""

import threading

from lue import input_handler


class StubReader:
    def __init__(self):
        self.note_input_mode = False
        self.show_search = False
        self.search_input_mode = False
        self.running = True
        self.command_received_event = threading.Event()
        self.commands = []

    def post_command(self, cmd):
        self.commands.append(cmd)


class TestInputModeGuardsTakePrecedence:
    def test_note_mode_swallows_shortcut_keys_as_text(self):
        reader = StubReader()
        reader.note_input_mode = True
        input_handler._process_normal_key(reader, "/")
        assert reader.commands[-1] == ("note_char", "/")
        assert reader.running is True

    def test_search_typing_mode_swallows_quit_key_as_text(self):
        reader = StubReader()
        reader.show_search = True
        reader.search_input_mode = True
        input_handler._process_normal_key(reader, "q")
        assert reader.commands[-1] == ("search_char", "q")
        assert reader.running is True

    def test_search_enter_posts_search_submit(self):
        reader = StubReader()
        reader.show_search = True
        reader.search_input_mode = True
        input_handler._process_normal_key(reader, "\r")
        assert reader.commands[-1] == "search_submit"

    def test_note_enter_posts_note_save(self):
        reader = StubReader()
        reader.note_input_mode = True
        input_handler._process_normal_key(reader, "\r")
        assert reader.commands[-1] == "note_save"


class FakeHandle:
    def __init__(self):
        self.cancel_calls = 0

    def cancel(self):
        self.cancel_calls += 1

    def cancelled(self):
        return self.cancel_calls > 0


class TestLoneEscapeFlush:
    def test_buffered_single_escape_becomes_an_escape_command(self):
        class Reader:
            mouse_sequence_buffer = "\x1b"
            esc_start_time = 123.0

            def __init__(self):
                self.commands = []

            def post_command(self, cmd):
                self.commands.append(cmd)

        reader = Reader()
        input_handler._flush_lone_escape(reader)
        assert reader.commands == ["escape"]
        assert reader.mouse_sequence_buffer == ""
        assert reader.esc_start_time is None

    def test_full_escape_sequence_is_left_alone(self):
        class Reader:
            mouse_sequence_buffer = "\x1b[A"
            esc_start_time = 123.0

            def __init__(self):
                self.commands = []

            def post_command(self, cmd):
                self.commands.append(cmd)

        reader = Reader()
        input_handler._flush_lone_escape(reader)
        assert reader.commands == []
        assert reader.mouse_sequence_buffer == "\x1b[A"

    def test_lone_escape_schedules_one_loop_flush_and_releases_it(self):
        class FakeLoop:
            def __init__(self):
                self.calls = []

            def is_running(self):
                return True

            def call_later(self, delay, callback, *args):
                self.calls.append((delay, callback, args))
                return FakeHandle()

        reader = StubReader()
        reader.mouse_sequence_buffer = "\x1b"
        reader.loop = FakeLoop()
        input_handler._schedule_escape_flush(reader)
        input_handler._schedule_escape_flush(reader)
        assert len(reader.loop.calls) == 1
        delay, callback, args = reader.loop.calls[0]
        assert delay == 0.05
        assert callback is input_handler._flush_lone_escape
        assert args == (reader,)
        input_handler._flush_lone_escape(reader)
        assert reader.commands == ["escape"]
        input_handler._schedule_escape_flush(reader)
        assert len(reader.loop.calls) == 2


class TestQuitWithSearchResultsOpen:
    def test_quit_key_still_quits_in_results_view(self):
        reader = StubReader()
        reader.show_search = True
        reader.search_input_mode = False
        input_handler._process_normal_key(reader, "q")
        assert reader.running is False
        assert reader.commands == []
