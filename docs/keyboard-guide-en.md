# Keyboard and controls guide — LUE

Complete keyboard and mouse reference for LUE (a TTS ebook reader).
If you use the **vim** profile (`keys_vim.json`), differences are listed
at the end.

## Reading navigation

| Key | Action |
|-----|--------|
| `l` | Next paragraph |
| `h` | Previous paragraph |
| `k` | Next sentence |
| `j` | Previous sentence |
| `i` | Page up |
| `m` | Page down |
| `u` | Scroll up |
| `n` | Scroll down |
| `t` | Go to first visible paragraph |
| `x` | Next chapter |
| `z` | Previous chapter |
| `y` | Jump to the beginning of the book |
| `b` | Jump to the end of the book |

## Voice (TTS) controls

| Key | Action |
|-----|--------|
| `p` or `Space` | Play / pause |
| `,` | Decrease speed |
| `.` | Increase speed |
| `s` | Toggle sentence highlight |
| `w` | Toggle word highlight |

## Windows and features

| Key | Action |
|-----|--------|
| `c` | Chapter index (arrows or `j`/`k` to move, `Enter` jumps, `Esc` closes) |
| `/` | Text search (paused TTS only; `Enter` searches, browse results, `Esc` closes) |
| `N` or `g` | Write a note (saved to `~/Documents/LUE/<book>.html`; `Enter` saves, `Esc` cancels) |
| `e` | **Notes and quotes**: window with every entry; `Tab` filters (All / `#nota` / `#citas`), `Enter` opens the HTML in the browser, `Esc` closes |
| `o` | Voices: pick language and voice (Enter applies and keeps reading with the new voice; `Esc` closes) |
| `d` | **Drop a bookmark** at the current position (save point, with on-screen confirmation) |
| `f` | **Saved bookmarks**: window listing every mark; `Enter` jumps to it, `x` deletes, `Esc` closes |
| `a` | Auto-scroll on/off |
| `v` | Cycle UI complexity (simple ↔ full) |
| `r` | Recent books menu |
| `Enter` | Select inside a window |
| `Esc` | Close the active window or text prompt |
| `q` | Quit |

## Bookmarks (save points)

- **`d`** saves a bookmark at the exact chapter/paragraph/sentence you are
  reading, timestamped. A "✓ Marca N guardada" message confirms it.
- **`f`** opens the book's bookmark list: move with arrows or `j`/`k`
  (wraps around), `Enter` jumps to the mark and closes, **`x`** deletes
  the selected mark, `Esc` closes without jumping.
- Bookmarks are stored in `~/Documents/LUE/<book>.bookmarks.json` (one file
  per book). The `LUE` folder is created automatically on first use.
- Bookmarks coexist with notes and quotes (`N` and `e`, in
  `~/Documents/LUE/<book>.html`) and with reading progress (which keeps
  auto-saving as always).

## Mouse

| Action | Result |
|--------|--------|
| Click a sentence | Jumps reading to that sentence (cuts current audio) |
| Drag over text | Selects and **does not copy** on release: the highlight stays with `c` copy · `Enter` save quote · `Esc` cancel |
| Click the progress bar | Jumps to that part of the book |
| Wheel | Scroll |

Copying works with native tools (`wl-copy`, `xclip`, `xsel`, `pbcopy`,
`clip.exe`) and falls back to the OSC 52 sequence (terminals, tmux and
multiplexers that forward it).

## Notes and quotes (one HTML per book)

Every book has **a single HTML file** in `~/Documents/LUE/`, named after the
book (`El quijote.pdf` → `El quijote.html`). Notes (`#nota`) and quotes
(`#citas`) live together there, with the Tokyo Night theme and a copy
button on every card.

- **`N` or `g`** opens the note box; `Enter` saves (empty discards) and
  `Esc` cancels. Each note keeps its reading position and timestamp.
- **Drag over text and release**: the highlight stays and
  `c: copiar · Enter: guardar cita · Esc: cancelar` appears. `c` copies to
  the clipboard; `Enter` asks for the **author manually** (metadata may not
  have it); another `Enter` stores the quote in the same HTML, and an empty
  author cancels. `Esc` discards the selection.
- **`e`** opens the notes and quotes window: `Tab` cycles the filter,
  arrows or `j`/`k` move through the list, `Enter` opens the HTML in your
  default browser, and `Esc` closes.
- In the browser you can **add, edit and delete** notes and quotes from the
  file's own UI. On Chrome/Brave/Edge the first change asks you to link the
  file ("Vincular archivo") so edits are written straight into it; other
  browsers download the updated HTML and you replace the original. The
  file is standalone and works offline.
- The quote flow only uses Lue's own selection and keyboard handling, so
  it behaves the same inside and outside herdr.

## Vim profile differences (`keys_vim.json`)

| Action | Default | Vim |
|--------|---------|-----|
| Next / previous paragraph | `l` / `h` | `j` / `k` |
| Next / previous sentence | `k` / `j` | `)` / `(` |
| Page up / down | `i` / `m` | `Ctrl+B` / `Ctrl+F` |
| Scroll up / down | `u` / `n` | `Ctrl+U` / `Ctrl+D` |
| First visible paragraph | `t` | `H` |
| Beginning / end of book | `y` / `b` | `g` / `G` |
| Open a note | `N` or `g` | `N` or `n` |

All other keys (`p`, `c`, `/`, `e`, `o`, `d`, `f`, `a`, `v`, `r`, `q`,
`Enter`, `Esc`) match the default profile.
