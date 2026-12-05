"""Chord-quality trie (ported from Coltrane's Qualities module) plus the two
suspended variants that Coltrane derives at load time."""
from __future__ import annotations

import copy

# The canonical quality trie: keys are full interval names, leaves carry 'name'.
QUALITIES = {
    "Perfect Unison": {
        # power chord (root + fifth, no third)
        "Perfect Fifth": {"name": "5"},
        "Minor Third": {
            "Diminished Fifth": {
                "name": "dim",
                "Diminished Seventh": {
                    "name": "dim7",
                    "Minor Ninth": {"name": "dim9"},
                    "Major Ninth": {"name": "dim(b9)"},
                },
                "Minor Seventh": {
                    "name": "m7b5",
                    "Minor Ninth": {
                        "name": "m7b5b9",
                        "Perfect Eleventh": {
                            "name": "m7b5b11",
                            "Major Thirteenth": {"name": "m7b5b13"},
                        },
                    },
                    "Major Ninth": {"name": "m7b5(9)"},
                },
            },
            "Perfect Fifth": {
                "name": "m",
                "Major Sixth": {"name": "m6"},
                "Minor Seventh": {
                    "name": "m7",
                    "Minor Ninth": {
                        "name": "m9",
                        "Perfect Eleventh": {"name": "m11"},
                    },
                },
                "Major Seventh": {
                    "name": "m(M7)",
                    "Major Ninth": {
                        "name": "m(M9)",
                        "Perfect Eleventh": {
                            "name": "m(M11)",
                            "Major Thirteenth": {"name": "m(M13)"},
                        },
                    },
                },
            },
        },
        "Major Third": {
            "Perfect Fifth": {
                "name": "M",
                "Major Sixth": {
                    "name": "M6",
                    "Major Ninth": {
                        "name": "6/9",
                        "Perfect Eleventh": {"name": "6/9(add11)"},
                    },
                },
                "Minor Seventh": {
                    "name": "7",
                    "Major Ninth": {
                        "name": "9",
                        "Perfect Eleventh": {
                            "name": "11",
                            "Major Thirteenth": {"name": "13"},
                        },
                    },
                },
                "Major Seventh": {
                    "name": "M7",
                    "Major Ninth": {
                        "name": "M9",
                        "Perfect Eleventh": {
                            "name": "M11",
                            "Major Thirteenth": {"name": "M13"},
                        },
                    },
                },
            },
            "Augmented Fifth": {
                "name": "+",
                "Minor Seventh": {
                    "name": "+7",
                    "Major Ninth": {
                        "name": "+9",
                        "Perfect Eleventh": {
                            "name": "+11",
                            "Major Thirteenth": {"name": "+13"},
                        },
                    },
                },
                "Major Seventh": {
                    "name": "+M7",
                    "Major Ninth": {
                        "name": "+M9",
                        "Perfect Eleventh": {
                            "name": "+M11",
                            "Major Thirteenth": {"name": "+M13"},
                        },
                    },
                },
            },
        },
    }
}


def _clone_values(trie, from_keys, to_keys, suffix):
    """Replicate Coltrane's Hash#clone_values: copy a branch under new keys,
    appending `suffix` to every leaf name."""
    branch_a = trie
    for k in from_keys:
        branch_a = branch_a[k]
    # ensure destination branch exists
    node = trie
    for k in to_keys[:-1]:
        node = node.setdefault(k, {})
    branch_b = node.setdefault(to_keys[-1], {})

    def rec(a, b):
        for key, val in a.items():
            if isinstance(val, dict):
                rec(val, b.setdefault(key, {}))
            else:
                b[key] = f"{val}{suffix}"

    rec(branch_a, branch_b)


def build_chord_trie():
    trie = copy.deepcopy(QUALITIES)
    _clone_values(trie,
                  ["Perfect Unison", "Major Third"],
                  ["Perfect Unison", "Major Second"], "sus2")
    _clone_values(trie,
                  ["Perfect Unison", "Major Third"],
                  ["Perfect Unison", "Perfect Fourth"], "sus4")
    return trie


CHORD_TRIE = build_chord_trie()


def _flatten(trie, path, out):
    name = trie.get("name")
    if name:
        out[name] = list(path)
    for key, val in trie.items():
        if key == "name":
            continue
        _flatten(val, path + [key], out)


def names_to_intervals():
    """Return {quality_name: [interval_full_name, ...]} for every quality."""
    out = {}
    _flatten(CHORD_TRIE["Perfect Unison"], ["Perfect Unison"], out)
    return out


NAMES = names_to_intervals()
