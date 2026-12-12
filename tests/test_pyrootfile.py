"""Tests for pyrootfile container, compression, buffer, streamers, and schema tools."""

from __future__ import annotations

import pathlib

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
    spelled,
    use_error_types,
)
from pyrootfile.buffer import gather

FIXTURE = pathlib.Path(__file__).parent / "data" / "graphs.root"

#: A foam ROOT 6.40.04 wrote from the ``foam_donor.C`` beside it.
FOAM = pathlib.Path(__file__).parent / "data" / "foam-6.40.root"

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


def test_runs_end_to_end_are_taken_as_the_one_stretch_they_are() -> None:
    assert gather(b"..abcdef..", [2, 4, 4, 5], [2, 0, 1, 3]) == b"abcdef"


def test_runs_with_gaps_are_taken_from_their_own_stretch_of_the_basket() -> None:
    data = bytes(range(200))
    assert gather(data, [10, 20, 190], [3, 1, 5]) == data[10:13] + data[20:21] + data[190:195]


def test_runs_out_of_order_or_overlapping_are_taken_one_after_another() -> None:
    assert gather(b"abcdef", [3, 0, 1], [2, 2, 2]) == b"deabbc"
    assert gather(b"abcdef", [3, 0], [0, 0]) == b""
