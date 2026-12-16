"""
isola_emoji_prototipo.py — PROTOTIPO: emoji a colori nei fumetti
version: 0.1.0

Obiettivo: mantenere il testo Unicode ORIGINALE nel widget (integro e
copiabile) e sostituirne solo la VISUALIZZAZIONE con un PNG a colori.

COME FUNZIONA
  Per ogni sequenza emoji (unita') si fa DUE cose:
    1. si inserisce il carattere originale con un tag che lo NASCONDE
       (elide): resta nel buffer, quindi widget.get(), selezione e
       copia lo restituiscono INTATTI;
    2. si inserisce un'immagine PNG al suo posto: il fumetto mostra il
       glifo a colori, il testo sotto non cambia.
  Grassetto, corsivo, animazione e allineamento non vengono toccati:
   si lavora sugli indici del testo gia' scritto, una sola volta.

UNITA' COMPOSTE (riconosciute come tali)
  - ZWJ:      famiglia e sequenze connesse (U+200D)
  - pelle:    base + modificatore tonalita' (U+1F3FB..U+1F3FF)
  - bandiere: due indicatori regionali consecutivi (U+1F1E6..U+1F1FF)
  - stile:    selettore VS16 (U+FE0F), es. il cuore

DA DOVE VENGONO I PNG (nessuna dipendenza pesante)
  1. cartella `emoji_png/` accanto a questo file, con nomi del tipo
     "1F600.png" o "1F468_200D_1F469_200D_1F467_200D_1F466.png"
  2. Windows: GetGlyphOutlineW con GGO_COLORPNG (GDI, di sistema)
  3. nessuno dei due -> la funzione restituisce0 e il fumetto resta
     esattamente com'e': nessuna emoji rotta, nessuna modifica.

LIMITI (da verificare a video)
  - elide: il testo nascosto deve restare selezionabile/copiabile
    (Tk lo prevede, ma va provato sulla versione in uso)
  - GGO_COLORPNG richiede Windows e un font che copre il glifo
  - non si interrompe l'animazione: va chiamato DOPO la scrittura
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

VERSION = "0.1.0"

ETICHETTA = "emoji_nascosta"      # tag che nasconde il carattere
_VS16 = "\ufe0f"
_ZWJ = "\u200d"
_REG = range(0x1F1E6, 0x1F1FF + 1)
_TONALITA = range(0x1F3FB, 0x1F3FF + 1)


def _inizia_emoji(ch: str) -> bool:
    """True se il carattere puo' aprire una sequenza emoji."""
    cp = ord(ch)
    return (cp in _REG
            or cp in _TONALITA
            or 0x1F300 <= cp <= 0x1FAFF      # emoji principali + bandiere
            or 0x2600 <= cp <= 0x27BF        # Dingbats (sole, cuore, ...)
            or cp in (0x2B50, 0x2B55, 0x3030, 0x303D, 0x3297, 0x3299))


def unita_emoji(testo: str) -> list:
    """Sequenze emoji come UNITA': [(inizio, fine, testo), ...].

    L'indice e' in caratteri Python sul testo passato (coerente con
    widget.get()): le unita' composte (ZWJ, tonalita', bandiere, VS16)
    vengono restituite INTEGRE, mai spezzate.
    """
    out = []
    i, n = 0, len(testo)
    while i < n:
        if not _inizia_emoji(testo[i]):
            i += 1
            continue
        j = i + 1
        while j < n:
            c = testo[j]
            if c == _VS16:
                j += 1
                continue
            if c == _ZWJ and j + 1 < n:
                j += 2                     # ZWJ + glifo successivo
                continue
            if ord(c) in _TONALITA:
                j += 1
                continue
            break
        # bandiera: due indicatori regionali consecutivi
        if (ord(testo[i]) in _REG and j < n and ord(testo[j]) in _REG):
            j += 1
        out.append((i, j, testo[i:j]))
        i = j
    return out


def _png_da_gdi(unita: str, altezza: int = 32) -> Optional[bytes]:
    """Windows: GGO_COLORPNG restituisce il glifo come PNG a colori."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    class GLYPHMETRICS(ctypes.Structure):
        _fields_ = [
            ("gmBlackBoxX", wintypes.UINT),
            ("gmBlackBoxY", wintypes.UINT),
            ("gmptGlyphOrigin", wintypes.POINT),
            ("gmCellIncX", wintypes.INT),
            ("gmCellIncY", wintypes.INT),
        ]

    class LOGFONTW(ctypes.Structure):
        _fields_ = [
            ("lfHeight", wintypes.LONG), ("lfWidth", wintypes.LONG),
            ("lfEscapement", wintypes.LONG), ("lfOrientation", wintypes.LONG),
            ("lfWeight", wintypes.LONG), ("lfItalic", wintypes.BYTE),
            ("lfUnderline", wintypes.BYTE), ("lfStrikeOut", wintypes.BYTE),
            ("lfCharSet", wintypes.BYTE), ("lfOutPrecision", wintypes.BYTE),
            ("lfClipPrecision", wintypes.BYTE), ("lfQuality", wintypes.BYTE),
            ("lfPitchAndFamily", wintypes.BYTE),
            ("lfFaceName", wintypes.WCHAR * 64),
        ]

    GGO_COLORPNG = 0x0000000B
    gdi32 = ctypes.windll.gdi32
    user32 = ctypes.windll.user32
    hdc = user32.GetDC(0)
    if not hdc:
        return None
    vecchio = None
    try:
        lf = LOGFONTW()
        lf.lfHeight = -altezza
        lf.lfQuality = 4                    # ANTIALIASED_QUALITY
        lf.lfFaceName = "Segoe UI Emoji"
        font = gdi32.CreateFontIndirectW(ctypes.byref(lf))
        if not font:
            return None
        vecchio = gdi32.SelectObject(hdc, font)
        gm = GLYPHMETRICS()
        ch = unita[0] if unita else "?"
        # due passi: dimensione poi buffer (formato PNG)
        dim = gdi32.GetGlyphOutlineW(
            hdc, ord(ch), GGO_COLORPNG, ctypes.byref(gm), 0, None, None)
        if not dim:
            return None
        buf = ctypes.create_string_buffer(dim)
        ris = gdi32.GetGlyphOutlineW(
            hdc, ord(ch), GGO_COLORPNG, ctypes.byref(gm), dim,
            ctypes.byref(buf), None)
        if not ris:
            return None
        dati = buf.raw[:ris]
        # i PNG di GDI iniziano con l'header PNG
        return dati if dati[:8] == b"\x89PNG\r\n\x1a\n" else None
    finally:
        if vecchio:
            gdi32.SelectObject(hdc, vecchio)
        user32.ReleaseDC(0, hdc)


def png_per(unita: str) -> Optional[bytes]:
    """PNG per l'unita', o None (nessuna sostituzione visiva)."""
    # 1) cartella locale di PNG gia' pronti
    try:
        nome = "_".join(f"{ord(c):04X}" for c in unita) + ".png"
        percorso = Path(__file__).resolve().parent / "emoji_png" / nome
        if percorso.is_file():
            return percorso.read_bytes()
    except Exception:  # noqa: BLE001
        pass
    # 2) Windows, di sistema
    try:
        return _png_da_gdi(unita)
    except Exception:  # noqa: BLE001
        return None


def _carica_png(dati: bytes):
    """PhotoImage da bytes PNG (Tk8.6 sa leggere i PNG). None se fallisce."""
    try:
        import tkinter
        return tkinter.PhotoImage(data=dati)
    except Exception:  # noqa: BLE001
        return None


def disegna_fumetto(tb, inizio: str = "1.0") -> int:
    """PROTOTIPO: sostituisce VISIVAMENTE le emoji con PNG.

    Il testo originale resta nel widget (nascosto con elide, quindi
    selezionabile e copiabile). Restituisce quante emoji sono state
    sostituite: 0 = nessun PNG disponibile, fumetto invariato.
    Va chiamato DOPO che il testo e' stato scritto.
    """
    try:
        testo = tb.get(inizio, "end-1c")
    except Exception:  # noqa: BLE001
        return 0
    unita = unita_emoji(testo)
    if not unita:
        return 0
    cache = getattr(tb, "_emoji_png", None)
    if cache is None:
        cache = []
        tb._emoji_png = cache          # riferimenti: senza, Tk li elimina
    try:
        tb.tag_configure(ETICHETTA, elide=True)
        tb.configure(state="normal")
    except Exception:  # noqa: BLE001
        return 0

    sost = 0
    # dal fondo: le inserzioni precedenti restano a posto
    for a, b, sequenza in reversed(unita):
        dati = png_per(sequenza)
        if not dati:
            continue                    # niente PNG: testo com'e'
        img = _carica_png(dati)
        if img is None:
            continue
        ante = testo[:a]
        riga = int(str(inizio).split(".")[0]) + ante.count("\n")
        col = len(ante.rsplit("\n", 1)[-1])
        indice = f"{riga}.{col}"
        try:
            # 1) il carattere originale, nascosto ma nel buffer
            tb.insert(indice, sequenza, (ETICHETTA,))
            # 2) l'immagine al suo posto
            tb.image_create(indice, image=img)
            cache.append(img)
            sost += 1
        except Exception:  # noqa: BLE001
            continue
    try:
        tb.configure(state="disabled")
    except Exception:  # noqa: BLE001
        pass
    return sost


__all__ = ["VERSION", "unita_emoji", "png_per", "disegna_fumetto"]
