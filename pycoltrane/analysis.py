"""Harmonic analysis on top of the core engine.

* chord-name normalisation (Bm7(b5), BbM7, 7M, ... -> pycoltrane names)
* key / mode detection for a chord list
* Roman-numeral (functional) analysis with modal-borrowing detection
* per-chord solo-scale suggestions
* chord transposition
* ASCII fretboard for scales/chord tones, and a Markdown "song sheet"
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Tuple

from .chord import Chord
from .representation import Bass
from .scale import Scale
from .theory import ChordNotFoundError, Note, NOTATION

FLAT_NAMES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]

# --------------------------------------------------------------------------- #
# Chord parsing
# --------------------------------------------------------------------------- #
_ALIASES = [
    (r"^(m|min|-)\(?(M7|maj7|7M|M)\)?$", "m(M7)"),
    (r"^(m|min|-)7?\(?b5\)?$", "m7b5"),
    (r"^(\u00f8|\u00f87)$", "m7b5"),
    (r"^(\u00b0|o|dim)7$", "dim7"),
    (r"^(\u00b0|o|dim)$", "dim"),
    (r"^(maj7|Maj7|7M|\u0394|\u03947)$", "M7"),
    (r"^(maj9|Maj9|9M)$", "M9"),
    (r"^(min|-)$", "m"),
    (r"^(min7|-7)$", "m7"),
    (r"^(min9|-9)$", "m9"),
    (r"^(maj|Maj)$", "M"),
    (r"^sus$", "sus4"),
]


def split_chord(name: str) -> Tuple[str, str, Optional[str]]:
    """'Dm7/A' -> ('D','m7','A'); keeps '6/9' intact."""
    m = re.match(r"^([A-G](?:#|b)?)(.*)$", name.strip())
    if not m:
        raise ChordNotFoundError(name)
    root, rest = m.group(1), m.group(2)
    bass = None
    if "/" in rest and not rest.endswith("/9"):
        rest, bass = rest.rsplit("/", 1)
        if not re.match(r"^[A-G](?:#|b)?$", bass):
            raise ChordNotFoundError(name)
    return root, rest.strip(), bass


def normalize_chord_name(name: str) -> str:
    root, q, bass = split_chord(name)
    for pat, repl in _ALIASES:
        if re.match(pat, q):
            q = repl
            break
    return f"{root}{q}" + (f"/{bass}" if bass else "")


def parse_chord(name: str) -> Chord:
    return Chord(name=normalize_chord_name(name))


# --------------------------------------------------------------------------- #
# Roman numerals
# --------------------------------------------------------------------------- #
_ROMAN = {0: "I", 1: "bII", 2: "II", 3: "bIII", 4: "III", 5: "IV", 6: "#IV",
          7: "V", 8: "bVI", 9: "VI", 10: "bVII", 11: "VII"}


def roman_numeral(chord: Chord, tonic) -> str:
    base = _ROMAN[(chord.root_note.integer - tonic.integer) % 12]
    q = chord.quality._base_name
    if q.startswith("dim"):
        num = base.lower() + "\u00b0" + q[3:]
    elif q == "m7b5":
        num = base.lower() + "\u00f8"
    elif q.startswith("m"):
        num = base.lower() + q[1:]
    elif q == "M":
        num = base
    elif q.startswith("Msus"):
        num = base + q[1:]
    else:
        num = base + q
    qn = chord.quality.name
    if "/" in qn and not qn.endswith("/9"):
        num += "/" + qn.split("/")[-1]
    return num


# --------------------------------------------------------------------------- #
# Modes and key detection
# --------------------------------------------------------------------------- #
MODES_PRIORITY = ["Ionian", "Aeolian", "Dorian", "Mixolydian", "Phrygian", "Lydian"]


def mode_scale(mode: str, tone) -> Scale:
    tone = tone if isinstance(tone, str) else tone.name
    if mode == "Ionian":
        return Scale.major(tone)
    if mode == "Aeolian":
        return Scale.minor(tone)
    return Scale.greek_mode(mode, tone)


def mode_label(mode: str) -> str:
    return {"Ionian": "maior (j\u00f4nio)", "Aeolian": "menor natural (e\u00f3lio)",
            "Dorian": "d\u00f3rico", "Mixolydian": "mixol\u00eddio",
            "Phrygian": "fr\u00edgio", "Lydian": "l\u00eddio"}[mode]


def _covers(scale: Scale, chord: Chord) -> bool:
    return scale.include(chord.notes)


def detect_keys(chords: Sequence[Chord], top: int = 5):
    """Rank (tonic, mode). Score: chords inside the scale, then tonic = first /
    last chord root, then tonic chord present, then mode priority."""
    if not chords:
        return []
    first, last = chords[0].root_note.integer, chords[-1].root_note.integer
    names_by_pc = {c.root_note.integer: c.root_note.name for c in chords}
    use_flats = any("b" in n for n in names_by_pc.values())
    cands = []
    for i in range(12):
        tone = names_by_pc.get(i) or (FLAT_NAMES[i] if use_flats else NOTATION[i])
        for pri, mode in enumerate(MODES_PRIORITY):
            sc = mode_scale(mode, tone)
            inside = [c for c in chords if _covers(sc, c)]
            outside = [c for c in chords if not _covers(sc, c)]
            score = len(inside) * 10 + (3 if i == first else 0) + \
                (2 if i == last else 0) + (1 if i in names_by_pc else 0) - pri * 0.1
            cands.append((score, tone, mode, sc, inside, outside))
    cands.sort(key=lambda t: -t[0])
    return cands[:top]


def borrowed_from(chord: Chord, tonic: str, primary_mode: str) -> Optional[str]:
    """Mode on the same tonic that contains the chord with the fewest note
    changes relative to the primary mode (ties: MODES_PRIORITY order)."""
    primary = mode_scale(primary_mode, tonic)
    best, best_cost = None, 99
    for mode in MODES_PRIORITY:
        if mode == primary_mode:
            continue
        sc = mode_scale(mode, tonic)
        if _covers(sc, chord):
            cost = sum(1 for n in sc.notes.names() if not primary.include(Note(n)))
            if cost < best_cost:
                best, best_cost = mode, cost
    return best


def analyze(chord_names: Sequence[str], tonic: Optional[str] = None,
            mode: Optional[str] = None) -> Dict:
    chords = [parse_chord(n) for n in chord_names]
    if tonic and mode:
        sc = mode_scale(mode, tonic)
        key = (0, tonic, mode, sc, [c for c in chords if _covers(sc, c)],
               [c for c in chords if not _covers(sc, c)])
        alts = []
    else:
        ranked = detect_keys(chords)
        key, alts = ranked[0], ranked[1:]
    _, tone, mode, scale, _inside, _outside = key
    tonic_note = Note(tone)
    rows = []
    for name, c in zip(chord_names, chords):
        row = dict(name=name, chord=c.name, notes=c.notes.names(),
                   roman=roman_numeral(c, tonic_note), diatonic=_covers(scale, c))
        if not row["diatonic"]:
            row["borrowed"] = borrowed_from(c, tone, mode)
        rows.append(row)
    return dict(tonic=tone, mode=mode, scale=scale, rows=rows,
                alternatives=alts, chords=chords)


# --------------------------------------------------------------------------- #
# Solo-scale suggestions
# --------------------------------------------------------------------------- #
def solo_suggestions(result: Dict) -> List[Dict]:
    tone, mode, primary = result["tonic"], result["mode"], result["scale"]
    minorish = mode in ("Aeolian", "Dorian", "Phrygian")
    pent = Scale.classic("Pentatonic Minor" if minorish else "Pentatonic Major", tone)
    out = []
    for row, chord in zip(result["rows"], result["chords"]):
        use, why = None, ""
        if row["diatonic"]:
            use, why = primary, f"dentro de {tone} {mode_label(mode)}"
        else:
            m = row.get("borrowed")
            if m:
                use, why = mode_scale(m, tone), f"empr\u00e9stimo modal: {tone} {mode_label(m)}"
            else:
                for gm in MODES_PRIORITY:
                    sc = mode_scale(gm, chord.root_note.name)
                    if _covers(sc, chord):
                        use = sc
                        why = f"fora do tom: usar {chord.root_note.name} {mode_label(gm)} neste acorde"
                        break
        if use is None:
            why = ("nenhum modo diat\u00f4nico cont\u00e9m este acorde: "
                   "tocar s\u00f3 as notas do acorde e conferir a cifra")
        changed = ""
        if use is not None and use is not primary:
            new = [n for n in use.notes.names() if not primary.include(Note(n))]
            lost = [n for n in primary.notes.names() if not use.include(Note(n))]
            if new:
                changed = "notas novas: " + " ".join(new) + \
                    (" (no lugar de " + " ".join(lost) + ")" if lost else "")
        out.append(dict(chord=row["name"], roman=row["roman"],
                        tones=" ".join(chord.notes.names()),
                        scale=use.pretty_name() if use is not None else "-",
                        why=why, changed=changed, pentatonic=pent.pretty_name()))
    return out


# --------------------------------------------------------------------------- #
# Transposition
# --------------------------------------------------------------------------- #
def _shift_note(name: str, semis: int, flats: bool) -> str:
    return (FLAT_NAMES if flats else NOTATION)[(Note(name).integer + semis) % 12]


def transpose_chord(name: str, semis: int, flats: Optional[bool] = None) -> str:
    root, q, bass = split_chord(name)
    if flats is None:
        flats = "b" in root or (bass is not None and "b" in bass)
    out = _shift_note(root, semis, flats) + q
    return out + ("/" + _shift_note(bass, semis, flats) if bass else "")


_FLAT_PCS_MAJOR = {5, 10, 3, 8, 1, 6}   # F Bb Eb Ab Db Gb
_FLAT_PCS_MINOR = {2, 7, 0, 5, 10, 3}   # Dm Gm Cm Fm Bbm Ebm


def prefers_flats(tonic_pc: int, minorish: bool) -> bool:
    return (tonic_pc % 12) in (_FLAT_PCS_MINOR if minorish else _FLAT_PCS_MAJOR)


def transpose_progression(names: Sequence[str], semis: int,
                          tonic: Optional[str] = None,
                          minorish: bool = False) -> List[str]:
    flats = None
    if tonic is not None:
        flats = prefers_flats(Note(tonic).integer + semis, minorish)
    return [transpose_chord(n, semis, flats) for n in names]


# --------------------------------------------------------------------------- #
# Fretboards
# --------------------------------------------------------------------------- #
def render_fretboard(note_names: Sequence[str], root: str, instrument=None,
                     frets: int = 12, title: str = "") -> str:
    """ASCII neck. Root in [brackets]; other notes plain."""
    inst = instrument or Bass()
    ints = {Note(n).integer: n for n in note_names}
    rootpc = Note(root).integer
    lines = [title] if title else []
    lines.append("     " + "".join(f"{f:^5d}" for f in range(frets + 1)))
    for i in reversed(range(len(inst.string_pitches))):
        base = inst.string_pitches[i].integer
        cells = []
        for f in range(frets + 1):
            pc = (base + f) % 12
            if pc in ints:
                n = ints[pc]
                cells.append((f"[{n}]" if pc == rootpc else n).center(5, "-"))
            else:
                cells.append("-----")
        lines.append(inst.tuning[i][:-1].ljust(3) + "  " + "".join(cells))
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Markdown song sheet
# --------------------------------------------------------------------------- #
def _fence(s: str) -> str:
    return "```\n" + s.rstrip() + "\n```"


def sheet_markdown(title: str, sections: Sequence[Tuple[str, Sequence[str]]],
                   tonic: Optional[str] = None, mode: Optional[str] = None,
                   transpositions: Sequence[int] = (-3, -2, -1, 1, 2, 3),
                   notes: Sequence[str] = ()) -> str:
    allnames: List[str] = []
    for _, ch in sections:
        for c in ch:
            if c not in allnames:
                allnames.append(c)
    res = analyze(allnames, tonic, mode)
    tone, md = res["tonic"], res["mode"]
    L = [f"# {title}: folha de an\u00e1lise (gerada pelo pycoltrane)\n"]
    L += [f"> {n}" for n in notes]
    if notes:
        L.append("")
    L.append(f"**Tom/modo mais prov\u00e1vel:** {tone} {mode_label(md)}  ")
    L.append(f"Escala: {' '.join(res['scale'].notes.names())}\n")
    if res["alternatives"]:
        L.append("Alternativas pr\u00f3ximas:")
        for _, t, m, _, _ins, outs in res["alternatives"][:3]:
            L.append(f"- {t} {mode_label(m)}: acordes fora do tom: "
                     + (", ".join(c.name for c in outs) or "nenhum"))
        L.append("")
    L.append("## Graus por se\u00e7\u00e3o\n")
    by = {r["name"]: r for r in res["rows"]}
    for label, ch in sections:
        L.append(f"**{label}:** " + " - ".join(f"{c} ({by[c]['roman']})" for c in ch) + "  ")
    L.append("\n## Acordes: notas, escala e solo\n")
    L += ["| Acorde | Grau | Notas | Escala sugerida | Observa\u00e7\u00e3o |", "|---|---|---|---|---|"]
    sugg = solo_suggestions(res)
    for s in sugg:
        obs = "; ".join(x for x in (s["why"], s["changed"]) if x)
        L.append(f"| {s['chord']} | {s['roman']} | {s['tones']} | {s['scale']} | {obs} |")
    L.append(f"\nPentat\u00f4nica segura sobre tudo: {sugg[0]['pentatonic']}.")
    L.append("Power chords (X5) n\u00e3o t\u00eam ter\u00e7a, ent\u00e3o n\u00e3o definem modo.\n")
    L.append("## Bra\u00e7o do baixo: escala do tom (raiz entre colchetes)\n")
    L.append(_fence(render_fretboard(res["scale"].notes.names(), tone, Bass(), 12,
                                     f"{tone} {mode_label(md)}")))
    L.append("\n## Bra\u00e7o do baixo: notas de cada acorde\n")
    for name in allnames:
        c = parse_chord(name)
        L.append(_fence(render_fretboard(c.notes.names(), c.root_note.name, Bass(), 12, name)))
    minorish = md in ("Aeolian", "Dorian", "Phrygian")
    if transpositions:
        L.append("\n## Transposi\u00e7\u00e3o (para a tessitura de quem for cantar)\n")
        L.append("| Semitons | Tom | " + " | ".join(l for l, _ in sections) + " |")
        L.append("|---|---|" + "---|" * len(sections))
        for st in transpositions:
            fl = prefers_flats(Note(tone).integer + st, minorish)
            nt = (FLAT_NAMES if fl else NOTATION)[(Note(tone).integer + st) % 12]
            L.append(f"| {st:+d} | {nt} | " + " | ".join(
                " ".join(transpose_progression(ch, st, tone, minorish)) for _, ch in sections) + " |")
    return "\n".join(L) + "\n"
