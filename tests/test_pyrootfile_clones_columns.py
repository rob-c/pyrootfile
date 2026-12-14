"""A ``TClonesArray`` written field by field, read a member of every object at a time."""

from __future__ import annotations

import struct
from typing import Any

from pyrootfile.buffer import BYTE_COUNT_MASK, Buffer


def _array(tail: bytes) -> bytes:
    """Two objects of ``Thing``, their members in ``tail``."""
    body = struct.pack(">HHII", 4, 1, 0, 1 << 12) + b"\x03arr" + b"\x07Thing;1"
    body += struct.pack(">ii", 2, 0) + tail
    return struct.pack(">I", len(body) | BYTE_COUNT_MASK) + body


def test_a_member_is_read_for_one_object_after_another_or_for_them_all() -> None:
    """A number stands for each object in turn, which either way of asking reads; a container
    has one record round every object's, which only a reader of them all at once can open."""
    steps = [(name, lambda buf, _row: buf.u8()) for name in ("a", "b")]
    read = Buffer(_array(bytes([1, 2, 3, 4]))).clones({}, lambda _name: steps)
    assert read == [{"a": 1, "b": 3}, {"a": 2, "b": 4}]

    def counted(buf: Buffer, rows: list[Any]) -> None:
        version, _end = buf.header()
        for row in rows:
            row["v"] = [version, *(buf.u8() for _ in range(buf.u32()))]

    held = struct.pack(">H", 10) + struct.pack(">IB", 1, 7) + struct.pack(">IBB", 2, 8, 9)
    record = struct.pack(">I", len(held) | BYTE_COUNT_MASK) + held
    found = Buffer(_array(record)).clones({}, columns=lambda _name: [("v", counted)])
    assert found == [{"v": [10, 7]}, {"v": [10, 8, 9]}]
