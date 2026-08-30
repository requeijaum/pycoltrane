"""Core music theory for pycoltrane — a Python3 port of Coltrane (pedrozath/coltrane).

Pure functional/OO model: pitch classes, notes, intervals, note sets, chord
qualities (trie of named intervals), chords, scales and progressions.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import List, Optional, Sequence, Union


# --------------------------------------------------------------------------- #
# Errors
# --------------------------------------------------------------------------- #
class ColtraneError(Exception):
    pass


class ChordNotFoundError(ColtraneError):
    pass


class WrongArgumentsError(ColtraneError):
    pass


class InvalidNoteError(ColtraneError):
    pass


# --------------------------------------------------------------------------- #
# Interval naming helpers
# --------------------------------------------------------------------------- #
# Simple (within-octave) interval names indexed by semitone 0..11.
SEMITONE_NAMES = [
    "P1", "m2", "M2", "m3", "M3", "P4", "A4", "P5", "m6", "M6", "m7", "M7",
]

QUALITY_NAMES = {
    "P": "Perfect", "m": "Minor", "M": "Major",
    "A": "Augmented", "d": "Diminished",
}

SINGLE_DISTANCE_NAMES = [
    "Unison", "Second", "Third", "Fourth", "Fifth", "Sixth", "Seventh",
]
COMPOUND_DISTANCE_NAMES = [
    "Octave", "Ninth", "Tenth", "Eleventh", "Twelfth",
    "Thirteenth", "Fourteenth", "Double Octave",
]
DISTANCE_NAMES = SINGLE_DISTANCE_NAMES + COMPOUND_DISTANCE_NAMES

# For each letter-distance number (1..7) the semitone count of its
# perfect/major reference, and whether it is a "perfect" class interval.
_REFERENCE_SEMITONES = {1: 0, 2: 2, 3: 4, 4: 5, 5: 7, 6: 9, 7: 11}
_PERFECT_CLASS = {1, 4, 5}


def _distance_name(number: int) -> str:
    return DISTANCE_NAMES[number - 1]


def interval_full_name(letter_distance: int, semitones: int) -> str:
    """Full interval name (e.g. 'Major Third') from letter distance + semitones."""
    # normalize compound to base number 1..7 keeping the display distance
    display_number = letter_distance
    base_number = letter_distance
    while base_number > 7:
        base_number -= 7
    ref = _REFERENCE_SEMITONES[base_number]
    # bring semitone difference into nearest -6..+6 window
    diff = semitones - ref
    diff = ((diff + 6) % 12) - 6
    if base_number in _PERFECT_CLASS:
        quality = {0: "P", 1: "A", -1: "d", 2: "A", -2: "d"}.get(diff, "P")
    else:
        quality = {0: "M", -1: "m", 1: "A", -2: "d", -3: "d"}.get(diff, "M")
    return f"{QUALITY_NAMES[quality]} {_distance_name(display_number)}"


@lru_cache(maxsize=None)
def full_name_to_semitones(full_name: str) -> int:
    """Inverse: 'Major Third' -> 4, 'Minor Ninth' -> 13, etc."""
    parts = full_name.split()
    if parts[0] == "Double":
        # e.g. 'Double Octave' — only distance
        quality, distance = "P", "Double Octave"
    else:
        quality = {v: k for k, v in QUALITY_NAMES.items()}[parts[0]]
        distance = " ".join(parts[1:])
    number = DISTANCE_NAMES.index(distance) + 1
    octaves = (number - 1) // 7
    base_number = number - octaves * 7
    ref = _REFERENCE_SEMITONES[base_number]
    if base_number in _PERFECT_CLASS:
        delta = {"P": 0, "A": 1, "d": -1}[quality]
    else:
        delta = {"M": 0, "m": -1, "A": 1, "d": -2}[quality]
    return ref + delta + 12 * octaves


# --------------------------------------------------------------------------- #
# PitchClass / Note
# --------------------------------------------------------------------------- #
NOTATION = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
LETTERS = ["C", "D", "E", "F", "G", "A", "B"]
LETTER_SEMITONE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
ALTERATIONS = {"b": -1, "#": 1}


class PitchClass:
    """One of the 12 pitch classes, identified by an integer 0..11."""

    __slots__ = ("integer",)

    def __init__(self, arg):
        if isinstance(arg, str):
            self.integer = NOTATION.index(arg)
        elif isinstance(arg, PitchClass):
            self.integer = arg.integer
        elif isinstance(arg, int):
            self.integer = arg % 12
        else:
            raise WrongArgumentsError(arg)

    @property
    def name(self) -> str:
        return NOTATION[self.integer]

    @property
    def letter(self) -> str:
        return self.name[0]

    def pretty_name(self) -> str:
        return self.name.replace("b", "\u266D").replace("#", "\u266F")

    def accidental(self) -> bool:
        return "#" in self.name or "b" in self.name

    def sharp(self) -> bool:
        return "#" in self.name

    def flat(self) -> bool:
        return "b" in self.name

    def __eq__(self, other):
        return isinstance(other, PitchClass) and self.integer == other.integer

    def __hash__(self):
        return self.integer

    def __lt__(self, other):
        return self.integer < other.integer

    def __add__(self, other):
        if isinstance(other, Interval):
            return PitchClass(self.integer + other.semitones)
        if isinstance(other, int):
            return PitchClass(self.integer + other)
        if isinstance(other, PitchClass):
            return PitchClass(self.integer + other.integer)
        return NotImplemented

    def __sub__(self, other):
        if isinstance(other, Interval):
            return PitchClass(self.integer - other.semitones)
        if isinstance(other, int):
            return PitchClass(self.integer - other)
        if isinstance(other, PitchClass):
            return Interval(self, other)
        return NotImplemented

    def __repr__(self):
        return self.name

    def __str__(self):
        return self.name


class Note(PitchClass):
    """A pitch class with an explicit letter spelling and alteration."""

    __slots__ = ("letter_name", "alteration")

    def __init__(self, arg):
        if isinstance(arg, Note):
            self.letter_name = arg.letter_name
            self.alteration = arg.alteration
            self.integer = arg.integer
            return
        if isinstance(arg, PitchClass):
            arg = arg.name
        if isinstance(arg, int):
            arg = NOTATION[arg % 12]
        if not isinstance(arg, str) or not arg:
            raise InvalidNoteError(arg)
        letter = arg[0]
        if letter not in LETTER_SEMITONE:
            raise InvalidNoteError(arg)
        alteration = 0
        for ch in arg[1:]:
            if ch not in ALTERATIONS:
                raise InvalidNoteError(arg)
            alteration += ALTERATIONS[ch]
        self.letter_name = letter
        self.alteration = alteration
        self.integer = (LETTER_SEMITONE[letter] + alteration) % 12

    @property
    def name(self) -> str:
        if self.alteration >= 0:
            acc = "#" * self.alteration
        else:
            acc = "b" * (-self.alteration)
        return f"{self.letter_name}{acc}"

    @property
    def letter(self) -> str:
        return self.letter_name

    def pretty_name(self) -> str:
        return self.name.replace("b", "\u266D").replace("#", "\u266F")

    def accidental(self) -> bool:
        return self.alteration != 0

    def sharp(self) -> bool:
        return self.alteration > 0

    def flat(self) -> bool:
        return self.alteration < 0

    def as_letter(self, letter: str) -> "Note":
        """Respell this pitch using the given letter, minimal accidental."""
        natural = LETTER_SEMITONE[letter]
        diff = self.integer - natural
        diff = ((diff + 6) % 12) - 6
        n = Note.__new__(Note)
        n.letter_name = letter
        n.alteration = diff
        n.integer = (natural + diff) % 12
        return n

    def __add__(self, other):
        if isinstance(other, Interval):
            # spell with correct letter distance when possible
            new_letter = LETTERS[(LETTERS.index(self.letter_name) +
                                  (other.letter_distance - 1)) % 7]
            return Note((self.integer + other.semitones) % 12).as_letter(new_letter)
        if isinstance(other, int):
            return Note(NOTATION[(self.integer + other) % 12])
        return NotImplemented

    def __sub__(self, other):
        if isinstance(other, (Note, PitchClass)) and not isinstance(other, Interval):
            return Interval(other, self)
        if isinstance(other, Interval):
            new_letter = LETTERS[(LETTERS.index(self.letter_name) -
                                  (other.letter_distance - 1)) % 7]
            return Note((self.integer - other.semitones) % 12).as_letter(new_letter)
        if isinstance(other, int):
            return Note(NOTATION[(self.integer - other) % 12])
        return NotImplemented

    def __hash__(self):
        return self.integer


# --------------------------------------------------------------------------- #
# Interval
# --------------------------------------------------------------------------- #
class Interval:
    """A named interval, carrying both semitone size and letter distance."""

    __slots__ = ("semitones", "letter_distance")

    def __init__(self, a=None, b=None, *, semitones=None, letter_distance=None):
        if a is not None and b is not None:
            # two pitch-classes / notes, ascending a -> b
            self.semitones = (b.integer - a.integer) % 12
            la = a.letter if hasattr(a, "letter") else "C"
            lb = b.letter if hasattr(b, "letter") else "C"
            self.letter_distance = (LETTERS.index(lb) - LETTERS.index(la)) % 7 + 1
        elif semitones is not None:
            self.semitones = semitones
            if letter_distance is not None:
                self.letter_distance = letter_distance
            else:
                self.letter_distance = _default_letter_distance(semitones % 12)
        elif isinstance(a, str):
            self.semitones = full_name_to_semitones(_expand_short_name(a))
            self.letter_distance = _default_letter_distance(self.semitones % 12)
        else:
            raise WrongArgumentsError("Interval(a,b) | Interval(semitones=)")

    @property
    def name(self) -> str:
        return SEMITONE_NAMES[self.semitones % 12]

    @property
    def full_name(self) -> str:
        return interval_full_name(self.letter_distance, self.semitones)

    def __eq__(self, other):
        return isinstance(other, Interval) and \
            self.semitones % 12 == other.semitones % 12

    def __hash__(self):
        return self.semitones % 12

    def __repr__(self):
        return self.full_name


_SHORT_TO_FULL = {i: interval_full_name(_default_ld, i)
                  for i, _default_ld in
                  [(0, 1), (1, 2), (2, 2), (3, 3), (4, 3), (5, 4),
                   (6, 4), (7, 5), (8, 6), (9, 6), (10, 7), (11, 7)]}


def _default_letter_distance(semitone: int) -> int:
    return {0: 1, 1: 2, 2: 2, 3: 3, 4: 3, 5: 4,
            6: 4, 7: 5, 8: 6, 9: 6, 10: 7, 11: 7}[semitone % 12]


def _expand_short_name(name: str) -> str:
    return _SHORT_TO_FULL[SEMITONE_NAMES.index(name)]


# convenient interval factories by full name
def interval(full_name: str) -> Interval:
    st = full_name_to_semitones(full_name)
    parts = full_name.split()
    distance = " ".join(parts[1:]) if parts[0] != "Double" else "Double Octave"
    ld = DISTANCE_NAMES.index(distance) + 1
    return Interval(semitones=st, letter_distance=ld)


# --------------------------------------------------------------------------- #
# NoteSet
# --------------------------------------------------------------------------- #
class NoteSet:
    def __init__(self, notes: Sequence):
        seen = []
        for n in notes:
            if n is None:
                continue
            note = n if isinstance(n, PitchClass) else Note(n)
            if note not in seen:
                seen.append(note)
        self.notes: List[PitchClass] = seen

    @classmethod
    def of(cls, *notes) -> "NoteSet":
        return cls(list(notes))

    @property
    def root(self):
        return self.notes[0]

    def names(self):
        return [n.name for n in self.notes]

    def pretty_names(self):
        return [n.pretty_name() for n in self.notes]

    def integers(self):
        return [n.integer for n in self.notes]

    def index(self, note):
        target = Note(note) if not isinstance(note, PitchClass) else note
        for i, n in enumerate(self.notes):
            if n.integer == target.integer:
                return i
        return None

    def include(self, note) -> bool:
        return self.index(note) is not None

    def __and__(self, other):
        oi = set(other.integers())
        return NoteSet([n for n in self.notes if n.integer in oi])

    def __add__(self, other):
        if isinstance(other, Interval):
            return NoteSet([n + other for n in self.notes])
        if isinstance(other, NoteSet):
            return NoteSet(self.notes + other.notes)
        if isinstance(other, PitchClass):
            return NoteSet(self.notes + [other])
        return NotImplemented

    def __sub__(self, other):
        if isinstance(other, NoteSet):
            oi = set(other.integers())
            return NoteSet([n for n in self.notes if n.integer not in oi])
        if isinstance(other, Interval):
            return NoteSet([n - other for n in self.notes])
        return NotImplemented

    def __eq__(self, other):
        return isinstance(other, NoteSet) and (self & other).size() == self.size()

    def __hash__(self):
        return hash(tuple(sorted(self.integers())))

    def size(self):
        return len(self.notes)

    def __len__(self):
        return len(self.notes)

    def __iter__(self):
        return iter(self.notes)

    def __getitem__(self, i):
        return self.notes[i]

    def rotate(self, n):
        n %= len(self.notes) or 1
        return NoteSet(self.notes[n:] + self.notes[:n])

    def __repr__(self):
        return " ".join(self.names())
