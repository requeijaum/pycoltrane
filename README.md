# pycoltrane

[![tests](https://github.com/requeijaum/pycoltrane/actions/workflows/tests.yml/badge.svg)](https://github.com/requeijaum/pycoltrane/actions/workflows/tests.yml)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![python](https://img.shields.io/badge/python-3.8%2B-blue.svg)

A music theory calculation library and CLI, written in Python 3.

This is a from-scratch Python port of [Coltrane](https://github.com/pedrozath/coltrane)
by Pedro Zath (originally written in Ruby). It reproduces the core music-theory
engine and the terminal rendering, with no external dependencies (pure stdlib).

## Features

- Identify chords from a set of notes (`C E G` → `CM`)
- Look up a chord's notes and voicings on guitar / bass / ukulele
- Render chords and scales as ASCII fretboard / piano diagrams
- Build scales: major, natural minor, the Greek modes, and classic scales
  (pentatonic, blues, harmonic/hungarian minor, whole tone, flamenco, chromatic)
- List the diatonic chords (triads / sevenths) of any scale
- Find scales that contain a set of notes or a set of chords
- Generate notable chord progressions (Pop, Jazz, Blues, …) in any key
- Find which scales/keys a chord sequence fits into

## Install

```sh
python3 -m venv .venv
.venv/bin/pip install -e .
```

This exposes a `coltrane` (and `pycoltrane`) command.

## CLI

Arguments accept three interchangeable styles:

```
key:value            # original Coltrane style
--key value          # GNU style
--key=value          # GNU style, joined
```

Global flags: `--no-color` / `--plain` disable ANSI color (also honored via the
`NO_COLOR` env var), `--color` forces it on. Color is auto-disabled when output
is piped or redirected (not a terminal). The `representation` key also accepts
the aliases `--rep` and `--instrument`.

```sh
coltrane find chord by notes notes:C-E-G
coltrane show chord --chord CM7 --representation guitar
coltrane show chord chord:CM7 rep:piano --no-color
coltrane show scale scale:major tone:C representation:piano
coltrane find scale by notes notes:C-D-E-F-G-A-B
coltrane find scale by chords chords:CM7-Dm7
coltrane chords scale:major tone:C
coltrane show progression progression:Pop tone:C
coltrane find progressions from chords chords:CM-GM-Am-FM
```

Available scales for `scale:` — `major`, `minor`, the Greek modes
(`dorian`, `phrygian`, …) and the classic scales
(`pentatonic_major`, `blues_minor`, `harmonic_minor`, `whole_tone`, …).
Representations: `guitar` (default), `bass`, `ukulele`, `piano`.

## Library

```python
from pycoltrane import Chord, Scale, NoteSet, Note, Guitar, Piano, Progression

Chord(notes=NoteSet([Note("C"), Note("E"), Note("G")])).name   # 'CM'
Chord(name="CM7").notes.names()                                # ['C','E','G','B']
Scale.major("G").notes.names()                                 # ['G','A','B','C','D','E','F#']
[c.name for c in Scale.major("C").triads()]                    # ['CM','Dm','Em','FM','GM','Am','Bdim']
[c.name for c in Progression.notable("Pop", "C").chords]       # ['CM','GM','Am','FM']

from pycoltrane import render_guitar_chord
print(render_guitar_chord(Guitar().find_chords("CM7")[0]))
print(Piano.render(Chord(name="CM").notes))
```

## Tests

```sh
.venv/bin/pip install pytest
.venv/bin/python -m pytest tests/
```

## License

MIT. Original concept and Ruby implementation © Pedro Zath.

## Harmonic analysis (added in this port)

```sh
coltrane analyze chords:Em7-Am7-F#m7-E5-D5-B5-A5          # key/mode + Roman numerals + borrowed chords
coltrane solo chords:Dm-Bb-F6-C9-G tone:D mode:minor     # scale to solo over each chord
coltrane transpose chords:Bm-Em-D-A9 semitones:-2 tone:B minor:1
coltrane sheet title:Milicia sections:"Verso=Em7-Am7;Final=E5-D5" out:folha.md
```

* Chord names are normalised: `Bm7(b5)`, `Bbm7M`, `7M`, `maj7`, `ø`, `°`, `min` all work.
* Power chords (`E5`) are supported; they have no third, so they do not define a mode.
* `Bm7b5`/`dim7` spell correctly (B D F A, not B D E# A).
* `sheet` writes a Markdown page: key, degrees, per-chord scales, bass fretboards and a transposition table.
* Limits: heuristic key detection (chord coverage + first/last root); no audio analysis.
