import pytest

from pycoltrane import (
    Chord, ChordNotFoundError, Note, NoteSet, Interval, Scale,
    Guitar, Piano, Progression, DiatonicScale, having_chords,
    scales_having_all_notes,
)


# --- notes / intervals ---------------------------------------------------- #
def test_note_basic():
    assert Note("C").integer == 0
    assert Note("C#").integer == 1
    assert Note("Db").integer == 1
    assert Note("B").integer == 11
    assert Note("Cb").integer == 11


def test_note_addition_spelling():
    assert (Note("C") + Interval(semitones=4, letter_distance=3)).name == "E"
    assert (Note("C") + Interval(semitones=7, letter_distance=5)).name == "G"


def test_interval_full_name():
    assert Interval(Note("C"), Note("E")).full_name == "Major Third"
    assert Interval(Note("C"), Note("G")).full_name == "Perfect Fifth"


# --- chords --------------------------------------------------------------- #
def test_chord_from_notes_major():
    c = Chord(notes=NoteSet([Note("C"), Note("E"), Note("G")]))
    assert c.name == "CM"


def test_chord_from_name_notes():
    assert Chord(name="CM7").notes.names() == ["C", "E", "G", "B"]
    assert Chord(name="Cm").notes.integers() == [0, 3, 7]


def test_chord_minor7():
    c = Chord(name="Dm7")
    assert c.notes.integers() == [2, 5, 9, 0]


def test_dim_chord():
    c = Chord(notes=NoteSet([Note("C"), Note("D#"), Note("F#")]))
    assert c.name == "Cdim"


def test_unknown_chord_raises():
    with pytest.raises(ChordNotFoundError):
        Chord(notes=NoteSet([Note("C"), Note("C#")]))


# --- scales --------------------------------------------------------------- #
def test_major_scale_notes():
    assert Scale.major("C").notes.names() == ["C", "D", "E", "F", "G", "A", "B"]


def test_major_scale_g():
    assert Scale.major("G").notes.names() == ["G", "A", "B", "C", "D", "E", "F#"]


def test_minor_scale():
    assert Scale.minor("A").notes.names() == ["A", "B", "C", "D", "E", "F", "G"]


def test_classic_scale():
    s = Scale.classic("Pentatonic Major", "C")
    assert s.notes.integers() == [0, 2, 4, 7, 9]


def test_greek_mode_dorian():
    assert Scale.greek_mode("Dorian", "D").notes.names() == \
        ["D", "E", "F", "G", "A", "B", "C"]


def test_scale_triads():
    triads = Scale.major("C").triads()
    names = [c.name for c in triads]
    assert "CM" in names and "Dm" in names and "GM" in names


def test_find_scale_by_notes():
    notes = NoteSet([Note(n) for n in ["C", "D", "E", "F", "G", "A", "B"]])
    scales = scales_having_all_notes(notes)
    assert any(s.name == "Major" and s.tone.integer == 0 for s in scales)


def test_having_chords():
    scales = having_chords("CM7", "Dm7")
    assert len(scales) >= 1


# --- progressions --------------------------------------------------------- #
def test_notable_pop():
    prog = Progression.notable("Pop", "C")
    assert [c.name for c in prog.chords] == ["CM", "GM", "Am", "FM"]


def test_notable_fifties():
    prog = Progression.notable("Fifties", "C")
    assert [c.root_note.name for c in prog.chords] == ["C", "A", "F", "G"]


# --- representations ------------------------------------------------------ #
def test_guitar_find_chords():
    voicings = Guitar().find_chords("CM", limit=4)
    assert len(voicings) >= 1
    # every returned voicing should contain all chord tones
    for v in voicings:
        assert v.completeness() >= 1.0


def test_render_guitar_no_error():
    v = Guitar().find_chords("CM", limit=1)[0]
    out = render_guitar_chord_safe(v)
    assert "\u2022" in out or "\u2502" in out


def render_guitar_chord_safe(v):
    from pycoltrane import render_guitar_chord
    return render_guitar_chord(v, use_color=False)


def test_piano_render():
    out = Piano.render(Chord(name="CM").notes, use_color=False)
    assert isinstance(out, str) and "\u2502" in out


# --- regression: extended sus chords must be internally consistent -------- #
@pytest.mark.parametrize("name", [
    "C9", "C11", "C13", "CM13", "Cm11",
    "C13sus4", "CM13sus2", "C11sus2", "C9sus4",
])
def test_extended_chord_roundtrips(name):
    """A chord built from a name must be renameable from its own notes
    (regression for the sus/extended pitch-class dedup bug)."""
    c = Chord(name=name)
    # rebuilding from the notes must not raise ChordNotFoundError
    back = Chord(notes=c.notes)
    assert back.notes == c.notes


def test_extended_chord_tone_counts():
    assert Chord(name="C13").notes.size() == 7
    assert Chord(name="C9").notes.size() == 5


def test_scale_spelling_hard_keys():
    for tone in ["F#", "C#", "Gb", "Db"]:
        letters = sorted(n[0] for n in Scale.major(tone).notes.names())
        assert letters == list("ABCDEFG")


# --- CLI argument parsing ------------------------------------------------- #
def test_cli_parse_all_styles():
    from pycoltrane.cli import _parse_args
    words, kv, flags = _parse_args(
        ["show", "chord", "chord:CM7", "--rep", "guitar",
         "--limit=2", "--no-color"])
    assert words == ["show", "chord"]
    assert kv["chord"] == "CM7"
    assert kv["representation"] == "guitar"   # --rep alias
    assert kv["limit"] == "2"
    assert flags["no_color"] is True


def test_cli_no_color_output(capsys):
    from pycoltrane.cli import main
    main(["show", "chord", "chord:CM7", "rep:guitar", "limit:1", "--no-color"])
    out = capsys.readouterr().out
    assert "\033" not in out


def test_cli_color_forced(capsys):
    from pycoltrane.cli import main
    main(["show", "chord", "chord:CM7", "rep:guitar", "limit:1", "--color"])
    out = capsys.readouterr().out
    assert "\033" in out


def test_cli_gnu_style_equivalent(capsys):
    from pycoltrane.cli import main
    main(["find", "chord", "by", "notes", "--notes", "C-E-G"])
    assert "CM" in capsys.readouterr().out
