import sys
import subprocess
import json
import os
import re
import time

from . import audio

# Default keyboard shortcuts
DEFAULT_KEYBOARD_SHORTCUTS = {
    "navigation": {
        "next_paragraph": "l",
        "prev_paragraph": "h",
        "next_sentence": "k",
        "prev_sentence": "j",
        "scroll_page_up": "i",
        "scroll_page_down": "m",
        "scroll_up": "u",
        "scroll_down": "\u000e",
        "move_to_top_visible": "t",
        "next_chapter": "x",
        "prev_chapter": "z",
        "move_to_beginning": "y",
        "move_to_end": "b"
    },
    "tts_controls": {
        "play_pause": ["p", " "],
        "decrease_speed": ",",
        "increase_speed": ".",
        "toggle_sentence_highlight": "s",
        "toggle_word_highlight": "w"
    },
    "display_controls": {
        "toggle_auto_scroll": "a",
        "cycle_ui_complexity": "v",
        "toggle_chapter_index": "c",
        "search": "/",
        "add_note": ["N", "n"],
        "toggle_notes_menu": "e",
        "toggle_voice_menu": "o",
        "add_bookmark": "d",
        "toggle_bookmark_menu": "f"
    },
    "application": {
        "quit": "q",
        "toggle_recent_menu": "r",
        "select_menu_item": "\n"
    }
}

# Global variable to store loaded keyboard shortcuts
KEYBOARD_SHORTCUTS = DEFAULT_KEYBOARD_SHORTCUTS

def _matches_shortcut(data, shortcut):
    """Check if input data matches a shortcut (string or list)."""
    if isinstance(shortcut, list):
        return data in shortcut
    return data == shortcut

def load_keyboard_shortcuts(file_path=None):
    """Load keyboard shortcuts from a JSON file or use defaults.
    
    If file_path is None, the function will attempt to load from the default locations.
    """
    global KEYBOARD_SHORTCUTS
    
    # If no file path provided, use the default file
    if not file_path:
        file_path = os.path.join(os.path.dirname(__file__), 'keys_default.json')
    
    try:
        with open(file_path, 'r') as f:
            KEYBOARD_SHORTCUTS = json.load(f)
    except Exception:
        # Fallback to default shortcuts if file cannot be loaded
        KEYBOARD_SHORTCUTS = DEFAULT_KEYBOARD_SHORTCUTS

def _process_escape_sequence(reader, seq):
    """Process a parsed CSI or escape sequence (such as arrow keys)."""
    if not seq:
        return

    # While typing a note or a search query, arrow keys (and other escape
    # sequences) must not navigate the underlying reader.
    if reader.note_input_mode or (reader.show_search and reader.search_input_mode):
        return

    last_char = seq[-1]
    cmd = None

    if last_char == 'A':
        cmd = 'scroll_up' if (reader.show_recent_menu or reader.show_chapter_index or reader.show_search or reader.show_voice_menu) else 'prev_paragraph'
    elif last_char == 'B':
        cmd = 'scroll_down' if (reader.show_recent_menu or reader.show_chapter_index or reader.show_search or reader.show_voice_menu) else 'next_paragraph'
    elif last_char == 'C' and not (reader.show_recent_menu or reader.show_chapter_index or reader.show_search or reader.show_voice_menu):
        cmd = 'next_sentence'
    elif last_char == 'D' and not (reader.show_recent_menu or reader.show_chapter_index or reader.show_search or reader.show_voice_menu):
        cmd = 'prev_sentence'
    elif seq == '\x1b[5~':
        cmd = 'scroll_page_up'
    elif seq == '\x1b[6~':
        cmd = 'scroll_page_down'
    elif seq in ('\x1b[1~', '\x1b[H'):
        cmd = 'move_to_beginning'
    elif seq in ('\x1b[4~', '\x1b[F'):
        cmd = 'move_to_end'

    if cmd:
        if cmd in ('prev_paragraph', 'next_paragraph', 'prev_sentence', 'next_sentence'):
            audio.kill_audio_immediately(reader)
        reader.post_command(cmd)


def _process_mouse_sequence(reader, sequence):
    """Process a mouse escape sequence."""
    if not sequence or len(sequence) <= 3:
        return

    mouse_part = sequence[3:]
    if mouse_part.endswith('M') or mouse_part.endswith('m'):
        try:
            parts = mouse_part[:-1].split(';')
            if len(parts) >= 3:
                button = int(parts[0])
                x_pos = int(parts[1])
                y_pos = int(parts[2])

                if mouse_part.endswith('M'):
                    if button == 0:
                        if reader.show_chapter_index:
                            reader.post_command(('chapter_click', (x_pos, y_pos)))
                            return

                        if reader._is_click_on_subtitle(x_pos, y_pos):
                            if reader._handle_subtitle_click(x_pos, y_pos):
                                return

                        if reader._is_click_on_progress_bar(x_pos, y_pos):
                            if reader._handle_progress_bar_click(x_pos, y_pos):
                                return

                        if not reader._is_click_on_text(x_pos, y_pos):
                            return

                        # Text-selection flow: defer jump/copy until mouse
                        # release so a drag does not trigger a jump.
                        if (getattr(reader, 'note_input_mode', False)
                                or getattr(reader, 'quote_input_mode', False)
                                or getattr(reader, 'show_search', False)):
                            return
                        reader.post_command(('selection_press', (x_pos, y_pos)))
                    elif button == 64:
                        if reader.auto_scroll_enabled:
                            reader.auto_scroll_enabled = False
                        reader.post_command('wheel_scroll_up')
                    elif button == 65:
                        if reader.auto_scroll_enabled:
                            reader.auto_scroll_enabled = False
                        reader.post_command('wheel_scroll_down')
                    elif button & 32:
                        # Drag motion (mode 1002): extend the pending selection.
                        if getattr(reader, 'selection_press_screen', None) is not None:
                            reader.post_command(('selection_move', (x_pos, y_pos)))
                else:
                    # SGR release event: the reader decides copy (drag) vs
                    # legacy click jump.
                    if button == 0:
                        reader.post_command(('selection_release', (x_pos, y_pos)))
        except (ValueError, IndexError):
            pass


def _process_note_input_key(reader, data):
    """Route a keystroke while the note input is active."""
    if data in ('\r', '\n'):
        reader.post_command('note_save')
    elif data in ('\x7f', '\b'):
        reader.post_command('note_backspace')
    elif len(data) == 1 and (data.isprintable() or data == ' '):
        reader.post_command(('note_char', data))


def _process_quote_input_key(reader, data):
    """Route a keystroke while the quote author input is active."""
    if data in ('\r', '\n'):
        reader.post_command('quote_save')
    elif data in ('\x7f', '\b'):
        reader.post_command('quote_backspace')
    elif len(data) == 1 and (data.isprintable() or data == ' '):
        reader.post_command(('quote_char', data))


def _process_search_input_key(reader, data):
    """Route a keystroke while the search query input is active."""
    if data in ('\r', '\n'):
        reader.post_command('search_submit')
    elif data in ('\x7f', '\b'):
        reader.post_command('search_backspace')
    elif len(data) == 1 and (data.isprintable() or data == ' '):
        reader.post_command(('search_char', data))


def _flush_lone_escape(reader):
    """Dispatch an ESC that arrived alone after the sequence timeout."""
    reader.escape_flush_timer = None
    if getattr(reader, 'mouse_sequence_buffer', '') != '\x1b':
        return
    reader.mouse_sequence_buffer = ''
    reader.esc_start_time = None
    _process_normal_key(reader, '\x1b')


_OVERLAY_FLAGS = (
    'note_input_mode', 'quote_input_mode', 'show_search',
    'show_chapter_index', 'show_voice_menu', 'show_bookmark_menu',
    'show_notes_menu', 'show_recent_menu',
)


def _overlay_active(reader):
    """True when a modal or text input owns the keyboard."""
    return any(getattr(reader, flag, False) for flag in _OVERLAY_FLAGS)


def _schedule_escape_flush(reader):
    """Schedule one dispatch for a buffered lone ESC on the event loop."""
    timer = getattr(reader, 'escape_flush_timer', None)
    if timer is not None and not timer.cancelled():
        return
    loop = getattr(reader, 'loop', None)
    if loop is None or not loop.is_running():
        return
    reader.escape_flush_timer = loop.call_later(0.05, _flush_lone_escape, reader)


def _process_normal_key(reader, data):
    """Process a standard non-escape key press."""
    if data == '\x1b':
        reader.post_command('escape')
        return

    # While typing a note, every keystroke is text, not a shortcut.
    if reader.note_input_mode:
        _process_note_input_key(reader, data)
        return

    # While typing the author of a quote, every keystroke is text.
    if getattr(reader, 'quote_input_mode', False):
        _process_quote_input_key(reader, data)
        return

    # While typing a search query, every keystroke is text, not a shortcut.
    if reader.show_search and reader.search_input_mode:
        _process_search_input_key(reader, data)
        return

    # Tab cycles the notes modal filter (all / #nota / #citas).
    if getattr(reader, 'show_notes_menu', False) and data == '\t':
        reader.post_command('notes_menu_cycle_filter')
        return

    nav_shortcuts = KEYBOARD_SHORTCUTS.get("navigation", {})
    tts_shortcuts = KEYBOARD_SHORTCUTS.get("tts_controls", {})
    display_shortcuts = KEYBOARD_SHORTCUTS.get("display_controls", {})
    app_shortcuts = KEYBOARD_SHORTCUTS.get("application", {})

    if _matches_shortcut(data, app_shortcuts.get("quit", "q")):
        reader.running = False
        reader.command_received_event.set()
        return

    # A finished drag selection offers copy (`c`) before other c shortcuts.
    if (getattr(reader, 'selection_action_active', False) and data == 'c'
            and not _overlay_active(reader)):
        reader.post_command('selection_copy')
        return

    cmd = None
    if _matches_shortcut(data, app_shortcuts.get("toggle_recent_menu", "r")):
        cmd = 'toggle_recent_menu'
    elif reader.show_bookmark_menu and data == 'x':
        # Inside the bookmark list, x deletes the selected mark.
        cmd = 'delete_bookmark'
    elif _matches_shortcut(data, app_shortcuts.get("select_menu_item", "\n")) or data == '\r':
        cmd = 'select_menu_item'
    elif _matches_shortcut(data, display_shortcuts.get("add_note", ["N", "n"])):
        cmd = 'add_note'
    elif _matches_shortcut(data, tts_shortcuts.get("play_pause", "p")):
        cmd = 'pause'
    elif _matches_shortcut(data, nav_shortcuts.get("prev_paragraph", "h")):
        cmd = 'prev_paragraph'
    elif _matches_shortcut(data, nav_shortcuts.get("prev_sentence", "j")):
        cmd = 'prev_sentence'
    elif _matches_shortcut(data, nav_shortcuts.get("next_sentence", "k")):
        cmd = 'next_sentence'
    elif _matches_shortcut(data, nav_shortcuts.get("next_paragraph", "l")):
        cmd = 'next_paragraph'
    elif _matches_shortcut(data, nav_shortcuts.get("next_chapter", "x")):
        cmd = 'next_chapter'
    elif _matches_shortcut(data, nav_shortcuts.get("prev_chapter", "z")):
        cmd = 'prev_chapter'
    elif _matches_shortcut(data, nav_shortcuts.get("scroll_page_up", "i")):
        cmd = 'scroll_page_up'
    elif _matches_shortcut(data, nav_shortcuts.get("scroll_page_down", "m")):
        cmd = 'scroll_page_down'
    elif _matches_shortcut(data, nav_shortcuts.get("scroll_up", "u")):
        cmd = 'scroll_up'
    elif _matches_shortcut(data, nav_shortcuts.get("scroll_down", "\u000e")):
        cmd = 'scroll_down'
    elif _matches_shortcut(data, display_shortcuts.get("toggle_auto_scroll", "a")):
        cmd = 'toggle_auto_scroll'
    elif _matches_shortcut(data, nav_shortcuts.get("move_to_top_visible", "t")):
        cmd = 'move_to_top_visible'
    elif _matches_shortcut(data, nav_shortcuts.get("move_to_beginning", "y")):
        cmd = 'move_to_beginning'
    elif _matches_shortcut(data, nav_shortcuts.get("move_to_end", "b")):
        cmd = 'move_to_end'
    elif _matches_shortcut(data, tts_shortcuts.get("decrease_speed", ",")):
        cmd = 'decrease_speed'
    elif _matches_shortcut(data, tts_shortcuts.get("increase_speed", ".")):
        cmd = 'increase_speed'
    elif _matches_shortcut(data, tts_shortcuts.get("toggle_sentence_highlight", "s")):
        cmd = 'toggle_sentence_highlight'
    elif _matches_shortcut(data, tts_shortcuts.get("toggle_word_highlight", "w")):
        cmd = 'toggle_word_highlight'
    elif _matches_shortcut(data, display_shortcuts.get("cycle_ui_complexity", "v")):
        cmd = 'cycle_ui_complexity'
    elif _matches_shortcut(data, display_shortcuts.get("toggle_chapter_index", "c")):
        cmd = 'toggle_chapter_index'
    elif _matches_shortcut(data, display_shortcuts.get("search", "/")):
        cmd = 'search'
    elif _matches_shortcut(data, display_shortcuts.get("toggle_voice_menu", "o")):
        cmd = 'toggle_voice_menu'
    elif _matches_shortcut(data, display_shortcuts.get("add_bookmark", "d")):
        cmd = 'add_bookmark'
    elif _matches_shortcut(data, display_shortcuts.get("toggle_bookmark_menu", "f")):
        cmd = 'toggle_bookmark_menu'
    elif _matches_shortcut(data, display_shortcuts.get("toggle_notes_menu", "e")):
        cmd = 'toggle_notes_menu'

    if cmd:
        reader.post_command(cmd)


def process_input(reader):
    """Process user input from stdin."""
    try:
        data_bytes = os.read(sys.stdin.fileno(), 1024)
        if not data_bytes:
            return

        # New bytes arrive: a pending lone-ESC dispatch no longer applies.
        pending_timer = getattr(reader, 'escape_flush_timer', None)
        if pending_timer is not None:
            pending_timer.cancel()

        chars = data_bytes.decode('utf-8', errors='ignore')
        now = time.time()

        if getattr(reader, 'esc_start_time', None) is not None:
            if now - reader.esc_start_time > 0.05:
                reader.mouse_sequence_buffer = ""
                reader.esc_start_time = None

        if not hasattr(reader, 'mouse_sequence_buffer'):
            reader.mouse_sequence_buffer = ""

        if not reader.mouse_sequence_buffer and chars.startswith('\x1b'):
            reader.esc_start_time = now
        elif reader.mouse_sequence_buffer.startswith('\x1b') and getattr(reader, 'esc_start_time', None) is None:
            reader.esc_start_time = now

        reader.mouse_sequence_buffer += chars

        while reader.mouse_sequence_buffer:
            buf = reader.mouse_sequence_buffer

            if not buf.startswith('\x1b'):
                reader.mouse_sequence_buffer = buf[1:]
                _process_normal_key(reader, buf[0])
                continue

            if len(buf) == 1:
                break

            second_char = buf[1]
            if second_char not in ('[', 'O'):
                reader.mouse_sequence_buffer = buf[1:]
                reader.esc_start_time = None
                continue

            if buf.startswith('\x1b[<'):
                match = re.search(r'[Mm]', buf)
                if match:
                    end_idx = match.end()
                    seq = buf[:end_idx]
                    reader.mouse_sequence_buffer = buf[end_idx:]
                    reader.esc_start_time = None
                    _process_mouse_sequence(reader, seq)
                    continue
                if len(buf) > 64:
                    reader.mouse_sequence_buffer = ""
                    reader.esc_start_time = None
                break

            if second_char == 'O':
                if len(buf) >= 3:
                    seq = buf[:3]
                    reader.mouse_sequence_buffer = buf[3:]
                    reader.esc_start_time = None
                    _process_escape_sequence(reader, seq)
                    continue
                break

            match = re.search(r'[\x40-\x7E]', buf[2:])
            if match:
                end_idx = match.start() + 3
                seq = buf[:end_idx]
                reader.mouse_sequence_buffer = buf[end_idx:]
                reader.esc_start_time = None
                _process_escape_sequence(reader, seq)
                continue

            if len(buf) > 32:
                reader.mouse_sequence_buffer = ""
                reader.esc_start_time = None
            break

        if reader.mouse_sequence_buffer == '\x1b':
            _schedule_escape_flush(reader)
    except Exception:
        pass
