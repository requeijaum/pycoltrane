"""pycoltrane — a Python3 port of Coltrane (github.com/pedrozath/coltrane).

A music-theory calculation library and CLI: chords, scales, progressions, and
ASCII fretboard/keyboard rendering for guitar, bass, ukulele and piano.
"""
from .theory import (
    ColtraneError, ChordNotFoundError, InvalidNoteError,
    PitchClass, Note, Interval, NoteSet, interval,
)
from .chord import Chord, ChordQuality
from .scale import (
    Scale, DiatonicScale, GreekMode, Key,
    having_notes, scales_having_all_notes, having_chords,
    CLASSIC_SCALES, GREEK_MODES,
)
from .analysis import (
    parse_chord, normalize_chord_name, analyze, detect_keys, solo_suggestions,
    transpose_chord, transpose_progression, render_fretboard, sheet_markdown,
    roman_numeral,
)
from .progression import Progression, RomanChord, NOTABLE
from .representation import (
    Guitar, Ukulele, Bass, Piano, Pitch,
    render_guitar_chord,
)

__version__ = "1.0.0"

__all__ = [
    "ColtraneError", "ChordNotFoundError", "InvalidNoteError",
    "PitchClass", "Note", "Interval", "NoteSet", "interval",
    "Chord", "ChordQuality",
    "Scale", "DiatonicScale", "GreekMode", "Key",
    "having_notes", "scales_having_all_notes", "having_chords",
    "CLASSIC_SCALES", "GREEK_MODES",
    "Progression", "RomanChord", "NOTABLE",
    "Guitar", "Ukulele", "Bass", "Piano", "Pitch",
    "render_guitar_chord",
    "parse_chord", "normalize_chord_name", "analyze", "detect_keys",
    "solo_suggestions", "transpose_chord", "transpose_progression",
    "render_fretboard", "sheet_markdown", "roman_numeral",
]
