"""Chord and ChordQuality — built on the quality trie."""
from __future__ import annotations

import re
from typing import List, Optional

from .qualities import NAMES
from .theory import (
    ChordNotFoundError, Interval, Note, NoteSet, PitchClass,
    full_name_to_semitones, interval,
)


def _interval_names_to_semitones(names):
    # Dedupe pitch classes: a sus chord's added 9th collapses onto its 2nd,
    # so the stored key must match the deduped NoteSet the constructor builds.
    return tuple(sorted(set(full_name_to_semitones(n) % 12 for n in names)))


# reverse map: semitone-set -> quality name (first/shortest wins on collision)
_SEMISET_TO_NAME = {}
for _name, _ivals in NAMES.items():
    _key = _interval_names_to_semitones(_ivals)
    if _key not in _SEMISET_TO_NAME or len(_name) < len(_SEMISET_TO_NAME[_key]):
        _SEMISET_TO_NAME[_key] = _name


class ChordQuality:
    def __init__(self, name: Optional[str] = None, notes: Optional[NoteSet] = None,
                 bass: Optional[str] = None):
        if name is not None:
            self.name = name if bass is None else f"{name}/{bass}"
            self._base_name = name
            self.interval_names = self._intervals_from_name(name)
        elif notes is not None:
            self.interval_names = self._intervals_from_notes(notes)
            self.name = self._name_from_notes(notes)
            self._base_name = self.name
        else:
            raise ValueError("ChordQuality(name=) | ChordQuality(notes=)")

    @staticmethod
    def _intervals_from_name(name):
        ivals = NAMES.get(name) or NAMES.get(f"M{name}")
        if ivals is None:
            raise ChordNotFoundError(name)
        return ivals

    @staticmethod
    def _intervals_from_notes(notes):
        root = notes.root
        return [(n.integer - root.integer) % 12 for n in notes]

    @staticmethod
    def _name_from_notes(notes):
        root = notes.root
        key = tuple(sorted((n.integer - root.integer) % 12 for n in notes))
        name = _SEMISET_TO_NAME.get(key)
        if name is None:
            raise ChordNotFoundError(notes.names())
        return name

    def notes_for(self, root_note) -> NoteSet:
        root = root_note if isinstance(root_note, PitchClass) else Note(root_note)
        result = [root]
        for iv_name in self.interval_names:
            st = full_name_to_semitones(iv_name)
            if st == 0:
                continue
            result.append(root + interval(iv_name))
        return NoteSet(result)

    def __str__(self):
        return self.name


class Chord:
    def __init__(self, notes=None, root_note=None, quality=None, name=None):
        if notes is not None:
            self.notes = notes if isinstance(notes, NoteSet) else NoteSet(list(notes))
            self.root_note = self.notes.root
            self.quality = ChordQuality(notes=self.notes)
        elif root_note is not None and quality is not None:
            self.root_note = root_note if isinstance(root_note, PitchClass) else Note(root_note)
            self.quality = quality
            self.notes = quality.notes_for(self.root_note)
        elif name is not None:
            self.root_note, self.quality, self.notes = self._parse_from_name(name)
        else:
            raise ValueError("Chord(notes=) | Chord(root_note=,quality=) | Chord(name=)")

    @staticmethod
    def _parse_from_name(name):
        if re.search(r"/9", name):
            chord_name, bass = name, None
        else:
            parts = name.split("/")
            chord_name = parts[0]
            bass = parts[1] if len(parts) > 1 else None
        m = re.match(r"([A-G](?:#|b)?)(.*)", chord_name)
        if not m:
            raise ChordNotFoundError(name)
        root_name, quality_name = m.group(1), m.group(2)
        root = Note(root_name)
        quality = ChordQuality(name=quality_name, bass=bass)
        notes = quality.notes_for(root)
        if bass is not None:
            notes = notes + Note(bass)
        return root, quality, notes

    @property
    def name(self):
        return f"{self.root_note}{self.quality._base_name}"

    def pretty_name(self):
        return f"{self.root_note.pretty_name()}{self.quality._base_name}"

    def size(self):
        return self.notes.size()

    def __eq__(self, other):
        return isinstance(other, Chord) and \
            (self.notes & other.notes).size() == self.notes.size()

    def __hash__(self):
        return hash(self.notes)

    def __str__(self):
        return self.name

    def __repr__(self):
        return self.name
