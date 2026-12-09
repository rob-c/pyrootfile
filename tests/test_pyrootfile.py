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

FIXTURE = pathlib.Path(__file__).parent / "data" / "graphs.root"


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
