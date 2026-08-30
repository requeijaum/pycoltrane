"""Chord progressions and notable-progression presets."""
from __future__ import annotations

import re
from typing import List, Optional

from .chord import Chord, ChordQuality
from .scale import DiatonicScale, Key, Scale, scales_having_all_notes
from .theory import Note, NoteSet

ROMAN_DIGITS = ["I", "II", "III", "IV", "V", "VI", "VII"]
_ROMAN_RE = re.compile(r"(b?[ivIV]+)(.*)")
_ROMAN_SUBS = [("º", "dim"), ("o", "dim"), ("ø", "m7b5")]

# name -> (roman notation, 'major'|'minor')
NOTABLE = {
    "Pop": ("I-V-vi-IV", "major"),
    "Jazzy Pop": ("IM7-V7-vi7-IVM7", "major"),
    "Jazz": ("ii7-V7-I7", "major"),
    "Jazz Minor": ("ii7-V7-i7", "major"),
    "Blues": ("IM7-IV7-I7-V7-IV7-I7", "major"),
    "Jazz Blues": ("I7-IV7-I7-V7-IV7-I7", "major"),
    "Fifties": ("I-vi-IV-V", "major"),
    "Circle": ("vi-ii-V-I", "major"),
    "Tune Up": ("ii7-V7-IM7-i7-IV7-IVM7-VIIM7", "minor"),
}


class RomanChord:
    def __init__(self, notation, scale):
        self.notation = notation
        self.scale = scale

    def _parts(self):
        m = _ROMAN_RE.match(self.notation)
        return m.group(1), m.group(2)

    def _normalize_quality(self, q):
        for a, b in _ROMAN_SUBS:
            if not q:
                break
            q = q.replace(a, b)
        return q

    def degree(self):
        deg, _ = self._parts()
        self._flats = deg.count("b")
        deg = deg.replace("b", "")
        return ROMAN_DIGITS.index(deg.upper()) + 1

    def _is_upper(self):
        deg, _ = self._parts()
        return deg.replace("b", "")[0].isupper()

    def quality_name(self):
        _, q = self._parts()
        q = self._normalize_quality(q)
        minor = "m" if (not re.search(r"dim|m7b5", q) and not self._is_upper()) else ""
        q = f"{minor}{q}"
        return q if q else "M"

    def root_note(self):
        d = self.degree()
        return self.scale.degree(d) - self._flats

    def chord(self):
        return Chord(root_note=self.root_note(),
                     quality=ChordQuality(name=self.quality_name()))


class Progression:
    def __init__(self, notation=None, chords=None, key=None, scale=None):
        self.scale = scale if scale is not None else (Key(key) if key else None)
        if chords is not None:
            self.chords = chords
            self.notation = notation
        elif notation is not None:
            self.notation = notation
            self.chords = [RomanChord(c, self.scale).chord()
                           for c in notation.split("-")]
        else:
            raise ValueError("Progression(notation=) | Progression(chords=)")

    @classmethod
    def notable(cls, name, tone):
        notation, scale_kind = NOTABLE[name]
        scale = Scale.major(tone) if scale_kind == "major" else Scale.minor(tone)
        return cls(notation, scale=scale)

    def root_notes(self):
        return [c.root_note for c in self.chords]

    def notes(self):
        ns = NoteSet([])
        for c in self.chords:
            ns = ns + c.notes
        return ns

    @classmethod
    def find(cls, *chord_names):
        chords = [c if isinstance(c, Chord) else Chord(name=c) for c in chord_names]
        roots = NoteSet([c.root_note for c in chords])
        out = []
        for scale in scales_having_all_notes(roots):
            out.append(cls(chords=chords, scale=scale))
        return out

    def __str__(self):
        return " - ".join(c.name for c in self.chords)

    def __repr__(self):
        return str(self)
