"""A material of ROOT's first geometry package, whose streamer is not its description's order.

The records are ROOT 6.40.04's own, of ``TMaterial("MAT", "m", 12.01, 6, 2.265, 18.8, 49.9)``
filled in colour 3, and of a ``TMixture`` of two elements.
"""

from __future__ import annotations

import struct

import numpy as np
import pytest

from pyrootfile import KNOWN, STREAMS_ITSELF, Buffer

MATERIAL = bytes.fromhex(
    "4000003a000340000012000100010000000000000000034d4154016d"
    "00000000414028f640c000004010f5c3"
    "400000060002000300014196666642" "47999a"
)
MIXTURE = bytes.fromhex(
    "4000006a00014000003c000340000014000100010000000000000000034d4958036d6978"
    "00000001000000000000000000000000" "40000006000200000001" "0000000000000000"
    "00000002" "00000002414000003f800000" "0000000240c000003f800000"
    "000000023f80000040800000"
)  # fmt: skip


def test_a_material_is_read_in_the_order_its_streamer_writes_it() -> None:
    buf = Buffer(MATERIAL)
    found = KNOWN["TMaterial"](None)(buf)
    assert buf.remaining == 0
    assert found["TNamed"] == {"fName": "MAT", "fTitle": "m", "fUniqueID": 0, "fBits": 0}
    assert found["TAttFill"] == {"fFillColor": 3, "fFillStyle": 1}
    numbers = [found[name] for name in ("fNumber", "fA", "fZ", "fDensity")]
    assert numbers == pytest.approx([0, 12.01, 6.0, 2.265], rel=1e-7)  # floats, of doubles
    lengths = [found["fRadLength"], found["fInterLength"]]
    assert lengths == pytest.approx([18.8, 49.9], rel=1e-7)


def test_a_material_older_than_its_fill_ends_at_its_density() -> None:
    body = struct.pack(">H", 2) + MATERIAL[6:44]  # version 2, its name, number and three floats
    buf = Buffer(struct.pack(">I", 0x40000000 | len(body)) + body)
    found = KNOWN["TMaterial"](None)(buf)
    assert list(found) == ["TNamed", "fNumber", "fA", "fZ", "fDensity"] and buf.remaining == 0
    assert found["fZ"] == 6.0


def test_a_mixture_is_its_material_and_three_arrays_that_say_their_own_length() -> None:
    buf = Buffer(MIXTURE)
    found = KNOWN["TMixture"](None)(buf)
    assert buf.remaining == 0 and found["TMaterial"]["TNamed"]["fName"] == "MIX"
    assert found["fNmixt"] == 2
    read = {name: found[name].tolist() for name in ("fAmixt", "fZmixt", "fWmixt")}
    assert read == {"fAmixt": [12.0, 1.0], "fZmixt": [6.0, 1.0], "fWmixt": [1.0, 4.0]}
    assert found["fAmixt"].dtype == np.float32


def test_both_are_read_so_even_where_the_file_describes_them() -> None:
    assert {"TMaterial", "TMixture"} <= STREAMS_ITSELF
