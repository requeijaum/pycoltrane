"""Instrument representations: Guitar (with a fret-voicing search that mirrors
Coltrane's ranking) and Piano, plus ASCII renderers."""
from __future__ import annotations

from typing import List, Optional

from .chord import Chord
from .theory import Note, NoteSet, PitchClass

# ANSI colors (approximate Coltrane's Paint palette).
_PURPLE = "\033[38;5;98m"
_ORANGE = "\033[38;5;173m"
_GREEN = "\033[38;5;42m"
_RESET = "\033[0m"


def _c(text, color, use_color=True):
    return f"{color}{text}{_RESET}" if use_color else text


class Pitch:
    """A concrete pitch with octave, e.g. E2, parsed from scientific notation."""
    __slots__ = ("integer",)

    def __init__(self, notation):
        if isinstance(notation, int):
            self.integer = notation
        else:
            import re
            m = re.match(r"([A-G][#b]?)(-?\d+)", notation)
            note, octave = m.group(1), int(m.group(2))
            self.integer = 12 * (octave + 1) + Note(note).integer

    @property
    def pitch_class(self):
        return PitchClass(self.integer % 12)

    def __add__(self, fret):
        return Pitch(self.integer + fret)


# --------------------------------------------------------------------------- #
# Guitar
# --------------------------------------------------------------------------- #
class GuitarNote:
    __slots__ = ("string_index", "fret")

    def __init__(self, string_index, fret):
        self.string_index = string_index
        self.fret = fret


class Guitar:
    def __init__(self, tuning=None, frets=23):
        self.tuning = tuning or ["E2", "A2", "D3", "G3", "B3", "E4"]
        self.frets = frets
        self.string_pitches = [Pitch(p) for p in self.tuning]

    def find_frets(self, string_index, pitch_class, fret_range):
        """All frets on a string that produce the given pitch class."""
        base = self.string_pitches[string_index].integer
        target = pitch_class.integer
        out = []
        n = 0
        while True:
            f = (target - base) % 12 + 12 * n
            if f in fret_range:
                out.append(f)
                n += 1
            else:
                break
        return out

    def find_chords(self, chord, limit=8):
        if not isinstance(chord, Chord):
            chord = Chord(name=chord)
        voicings = _find_voicings(self, chord)
        voicings.sort(key=lambda v: v.rank(), reverse=True)
        # dedupe by fret pattern
        seen, unique = set(), []
        for v in voicings:
            key = tuple(n.fret for n in v.guitar_notes)
            if key not in seen:
                seen.add(key)
                unique.append(v)
        return unique[:limit]


class Ukulele(Guitar):
    def __init__(self):
        super().__init__(tuning=["G3", "C4", "E4", "A4"], frets=12)


class Bass(Guitar):
    def __init__(self):
        super().__init__(tuning=["E1", "A1", "D2", "G2"])


MAX_FRET_SPAN = 3


class GuitarChordVoicing:
    def __init__(self, guitar, target_chord, guitar_notes=None, free_fingers=4, barre=None):
        self.guitar = guitar
        self.target_chord = target_chord
        self.guitar_notes: List[GuitarNote] = guitar_notes or []
        self.free_fingers = free_fingers
        self.barre = barre

    @property
    def frets(self):
        return [n.fret for n in self.guitar_notes]

    def _played_pitch_classes(self):
        out = []
        for n in self.guitar_notes:
            if n.fret is None:
                continue
            base = self.guitar.string_pitches[n.string_index].integer
            out.append(PitchClass((base + n.fret) % 12))
        return NoteSet(out)

    def notes_left(self):
        return self.target_chord.notes - self._played_pitch_classes()

    def _non_zero_frets(self):
        return [f for f in self.frets if f not in (None, 0)]

    def lowest_fret(self):
        nz = self._non_zero_frets()
        return min(nz) if nz else 0

    def highest_fret(self):
        nz = self._non_zero_frets()
        return max(nz) if nz else 0

    def fret_range(self):
        return range(self.lowest_fret(), self.highest_fret() + 1)

    def spreadness(self):
        return len(self.fret_range()) / MAX_FRET_SPAN

    def completeness(self):
        total = self.target_chord.notes.size()
        return (total - self.notes_left().size()) / total

    def easyness(self):
        if not self.guitar_notes:
            return 0
        return self.frets.count(0) / len(self.guitar_notes)

    def fullness(self):
        strings = len(self.guitar.string_pitches)
        return (strings - self.frets.count(None)) / strings

    def discontinuity(self):
        played = [i for i, n in enumerate(self.guitar_notes) if n.fret is not None]
        muted_gaps = 0
        for i in range(len(played) - 1):
            muted_gaps += played[i + 1] - played[i] - 1
        return muted_gaps

    def rank(self):
        return (self.completeness() * 10000 +
                self.fullness() * 1000 -
                self.spreadness() * 10 -
                self.discontinuity() * 1 +
                self.easyness() * 1)


def _find_voicings(guitar, chord):
    n_strings = len(guitar.string_pitches)

    def expand(voicing):
        if len(voicing.guitar_notes) >= n_strings:
            return [voicing]
        string_index = len(voicing.guitar_notes)
        left = voicing.notes_left()
        target_notes = left if left.size() else chord.notes
        # allowed fret window
        lo = voicing.lowest_fret()
        hi = voicing.highest_fret()
        span = MAX_FRET_SPAN - len(voicing.fret_range())
        low_bound = 0 if lo == 0 else max(lo - span, 0)
        high_bound = min(span + (guitar.frets if hi == 0 else hi), guitar.frets)
        fret_window = set(range(low_bound, high_bound + 1)) | {0}

        candidates = []
        for note in target_notes:
            for f in guitar.find_frets(string_index, note, fret_window):
                candidates.append(f)
        candidates.append(None)  # allow muting

        results = []
        for f in candidates:
            barre = voicing.barre
            fingers_change = 0
            if f is not None:
                if voicing.guitar_notes and voicing.guitar_notes[-1].fret == f:
                    barre = f
                fingers_change = 0 if (f == barre or f == 0) else 1
            if voicing.free_fingers - fingers_change < 0:
                continue
            nv = GuitarChordVoicing(
                guitar, chord,
                guitar_notes=voicing.guitar_notes + [GuitarNote(string_index, f)],
                free_fingers=voicing.free_fingers - fingers_change,
                barre=barre,
            )
            results.extend(expand(nv))
        return results

    root = GuitarChordVoicing(guitar, chord)
    all_v = expand(root)
    # only keep voicings that contain the full chord
    return [v for v in all_v if v.completeness() >= 1.0]


def render_guitar_chord(voicing, use_color=True):
    """ASCII fretboard diagram for a single voicing."""
    guitar = voicing.guitar
    n = len(guitar.string_pitches)
    low = voicing.lowest_fret()
    height = MAX_FRET_SPAN
    lines = []

    # top row: open (•) / muted (x) markers
    top = "   "
    for si in range(n):
        gn = next((g for g in voicing.guitar_notes if g.string_index == si), None)
        if gn and gn.fret == 0:
            top += _c("\u2022 ", _ORANGE, use_color)
        elif gn and gn.fret is None:
            top += _c("x ", _GREEN, use_color)
        else:
            top += "  "
    lines.append(top)

    def border_row(kind):
        # kind: 'top','mid','bot'
        cells = {"top": ("\u250d", "\u252f", "\u2511"),
                 "mid": ("\u251d", "\u253f", "\u2525"),
                 "bot": ("\u2515", "\u2537", "\u2519")}[kind]
        s = "   " + cells[0]
        for i in range(n - 1):
            s += "\u2501" + cells[1]
        s += "\u2501" + cells[2]
        return _c(s, _PURPLE, use_color)

    for idx, f in enumerate(range(low, low + height + 1)):
        lines.append(border_row("top" if idx == 0 else "mid"))
        row = _c(str(f).ljust(2), _PURPLE, use_color)
        for si in range(n):
            played = any(g.string_index == si and g.fret == f
                         for g in voicing.guitar_notes)
            row += " " + (_c("\u2022", _ORANGE, use_color) if played
                          else _c("\u2502", _PURPLE, use_color))
        lines.append(row)
    lines.append(border_row("bot"))
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Piano
# --------------------------------------------------------------------------- #
_PIANO_TEMPLATE = """\
┌─┬─┬┬─┬─╥─┬─┬┬─┬┬─┬─╥─┬─┬┬─┬─╥─┬─┬┬─┬┬─┬─┐
│ │ ││ │ ║ │ ││ ││ │ ║ │ ││ │ ║ │ ││ ││ │ │
│ │X││X│ ║ │X││X││X│ ║ │X││X│ ║ │X││X││X│ │
│ │X││X│ ║ │X││X││X│ ║ │X││X│ ║ │X││X││X│ │
│ ┕╥┙┕╥┙ ║ ┕╥┙┕╥┙┕╥┙ ║ ┕╥┙┕╥┙ ║ ┕╥┙┕╥┙┕╥┙ │
│  ║  ║  ║  ║  ║  ║  ║  ║  ║  ║  ║  ║  ║  │
│XX║XX║XX║XX║XX║XX║XX║XX║XX║XX║XX║XX║XX║XX│
└──╨──╨──╨──╨──╨──╨──╨──╨──╨──╨──╨──╨──╨──┘"""


class Piano:
    # black notes across the shown octaves: C#,D#,F#,G#,A# repeating
    BLACK = ["C#", "D#", "F#", "G#", "A#"]
    WHITE = ["C", "D", "E", "F", "G", "A", "B"]

    @staticmethod
    def render(note_set, use_color=True):
        played = set(n.integer for n in note_set)

        def replace(line, notes, size):
            out = []
            i = 0
            j = 0
            token = "X" * size
            while j < len(line):
                if line[j:j + size] == token:
                    note = notes[i % len(notes)]
                    i += 1
                    if Note(note).integer in played:
                        label = Note(note).pretty_name().ljust(size)[:size]
                        out.append(_c(label, _ORANGE, use_color))
                    else:
                        out.append(" " * size)
                    j += size
                else:
                    out.append(line[j])
                    j += 1
            return "".join(out)

        result = []
        for ln, line in enumerate(_PIANO_TEMPLATE.splitlines()):
            if ln in (2, 3):
                result.append(replace(line, Piano.BLACK, 1))
            elif ln == 6:
                result.append(replace(line, Piano.WHITE, 2))
            else:
                result.append(line)
        return "\n".join(result)
