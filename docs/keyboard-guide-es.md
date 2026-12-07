# Guía de teclas y controles — LUE

Guía completa del teclado y el mouse en LUE (lector de libros con TTS).
Si usás el perfil **vim** (`keys_vim.json`), las diferencias están al final.

## Navegación de lectura

| Tecla | Acción |
|-------|--------|
| `l` | Párrafo siguiente |
| `h` | Párrafo anterior |
| `k` | Frase siguiente |
| `j` | Frase anterior |
| `i` | Página arriba |
| `m` | Página abajo |
| `u` | Scroll hacia arriba |
| `n` | Scroll hacia abajo |
| `t` | Ir al primer párrafo visible |
| `x` | Capítulo siguiente |
| `z` | Capítulo anterior |
| `y` | Ir al comienzo del libro |
| `b` | Ir al final del libro |

## Control de voz (TTS)

| Tecla | Acción |
|-------|--------|
| `p` o `Espacio` | Reproducir / pausar |
| `,` | Bajar velocidad |
| `.` | Subir velocidad |
| `s` | Resaltado de frase on/off |
| `w` | Resaltado de palabra on/off |

## Ventanas y funciones

| Tecla | Acción |
|-------|--------|
| `c` | Índice de capítulos (flechas o `j`/`k` para moverse, `Enter` salta, `Esc` cierra) |
| `/` | Buscar texto (solo con la voz pausada; `Enter` busca, navega resultados, `Esc` cierra) |
| `N` o `g` | Escribir una nota (se guarda en `~/Documentos/LUE/<libro>.html`; `Enter` guarda, `Esc` cancela) |
| `e` | **Notas y citas**: ventana con todas las del libro; `Tab` filtra (Todas / `#nota` / `#citas`), `Enter` abre el HTML en el navegador, `Esc` cierra |
| `o` | Voces: elegir idioma y voz (Enter aplica y sigue leyendo con la nueva voz; `Esc` cierra) |
| `d` | **Dejar una marca** en la posición actual (punto de salvado, con confirmación en pantalla) |
| `f` | **Marcas guardadas**: ventana con todos los puntos; `Enter` salta a la marca, `x` elimina, `Esc` cierra |
| `a` | Auto-scroll on/off |
| `v` | Cambiar el modo de interfaz (sencilla ↔ completa) |
| `r` | Menú de libros recientes |
| `Enter` | Seleccionar dentro de una ventana |
| `Esc` | Cerrar la ventana o el cuadro de texto activo |
| `q` | Salir |

## Marcas (puntos de salvado)

- **`d`** guarda una marca en el capítulo/párrafo/frase exacto donde estás
  leyendo, con fecha y hora. Aparece un "✓ Marca N guardada".
- **`f`** abre la lista de marcas del libro: movete con flechas o `j`/`k`
  (con envoltura), `Enter` salta a la marca y cierra, **`x`** elimina la
  marca seleccionada, `Esc` cierra sin saltar.
- Se guardan en `~/Documentos/LUE/<libro>.bookmarks.json` (una por libro).
  La carpeta `LUE` se crea sola la primera vez.
- Las marcas conviven con las notas y citas (`N` y `e`, en
  `~/Documentos/LUE/<libro>.html`) y el progreso de lectura (que se guarda
  solo, igual que siempre).

## Mouse

| Acción | Resultado |
|--------|-----------|
| Click en una frase | Salta la lectura a esa frase (corta el audio actual) |
| Arrastrar sobre el texto | Selecciona y, al soltar, **no copia**: deja el texto resaltado con las opciones `c` copiar · `Enter` guardar cita · `Esc` cancelar |
| Click en la barra de progreso | Salta a esa parte del libro |
| Rueda | Scroll |

La copia funciona con las herramientas nativas (`wl-copy`, `xclip`, `xsel`,
`pbcopy`, `clip.exe`) y, si no hay ninguna, con la secuencia OSC 52
(terminales, tmux y multiplexores que la reenvíen).

## Notas y citas (HTML por libro)

Cada libro tiene **un único archivo HTML** en `~/Documentos/LUE/` con el
nombre del libro (`El quijote.pdf` → `El quijote.html`). Ahí conviven las
notas (`#nota`) y las citas (`#citas`), con tema Tokyo Night y botón de
copiar en cada tarjeta.

- **`N` o `g`** abren el cuadro de nota; `Enter` guarda (vacío descarta) y
  `Esc` cancela. La nota queda con su posición de lectura y fecha.
- **Seleccioná texto y soltá**: el resaltado se mantiene y aparece
  `c: copiar · Enter: guardar cita · Esc: cancelar`. `c` copia al
  portapapeles; `Enter` pide el **autor a mano** (puede no estar en los
  metadatos), otro `Enter` guarda la cita en el mismo HTML y con el autor
  vacío se cancela. `Esc` descarta la selección.
- **`e`** abre la ventana de notas y citas: `Tab` cambia el filtro,
  flechas o `j`/`k` recorren la lista, `Enter` abre el HTML en tu navegador
  por defecto y `Esc` cierra.
- Al abrir el HTML en el navegador podés **agregar, editar y eliminar**
  notas y citas desde su interfaz. En Chrome/Brave/Edge, la primera vez
  vinculás el archivo ("Vincular archivo") para que los cambios se
guarden directo en él; en otros navegadores se descarga el HTML
  actualizado y hay que reemplazar el original. El archivo es autónomo:
  funciona sin conexión.
- El flujo de cita usa solo la selección y el teclado de Lue, así que se
  comporta igual dentro y fuera de herdr.

## Diferencias del perfil vim (`keys_vim.json`)

| Acción | Default | Vim |
|--------|---------|-----|
| Párrafo siguiente / anterior | `l` / `h` | `j` / `k` |
| Frase siguiente / anterior | `k` / `j` | `)` / `(` |
| Página arriba / abajo | `i` / `m` | `Ctrl+B` / `Ctrl+F` |
| Scroll arriba / abajo | `u` / `n` | `Ctrl+U` / `Ctrl+D` |
| Primer párrafo visible | `t` | `H` |
| Comienzo / final del libro | `y` / `b` | `g` / `G` |
| Abrir nota | `N` o `g` | `N` o `n` |

El resto de las teclas (`p`, `c`, `/`, `e`, `o`, `d`, `f`, `a`, `v`, `r`,
`q`, `Enter`, `Esc`) coincide con el perfil por defecto.
