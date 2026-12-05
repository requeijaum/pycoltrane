"""pycoltrane command-line interface.

Mirrors the original Coltrane CLI verbs. Arguments accept three styles,
interchangeably:

    key:value            (original Coltrane style)
    --key value          (GNU style)
    --key=value          (GNU style, joined)

Global flags:
    --no-color / --plain   never emit ANSI color (also: NO_COLOR env var)
    --color                force color even when piped
Color is auto-disabled when stdout is not a terminal.

Examples:
    coltrane find chord by notes notes:C-E-G
    coltrane show chord --chord CM7 --representation guitar
    coltrane show chord chord:CM7 rep:piano --no-color
    coltrane show scale scale:major tone:C representation:piano
    coltrane find scale by notes notes:C-D-E-F-G-A-B
    coltrane find scale by chords chords:CM7-Dm7
    coltrane show progression progression:Pop tone:C
    coltrane chords scale:major tone:C
    coltrane analyze chords:Em7-Am7-F#m7 [tone:E mode:Aeolian]
    coltrane solo chords:Dm-Bb-F6-C9-G tone:D mode:Aeolian
    coltrane transpose chords:Bm-Em-D-A semitones:-2 [tone:B] [minor:1]
    coltrane sheet title:Milicia sections:"Verso=Em7-Am7;Final=E5-D5" [out:folha.md]
"""
from __future__ import annotations

import os
import sys
from typing import Dict, List

from . import (
    Chord, ChordNotFoundError, Guitar, Bass, Ukulele, Piano, Note, NoteSet,
    Scale, Progression, render_guitar_chord, having_chords, having_notes,
    scales_having_all_notes,
)


# aliases so --rep / --instrument / chord_representation all map to one key
_KEY_ALIASES = {
    "rep": "representation",
    "instrument": "representation",
    "chord_representation": "representation",
}


def _norm_key(k):
    k = k.strip().lower().replace("-", "_")
    return _KEY_ALIASES.get(k, k)


def _parse_args(tokens):
    """Parse CLI args into (verb_words, kv, flags).

    Accepts three arg styles interchangeably:
        key:value            (original Coltrane style)
        --key value          (GNU style)
        --key=value          (GNU style, joined)
    A bare ``--flag`` (no following value) becomes flags[flag] = True.
    """
    kv, flags, words = {}, {}, []
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t.startswith("--"):
            body = t[2:]
            if "=" in body:
                k, v = body.split("=", 1)
                kv[_norm_key(k)] = v
            elif i + 1 < len(tokens) and not tokens[i + 1].startswith("--") \
                    and ":" not in tokens[i + 1]:
                kv[_norm_key(body)] = tokens[i + 1]
                i += 1
            else:
                flags[_norm_key(body)] = True
        elif ":" in t:
            k, v = t.split(":", 1)
            kv[_norm_key(k)] = v
        else:
            words.append(t)
        i += 1
    return words, kv, flags


def _instrument(name):
    return {"guitar": Guitar, "bass": Bass, "ukulele": Ukulele,
            "ukelele": Ukulele}.get((name or "guitar").lower(), Guitar)


def _split_list(s):
    return [x for x in s.replace(",", "-").split("-") if x]


# --------------------------------------------------------------------------- #
# command handlers
# --------------------------------------------------------------------------- #
def cmd_find_chord_by_notes(kv):
    notes = NoteSet([Note(n) for n in _split_list(kv["notes"])])
    try:
        chord = Chord(notes=notes)
        print(f"{chord.name}:  {' '.join(chord.notes.names())}")
    except ChordNotFoundError:
        print("No chord found for those notes.")


def cmd_show_chord(kv, use_color=True):
    chord = Chord(name=kv["chord"])
    rep = kv.get("representation")
    print(f"{chord.name}:  {' '.join(chord.notes.names())}\n")
    if rep and rep.lower() == "piano":
        print(Piano.render(chord.notes, use_color=use_color))
    else:
        inst = _instrument(rep)()
        for v in inst.find_chords(chord, limit=int(kv.get("limit", 4))):
            print(render_guitar_chord(v, use_color=use_color))
            print()


def cmd_find_scale_by_notes(kv):
    notes = NoteSet([Note(n) for n in _split_list(kv["notes"])])
    scales = scales_having_all_notes(notes)
    if not scales:
        print("No matching scales.")
    for s in scales:
        print(f"{s.pretty_name():<28} {' '.join(s.notes.names())}")


def cmd_find_scale_by_chords(kv):
    chords = _split_list(kv["chords"])
    scales = having_chords(*chords)
    if not scales:
        print("No matching scales.")
    for s in scales:
        print(f"{s.pretty_name():<28} {' '.join(s.notes.names())}")


def cmd_show_scale(kv, use_color=True):
    scale = Scale.fetch(kv.get("scale", "major"), kv.get("tone", "C"))
    rep = kv.get("representation")
    print(f"{scale.pretty_name()}:  {' '.join(scale.notes.names())}\n")
    if rep and rep.lower() == "piano":
        print(Piano.render(scale.notes, use_color=use_color))


def cmd_chords(kv):
    scale = Scale.fetch(kv.get("scale", "major"), kv.get("tone", "C"))
    n = kv.get("size")
    chords = scale.tertians(int(n)) if n else scale.triads()
    print(f"Chords in {scale.pretty_name()}:")
    for c in chords:
        print(f"  {c.name:<8} {' '.join(c.notes.names())}")


def cmd_notes(kv):
    scale = Scale.fetch(kv.get("scale", "major"), kv.get("tone", "C"))
    print(" ".join(scale.notes.names()))


def cmd_show_progression(kv):
    name = kv.get("progression", "Pop")
    tone = kv.get("tone", "C")
    prog = Progression.notable(name, tone)
    print(f"{name} in {tone}:")
    for c in prog.chords:
        print(f"  {c.name:<8} {' '.join(c.notes.names())}")


def cmd_find_progressions(kv):
    chords = _split_list(kv["chords"])
    progs = Progression.find(*chords)
    if not progs:
        print("No progressions found.")
    for p in progs:
        print(f"  {p.scale.pretty_name():<24} {p.notation or p}")


USAGE = __doc__


def _tone_mode(kv):
    mode = kv.get("mode")
    if mode:
        mode = mode.capitalize()
        mode = {"Major": "Ionian", "Minor": "Aeolian"}.get(mode, mode)
    return kv.get("tone"), (mode if kv.get("tone") else None)


def cmd_analyze(kv):
    from .analysis import analyze, mode_label
    names = _split_list(kv["chords"])
    tone, mode = _tone_mode(kv)
    r = analyze(names, tone, mode)
    print(f"Key: {r['tonic']} {mode_label(r['mode'])}   ({' '.join(r['scale'].notes.names())})")
    for row in r["rows"]:
        note = "" if row["diatonic"] else f"  [outside key; borrowed from {row.get('borrowed') or '?'}]"
        print(f"  {row['name']:<10} {row['roman']:<10} {' '.join(row['notes'])}{note}")
    if r["alternatives"]:
        print("Alternatives:")
        for _, t, m, _, _i, out in r["alternatives"][:3]:
            print(f"  {t} {mode_label(m)}: outside = {', '.join(c.name for c in out) or 'none'}")


def cmd_solo(kv):
    from .analysis import analyze, solo_suggestions
    tone, mode = _tone_mode(kv)
    r = analyze(_split_list(kv["chords"]), tone, mode)
    for s in solo_suggestions(r):
        extra = "; ".join(x for x in (s["why"], s["changed"]) if x)
        print(f"  {s['chord']:<10} {s['roman']:<10} {s['scale']:<22} {extra}")
    print(f"Safe pentatonic: {solo_suggestions(r)[0]['pentatonic']}")


def cmd_transpose(kv):
    from .analysis import transpose_progression
    names = _split_list(kv["chords"])
    print(" ".join(transpose_progression(
        names, int(kv.get("semitones", 0)), kv.get("tone"), bool(kv.get("minor")))))


def cmd_sheet(kv):
    from .analysis import sheet_markdown
    sections = []
    for part in kv["sections"].split(";"):
        label, _, chs = part.partition("=")
        sections.append((label.strip(), _split_list(chs)))
    tone, mode = _tone_mode(kv)
    md = sheet_markdown(kv.get("title", "Song"), sections, tone, mode)
    if kv.get("out"):
        open(kv["out"], "w", encoding="utf-8").write(md)
        print(f"wrote {kv['out']}")
    else:
        print(md)


def _resolve_color(flags):
    """Decide whether to emit ANSI color.

    Off when --no-color / --plain is passed, when NO_COLOR env is set, or
    when stdout is not a TTY (e.g. piped/redirected). --color forces it on.
    """
    if flags.get("color"):
        return True
    if flags.get("no_color") or flags.get("plain"):
        return False
    if os.environ.get("NO_COLOR") is not None:
        return False
    return sys.stdout.isatty()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(USAGE)
        return 0

    words, kv, flags = _parse_args(argv)
    use_color = _resolve_color(flags)
    verb = " ".join(words).lower()

    try:
        if verb in ("find chord by notes", "find chord"):
            cmd_find_chord_by_notes(kv)
        elif verb in ("show chord", "chord"):
            cmd_show_chord(kv, use_color=use_color)
        elif verb in ("find scale by notes",):
            cmd_find_scale_by_notes(kv)
        elif verb in ("find scale by chords",):
            cmd_find_scale_by_chords(kv)
        elif verb in ("show scale", "scale"):
            cmd_show_scale(kv, use_color=use_color)
        elif verb in ("chords", "get chords from scale"):
            cmd_chords(kv)
        elif verb in ("notes", "get notes"):
            cmd_notes(kv)
        elif verb in ("show progression", "progression"):
            cmd_show_progression(kv)
        elif verb in ("find progressions from chords", "find progressions"):
            cmd_find_progressions(kv)
        elif verb == "analyze":
            cmd_analyze(kv)
        elif verb == "solo":
            cmd_solo(kv)
        elif verb == "transpose":
            cmd_transpose(kv)
        elif verb == "sheet":
            cmd_sheet(kv)
        else:
            print(f"Unknown command: {verb!r}\n")
            print(USAGE)
            return 1
    except KeyError as e:
        print(f"Missing argument: {e}")
        return 1
    except ChordNotFoundError as e:
        print(f"Chord not found: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
