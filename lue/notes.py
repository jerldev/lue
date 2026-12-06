"""HTML notes and quotes for books, stored in <Documents>/LUE.

One standalone HTML file per book, named after the book (El quijote.pdf ->
El quijote.html). Notes and quotes live together in the embedded JSON block
of that file, so the file itself is the single source of truth: it can be
read and edited from Lue or from a browser, and Lue regenerates the same
document shell on every save.

Entries are dicts with id, type ("nota" or "cita"), text, author, position
and timestamp. Timestamps keep the configurable 12h/24h format.
"""

import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime
from pathlib import Path

from . import config, notes_html

LUE_FOLDER = "LUE"
NOTE_TYPES = ("nota", "cita")
DEFAULT_BOOK = "Libro"

_12H_PATTERNS = ("12", "12h", "ampm", "am/pm")


class NotesFileError(Exception):
    """The notes file exists but cannot be read as a Lue notes document."""


def get_documents_dir() -> Path:
    """Resolve the user's system Documents folder.

    Prefers the XDG user dir (localized, e.g. ~/Documentos), then
    ~/Documents, then the home directory.
    """
    try:
        result = subprocess.run(
            ["xdg-user-dir", "DOCUMENTS"],
            capture_output=True, text=True, timeout=2
        )
        docs = result.stdout.strip()
        if result.returncode == 0 and docs and os.path.isdir(docs):
            return Path(docs)
    except Exception:
        pass

    docs = Path.home() / "Documents"
    if docs.is_dir():
        return docs
    return Path.home()


def sanitize_book_title(book_title: str) -> str:
    """Sanitize a book title for use as a file name."""
    safe = re.sub(r'[^\w\s()-]', '', book_title).strip()
    safe = re.sub(r'\s+', ' ', safe)
    return safe or DEFAULT_BOOK


def get_lue_dir(documents_dir=None) -> Path:
    """Resolve <Documents>/LUE, creating it on first use (idempotent)."""
    base = Path(documents_dir) if documents_dir else get_documents_dir()
    folder = base / LUE_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    return folder


DOCUMENT_EXTENSIONS = (".pdf", ".epub", ".txt", ".docx", ".rtf", ".md")


def get_notes_path(book_title: str, documents_dir=None) -> Path:
    """Build the standalone HTML notes file path for a book title.

    A book file name maps to the same stem: `El quijote.pdf` ->
    `El quijote.html`. Lue normally passes the stem already.
    """
    name = book_title
    stem, extension = os.path.splitext(book_title)
    if extension.lower() in DOCUMENT_EXTENSIONS:
        name = stem
    return get_lue_dir(documents_dir) / f"{sanitize_book_title(name)}.html"


def format_note_timestamp(now: datetime = None, time_format: str = None) -> str:
    """Format dd/mm/yyyy hh:mm:ss, with am/pm when the 12h format is set."""
    now = now or datetime.now()
    fmt = time_format or getattr(config, "NOTES_TIME_FORMAT", "24h")
    pattern = "%d/%m/%Y %I:%M:%S %p" if str(fmt).lower() in _12H_PATTERNS else "%d/%m/%Y %H:%M:%S"
    return now.strftime(pattern)


def _time_format() -> str:
    return getattr(config, "NOTES_TIME_FORMAT", "24h") or "24h"


def _read_data(path: Path):
    """Return the embedded notes data, or None when the file does not exist."""
    if not path.exists():
        return None
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise NotesFileError(
            f"El archivo de notas no se puede leer: {path}"
        ) from exc
    try:
        return notes_html.extract_data(raw)
    except ValueError as exc:
        raise NotesFileError(
            f"El archivo de notas no se puede leer: {path}"
        ) from exc


def load_notes(book_title: str, documents_dir=None):
    """Load every note and quote of a book, oldest first.

    A missing file means an empty list. An existing file without usable
    Lue notes data raises NotesFileError so callers never overwrite it.
    """
    data = _read_data(get_notes_path(book_title, documents_dir=documents_dir))
    if data is None:
        return []
    return list(data.get("notes") or [])


def _save(path: Path, html_text: str) -> None:
    """Write the HTML atomically so a crash never leaves a half file."""
    fd, tmp_name = tempfile.mkstemp(
        prefix=".lue-notes-", suffix=".tmp", dir=str(path.parent)
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(html_text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def append_note(
    book_title: str,
    note_text: str,
    position_label: str = "",
    timestamp_str: str = None,
    note_type: str = "nota",
    author: str = "",
    documents_dir=None,
):
    """Append a note or quote, creating or updating the book's HTML file.

    Returns the stored entry. Raises ValueError for empty text or an
    unknown type, and NotesFileError (never overwriting) when the existing
    file is not a readable Lue notes document.
    """
    text = (note_text or "").strip()
    if not text:
        raise ValueError("note text is empty")
    if note_type not in NOTE_TYPES:
        raise ValueError(f"invalid note type: {note_type!r}")

    path = get_notes_path(book_title, documents_dir=documents_dir)
    data = _read_data(path)
    if data is None:
        data = {
            "version": 1,
            "bookTitle": book_title,
            "fileName": path.name,
            "fileId": uuid.uuid4().hex,
            "timeFormat": _time_format(),
            "generatedAtMs": 0,
            "notes": [],
        }

    entries = list(data.get("notes") or [])
    next_id = max(
        (entry.get("id") for entry in entries if isinstance(entry.get("id"), int)),
        default=0,
    ) + 1
    entry = {
        "id": next_id,
        "type": note_type,
        "text": text,
        "author": (author or "").strip() if note_type == "cita" else "",
        "position": (position_label or "").strip(),
        "timestamp": timestamp_str or format_note_timestamp(),
    }
    entries.append(entry)

    html_text = notes_html.generate_html(
        book_title,
        entries,
        time_format=_time_format(),
        file_name=path.name,
        file_id=data.get("fileId") or uuid.uuid4().hex,
        generated_at_ms=int(time.time() * 1000),
    )
    _save(path, html_text)
    return entry


def open_notes_in_browser(book_title: str, documents_dir=None) -> bool:
    """Open the book's notes HTML with the default browser, detached.

    Returns False when the file does not exist yet. Never blocks the reader
    on the browser process and never raises for a spawn failure.
    """
    path = get_notes_path(book_title, documents_dir=documents_dir)
    if not path.is_file():
        return False
    try:
        if sys.platform.startswith("win"):
            os.startfile(str(path))  # type: ignore[attr-defined]
            return True
        command = ["open", str(path)] if sys.platform == "darwin" else ["xdg-open", str(path)]
        subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    except Exception as exc:
        logging.error("Failed to open notes in browser: %s", exc)
        return False
