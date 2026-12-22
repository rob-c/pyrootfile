"""References and what they point at: read as ``TRef::Streamer`` and ``TObject::Streamer`` write
them, each index of a process read by a name of its own.

A process's index means something only in the file it was written in, so whatever copies the
bytes to another file has to find every one: a buffer of its own says where each was read.
"""

from __future__ import annotations

import struct
from collections.abc import Callable
from typing import Any

from pyrootfile import KNOWN, STREAMS_ITSELF, Buffer
from pyrootfile.buffer import IS_REFERENCED


class Noting(Buffer):
    """A buffer that keeps where each index of a process is, and what it was told it reads."""

    def __init__(self, data: bytes) -> None:
        super().__init__(data, 0)
        self.places: list[int] = []
        self.told: list[str] = []

    def process(self) -> int:
        self.places.append(self.pos)
        return super().process()

    def noted(self, what: str, read: Callable[[Any], Any]) -> Any:
        self.told.append(what)
        return super().noted(what, read)


def _tobject(unique: int, bits: int) -> bytes:
    return struct.pack(">HII", 1, unique, bits)


def test_a_reference_is_read_as_it_streams_itself_even_where_a_file_describes_it() -> None:
    """Its description names its ``TObject`` base alone; the process after it is by hand."""
    assert "TRef" in STREAMS_ITSELF
    buf = Noting(_tobject(7, 0x100) + struct.pack(">H", 2))
    assert KNOWN["TRef"](None)(buf) == {"TObject": {"fUniqueID": 7, "fBits": 0x100}, "fPID": 2}
    assert buf.places == [10]


def test_an_object_a_reference_may_name_says_which_process_numbered_it() -> None:
    buf = Noting(_tobject(3, IS_REFERENCED) + struct.pack(">H", 1) + _tobject(4, 0))
    assert buf.referenced() == (3, IS_REFERENCED, 1)
    assert buf.referenced() == (4, 0, None)
    assert buf.places == [10]


def test_an_array_of_references_names_one_process_for_them_all() -> None:
    body = _tobject(0, 0) + b"\x04refs" + struct.pack(">iiH2I", 2, 0, 3, 8, 9)
    buf = Noting(struct.pack(">IH", 0x40000000 | (len(body) + 2), 1) + body)
    read = KNOWN["TRefArray"](None)(buf)
    assert (read["fName"], read["fPID"], read["fUIDs"]) == ("refs", 3, [8, 9])
    assert buf.places == [6 + 10 + 5 + 8]


def test_what_a_buffer_is_told_it_reads_changes_nothing_it_reads() -> None:
    plain, noting = Buffer(b"\x00\x07", 0), Noting(b"\x00\x07")
    assert plain.noted("TH1", Buffer.u16) == noting.noted("TH1", Buffer.u16) == 7
    assert noting.told == ["TH1"]
