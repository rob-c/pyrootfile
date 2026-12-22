"""Tests for pyrootfile container, compression, buffer, streamers, and schema tools."""

from __future__ import annotations

import pathlib
from typing import Any

import pytest

import pyrootfile
from pyrootfile import (
    CODES,
    INFOS,
    Buffer,
    FormatError,
    algorithm,
    checksum,
    compress,
    decompress,
    harvested,
    open_file,
    parse_cxx,
    parse_type,
    read_infos,
    read_rules,
    spelled,
    use_error_types,
)
from pyrootfile.buffer import gather
from pyrootfile.winfo import RULES
from pyrootfile.winfo_drawn import DRAWN_INFOS
from pyrootfile.winfo_geometry import GEOMETRY_INFOS
from pyrootfile.winfo_values import VALUE_INFOS

DATA = pathlib.Path(__file__).parent / "data"
FIXTURE = DATA / "graphs.root"

#: A foam ROOT 6.40.04 wrote from the ``foam_donor.C`` beside it.
FOAM = pathlib.Path(__file__).parent / "data" / "foam-6.40.root"

#: Two binning schemes ROOT 6.40.04, configured with ``unfold``, wrote from ``unfold_donor.C``.
UNFOLD = pathlib.Path(__file__).parent / "data" / "unfold-6.40.root"

#: A ``TF2`` and a ``TF3`` ROOT 6.40.04 wrote from ``functions_donor.C``.
FUNCTIONS = pathlib.Path(__file__).parent / "data" / "functions-6.40.root"

#: A cubic and a quintic spline ROOT 6.40.04 wrote from ``splines_donor.C``.
SPLINES = pathlib.Path(__file__).parent / "data" / "splines-6.40.root"

#: A tree and its four friends, which ROOT 6.40.04 wrote from ``friends_donor.C``.
FRIENDS = pathlib.Path(__file__).parent / "data" / "friends-6.40.root"

#: A ``TVectorD`` of three elements ROOT 6.40.04 wrote under the name ``v``.
VECTOR = pathlib.Path(__file__).parent / "data" / "vector-6.40.root"


def test_open_real_root_file_reads_keys_payloads_and_streamers() -> None:
    with open_file(FIXTURE) as root_file:
        assert root_file.version > 0
        assert root_file.keys() == ["tg", "tge", "tgae"]
        assert root_file.classnames()["tg"] == "TGraph"
        payload = root_file.raw("tg")
        assert len(payload) > 0
        streamers = root_file.streamers()
        assert "TGraph" in streamers
        layouts = root_file.layouts()
        assert "TGraph" in layouts


def test_compression_roundtrip_for_zlib_lzma_and_lz4() -> None:
    sample = b"CERN ROOT binary payload " * 64
    for algo in ("zlib", "lzma", "lz4"):
        packed = compress(sample, algo, 1)
        assert decompress(packed, len(sample)) == sample
        assert algorithm(packed) == algo
        assert CODES[algo] > 0
    assert spelled(101) == ("zlib", 1)


def test_cxx_parser_buffer_checksum_and_schema_registry() -> None:
    parsed = parse_cxx("std::vector<double>")
    assert parsed is not None
    spelled_type = parse_type("std::map<std::string, int>")
    assert spelled_type.name == "map"
    assert "TH1F" in INFOS
    layout = harvested("TAttLine")
    assert layout is not None
    assert layout.name == "TAttLine"
    assert checksum("TAttLine", INFOS["TAttLine"][2]) == INFOS["TAttLine"][0]

    buf = Buffer(b"\x00\x00\x00\x2a\x02hi")
    assert buf.i32() == 42
    assert buf.string() == "hi"


def test_invalid_file_and_error_type_seam(tmp_path: pathlib.Path) -> None:
    bad = tmp_path / "not_root.bin"
    bad.write_bytes(b"HTML" * 30)
    with pytest.raises(FormatError):
        open_file(bad)

    class _HostFormatError(ValueError):
        pass

    use_error_types(format_error_type=_HostFormatError)
    try:
        with pytest.raises(_HostFormatError):
            open_file(bad)
    finally:
        use_error_types(format_error_type=FormatError)
    assert pyrootfile.MAGIC == b"root"


def test_foam_layouts_are_the_ones_root_wrote_in_the_donor_file() -> None:
    """The element class, the room and the counter ROOT describes each member with are what a
    file written from ``INFOS`` repeats: ROOT stops reading a class at the first element it
    cannot build, which a ``vector`` member called anything but a ``TStreamerSTL`` is."""
    with open_file(FOAM) as root_file:
        layouts = root_file.layouts()
    for name in ("TFoam", "TFoamCell", "TFoamMaxwt"):
        assert layouts[name] == [INFOS[name]]
        assert checksum(name, INFOS[name][2]) == INFOS[name][0]
    described = {element[1]: element for element in INFOS["TFoam"][2]}
    assert described["fCellsAct"][0] == "TStreamerSTL"
    assert (described["fCellsAct"][3], described["fCellsAct"][9]) == (500, (1, 4))
    assert described["fCells"][9] == (2, "fNCells", "TFoam")
    assert described["fPrimAcu"][9] == (2, "fNoAct", "TFoam")


def test_vector_layout_is_the_one_root_wrote_in_the_donor_file() -> None:
    """``TVectorT<double>`` streams itself by hand and writes its class buffer, so a writer
    needs the layout ROOT describes it with: its rows, their lower bound and a counted array."""
    with open_file(VECTOR) as root_file:
        assert root_file.classnames()["v"] == "TVectorT<double>"
        assert root_file.layouts()["TVectorT<double>"] == [INFOS["TVectorT<double>"]]
    name = "TVectorT<double>"
    assert checksum(name, INFOS[name][2]) == INFOS[name][0]
    assert INFOS[name][2][-1][9] == (4, "fNrows", name)


def test_the_layout_of_a_tree_s_friend_is_the_one_root_wrote_in_the_donor_file() -> None:
    """A tree says it holds a list, not of what: the friends in it are described by this."""
    with open_file(FRIENDS) as root_file:
        assert root_file.layouts()["TFriendElement"] == [INFOS["TFriendElement"]]
    assert checksum("TFriendElement", INFOS["TFriendElement"][2]) == INFOS["TFriendElement"][0]


def test_binning_scheme_layouts_are_the_ones_root_wrote_in_the_donor_file() -> None:
    """Every node of a scheme points to its neighbours as well as to what it holds, and the
    class a document describes adds nothing to it but its name."""
    with open_file(UNFOLD) as root_file:
        layouts = root_file.layouts()
    for name in ("TUnfoldBinning", "TUnfoldBinningXML"):
        assert layouts[name] == [INFOS[name]]
        assert checksum(name, INFOS[name][2]) == INFOS[name][0]


def test_the_layouts_of_functions_of_more_variables_are_the_ones_root_wrote() -> None:
    with open_file(FUNCTIONS) as root_file:
        layouts = root_file.layouts()
    for name in ("TF2", "TF3"):
        assert layouts[name] == [INFOS[name]]
        assert checksum(name, INFOS[name][2]) == INFOS[name][0]


def test_the_layouts_of_splines_and_their_knots_are_the_ones_root_wrote() -> None:
    """A spline's knots follow one another in it, as many as its base class counts."""
    with open_file(SPLINES) as root_file:
        layouts = root_file.layouts()
    for name in ("TSpline", "TSpline3", "TSpline5", "TSplinePoly", "TSplinePoly3", "TSplinePoly5"):
        assert layouts[name] == [INFOS[name]]
        assert checksum(name, INFOS[name][2]) == INFOS[name][0]


@pytest.mark.parametrize(
    ("donor", "table", "fewest"),
    [
        ("drawn-6.40.root", {**DRAWN_INFOS, **GEOMETRY_INFOS}, 29),
        ("geometry-6.40.root", GEOMETRY_INFOS, 50),
        ("optical-6.40.root", GEOMETRY_INFOS, 20),
        ("isotope-6.40.root", GEOMETRY_INFOS, 5),
        ("values-6.40.root", VALUE_INFOS, 18),
    ],
)
def test_the_drawing_and_geometry_layouts_are_the_ones_root_wrote(
    donor: str, table: dict[str, Any], fewest: int
) -> None:
    """Each donor was written by ROOT 6.40.04, and describes what it holds as the tables do."""
    with open_file(DATA / donor) as root_file:
        layouts = root_file.layouts()
    held = [name for name in table if name in layouts]
    assert len(held) >= fewest
    for name in held:
        assert layouts[name] == [table[name]] == [INFOS[name]]
def test_runs_end_to_end_are_taken_as_the_one_stretch_they_are() -> None:
    assert gather(b"..abcdef..", [2, 4, 4, 5], [2, 0, 1, 3]) == b"abcdef"


def test_runs_with_gaps_are_taken_from_their_own_stretch_of_the_basket() -> None:
    data = bytes(range(200))
    assert gather(data, [10, 20, 190], [3, 1, 5]) == data[10:13] + data[20:21] + data[190:195]


def test_runs_out_of_order_or_overlapping_are_taken_one_after_another() -> None:
    assert gather(b"abcdef", [3, 0, 1], [2, 2, 2]) == b"deabbc"
    assert gather(b"abcdef", [3, 0], [0, 0]) == b""


def test_a_file_s_rules_for_reading_older_classes_are_its_own_text_and_most_files_have_none():
    with open_file(FOAM) as root_file:
        rules = read_rules(root_file._source)
        described = read_infos(root_file._source)
    assert rules is not None and len(rules) == 1
    assert rules[0].startswith('type=read sourceClass="TFoam" targetClass="TFoam" version="[1]"')
    assert "TFoam" in dict(described) and all(isinstance(one, tuple) for one in described)
    with open_file(FIXTURE) as root_file:
        assert read_rules(root_file._source) is None


def test_the_rule_written_for_a_foam_is_the_one_root_writes():
    with open_file(FOAM) as root_file:
        assert tuple(read_rules(root_file._source) or ()) == RULES["TFoam"]


def test_a_histogram_stack_keeps_its_list_and_axis_histogram_separate() -> None:
    checksum, version, members = INFOS["THStack"]
    assert (checksum, version) == (0x725E8515, 2)
    assert [member[1] for member in members] == [
        "TNamed", "fHists", "fHistogram", "fMaximum", "fMinimum"
    ]


def _counted(body: bytes) -> bytes:
    """A record with the byte count ROOT puts in front of it."""
    return (0x40000000 | len(body)).to_bytes(4, "big") + body


def test_a_collection_read_says_its_name_and_the_class_of_each_thing_it_held() -> None:
    """A ``TObjArray`` laid out as ROOT does: an object, an empty slot, and another object
    whose class is a reference to where the first one named it."""
    plain = b"\x00\x01" + bytes(8)
    head = b"\x00\x03" + plain + b"\x05slots" + (3).to_bytes(4, "big") + bytes(4)
    first = _counted(b"\xff\xff\xff\xffTObject\0" + plain)
    named = len(head) + 4 + 2  # past the byte count, and the two a reference is offset by
    again = _counted((0x80000000 | named).to_bytes(4, "big") + plain)
    held = Buffer(head + first + bytes(4) + again).objarray(
        {"TObject": lambda inner: inner.take(10)}
    )
    assert (held.name, held.classes) == ("slots", ["TObject", "", "TObject"])
    assert held == [plain, None, plain]
