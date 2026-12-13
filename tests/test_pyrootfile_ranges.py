"""Whether a member's element says that its comment holds a packing range."""

from __future__ import annotations

import struct

import pytest

from pyrootfile.buffer import Buffer
from pyrootfile.streamers import HAS_RANGE, read_element


def _record(version: int, body: bytes) -> bytes:
    return struct.pack(">IH", 0x40000000 | (len(body) + 2), version) + body


def _element(version: int, bits: int) -> bytes:
    """``Double32_t d; //[0,10,16]``, its element of a version of its class and with those bits."""
    named = _record(1, struct.pack(">HII", 1, 0, bits) + b"\x01d\x09[0,10,16]")
    sizes = struct.pack(">i", 0) if version == 1 else bytes(20)
    body = named + struct.pack(">iiii", 9, 8, 0, 0) + sizes + b"\x0aDouble32_t"
    return _record(2, _record(version, body))


@pytest.mark.parametrize(("version", "bits", "ranged"), [
    (4, HAS_RANGE, True), (4, 0, False), (3, 0, True), (1, 0, True),
])  # fmt: skip
def test_a_range_is_asked_of_the_bit_from_the_version_that_has_it(
    version: int, bits: int, ranged: bool
) -> None:
    member = read_element(Buffer(_element(version, bits)))
    assert (member.name, member.title, member.stype) == ("d", "[0,10,16]", 9)
    assert (member.typename, member.ranged) == ("Double32_t", ranged)
