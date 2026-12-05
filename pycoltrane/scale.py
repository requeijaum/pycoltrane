"""Scales: classic scales, diatonic/major/minor, greek modes, tertian chords,
and scale search (having_notes / having_chords)."""
from __future__ import annotations

from typing import List, Optional

from .chord import Chord, ChordQuality
from .qualities import NAMES
from .theory import (
    ChordNotFoundError, Interval, Note, NoteSet, PitchClass,
    full_name_to_semitones,
)

# name -> relative interval (step) pattern in semitones
CLASSIC_SCALES = {
    "Pentatonic Major": [2, 2, 3, 2, 3],
    "Blues Major": [2, 1, 1, 3, 2, 3],
    "Harmonic Minor": [2, 1, 2, 2, 1, 3, 1],
    "Hungarian Minor": [2, 1, 2, 1, 1, 3, 1],
    "Pentatonic Minor": [3, 2, 2, 3, 2],
    "Blues Minor": [3, 2, 1, 1, 3, 2],
    "Whole Tone": [2, 2, 2, 2, 2, 2],
    "Flamenco": [1, 3, 1, 2, 1, 2, 2],
    "Chromatic": [1] * 12,
}

GREEK_MODES = ["Ionian", "Dorian", "Phrygian", "Lydian",
               "Mixolydian", "Aeolian", "Locrian"]

# chord-quality intervals precomputed as semitone-sets for scale.chords()
_QUALITY_SEMISETS = {
    name: sorted(full_name_to_semitones(i) % 12 for i in ivals)
    for name, ivals in NAMES.items()
}


def _steps_to_semitone_offsets(steps):
    """[2,2,1,...] -> [0,2,4,5,...] cumulative offsets, one per degree."""
    offsets = [0]
    for s in steps[:-1]:
        offsets.append(offsets[-1] + s)
    return offsets


class Scale:
    def __init__(self, steps=None, tone="C", mode=1, name=None, notes=None):
        self._name = name
        if steps is not None:
            self.tone = Note(tone)
            steps = steps[mode - 1:] + steps[:mode - 1]
            self.offsets = _steps_to_semitone_offsets(steps)
            self._notes = None
        elif notes is not None:
            self._notes = notes if isinstance(notes, NoteSet) else NoteSet(list(notes))
            self.tone = self._notes.root
            ints = [(n.integer - self.tone.integer) % 12 for n in self._notes]
            self.offsets = ints
        else:
            raise ValueError("Scale(steps=) | Scale(notes=)")

    # ---- factories -------------------------------------------------------- #
    @classmethod
    def classic(cls, name, tone="C", mode=1):
        return cls(steps=list(CLASSIC_SCALES[name]), tone=tone, mode=mode, name=name)

    @classmethod
    def major(cls, tone="C"):
        return DiatonicScale(tone, major=True)

    @classmethod
    def minor(cls, tone="A"):
        return DiatonicScale(tone, major=False)

    @classmethod
    def greek_mode(cls, mode, tone="C"):
        return GreekMode(mode, tone)

    @classmethod
    def fetch(cls, name, tone="C"):
        key = name.strip()
        norm = key.lower().replace("_", " ")
        if norm in ("major",):
            return cls.major(tone)
        if norm in ("natural minor", "minor"):
            return cls.minor(tone)
        for sname in CLASSIC_SCALES:
            if sname.lower() == norm:
                return cls.classic(sname, tone)
        for gm in GREEK_MODES:
            if gm.lower() == norm:
                return cls.greek_mode(gm, tone)
        raise ValueError(f"Unknown scale: {name}")

    @staticmethod
    def known_scales():
        return ["Major", "Natural Minor"] + list(CLASSIC_SCALES.keys())

    @staticmethod
    def standard_scales():
        return [s for s in Scale.known_scales() if s != "Chromatic"]

    # ---- properties ------------------------------------------------------- #
    @property
    def name(self):
        if self._name:
            return self._name
        return None

    def full_name(self):
        return f"{self.tone} {self.name}"

    def pretty_name(self):
        return f"{self.tone.pretty_name()} {self.name}"

    @property
    def notes(self) -> NoteSet:
        if self._notes is None:
            self._notes = NoteSet([self.tone + Interval(semitones=o) for o in self.offsets])
        return self._notes

    def size(self):
        return len(self.offsets)

    def degree(self, d):
        if d < 1 or d > self.size():
            raise ValueError(d)
        return self.tone + Interval(semitones=self.offsets[d - 1])

    def include(self, arg) -> bool:
        ns = NoteSet.of(arg) if isinstance(arg, PitchClass) else arg
        return (self.notes & ns).size() == ns.size()

    # ---- chords ----------------------------------------------------------- #
    def tertians(self, n=3):
        notes = self.notes.notes
        size = self.size()
        out = []
        for d in range(size):
            picked = [notes[(d + i * 2) % size] for i in range(n)]
            try:
                out.append(Chord(notes=NoteSet(picked)))
            except ChordNotFoundError:
                continue
        return out

    def triads(self):
        return self.tertians(3)

    def sevenths(self):
        return self.tertians(4)

    def chords(self, size=None):
        """All chords buildable on scale degrees whose quality matches a
        rotation of the scale's interval content."""
        scale_ints = sorted(self.offsets)
        results = []
        for qname, qints in _QUALITY_SEMISETS.items():
            if size is not None:
                lo, hi = (size, size) if isinstance(size, int) else (size[0], size[-1])
                if not (lo <= len(qints) <= hi):
                    continue
            for index, root_offset in enumerate(self.offsets):
                # transpose the quality onto this degree
                transposed = sorted((root_offset + i) % 12 for i in qints)
                if set(transposed).issubset(set(scale_ints)):
                    root = self.degree(index + 1)
                    try:
                        results.append(Chord(root_note=root,
                                             quality=ChordQuality(name=qname)))
                    except ChordNotFoundError:
                        continue
        return results

    def __and__(self, other):
        return self.notes & other

    def __eq__(self, other):
        return isinstance(other, Scale) and \
            self.name == other.name and self.tone == other.tone

    def __hash__(self):
        return hash((self.name, self.tone.integer))

    def __str__(self):
        return self.full_name()

    def __repr__(self):
        return self.full_name()


LETTERS = ["C", "D", "E", "F", "G", "A", "B"]

# Major-scale step pattern (whole/half steps) as semitone offsets from tonic.
_MAJOR_STEPS = [2, 2, 1, 2, 2, 2, 1]
_MINOR_STEPS = [2, 1, 2, 2, 1, 2, 2]


class DiatonicScale(Scale):
    def __init__(self, tone, major=True):
        self._major = major
        tone = tone if isinstance(tone, Note) else Note(tone)
        steps = _MAJOR_STEPS if major else _MINOR_STEPS
        offsets = _steps_to_semitone_offsets(steps)
        start_letter = LETTERS.index(tone.letter)
        notes = []
        for i, off in enumerate(offsets):
            letter = LETTERS[(start_letter + i) % 7]
            notes.append((tone + Interval(semitones=off)).as_letter(letter))
        super().__init__(notes=NoteSet(notes))
        self.tone = tone

    @property
    def name(self):
        return "Major" if self._major else "Natural Minor"

    def major(self):
        return self._major


class GreekMode(Scale):
    def __init__(self, mode, tone):
        self._mode = mode
        tone = tone if isinstance(tone, Note) else Note(tone)
        mode_index = [m.lower() for m in GREEK_MODES].index(mode.lower())
        # Parent major scale whose (mode_index)-th degree is `tone`.
        major_offsets = _steps_to_semitone_offsets(_MAJOR_STEPS)
        parent_tonic = tone - Interval(semitones=major_offsets[mode_index],
                                       letter_distance=mode_index + 1)
        parent_notes = DiatonicScale(parent_tonic).notes.notes
        rotated = parent_notes[mode_index:] + parent_notes[:mode_index]
        super().__init__(notes=NoteSet(rotated))
        self.tone = tone
        self._name = mode.capitalize()

    @property
    def name(self):
        return self._name


class Key(DiatonicScale):
    def __init__(self, notation):
        import re
        m = re.match(r"([A-G][#b]?)([mM]?)", notation)
        note, s = m.group(1), m.group(2)
        super().__init__(note, major=(s != "m"))


# --------------------------------------------------------------------------- #
# Scale search
# --------------------------------------------------------------------------- #
def having_notes(notes: NoteSet):
    """Return list of scales that contain at least one of the given notes."""
    from .theory import NOTATION
    found = []
    for tone_name in NOTATION:
        for sname in Scale.standard_scales():
            scale = Scale.fetch(sname, tone_name)
            if (scale.notes & notes).size() > 0:
                found.append(scale)
    return found


def scales_having_all_notes(notes: NoteSet):
    """Scales that fully contain the given notes."""
    return [s for s in having_notes(notes) if s.include(notes)]


def having_chords(*chords):
    ns = NoteSet([])
    for c in chords:
        if not isinstance(c, Chord):
            from .analysis import parse_chord  # tolerant spellings (Bm7(b5), 7M, ...)
            c = parse_chord(c)
        ns = ns + c.notes
    return scales_having_all_notes(ns)
