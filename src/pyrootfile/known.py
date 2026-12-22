"""Classes a file holds without describing, read by the layout ROOT declares.

A file normally carries the streamer information of every class written into
it, and this reader goes by that. A few files do not: the recordings ROOT's
GUI tutorials replay hold a ``TRecorder`` and no description of it. Its
layout is short, fixed and public - ``TRecorder.h`` declares, for version 2,
a ``TObject`` base and a ``TString fFilename``, its state being transient -
so it is read by that declaration, and only at the version it was made for.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from . import errors as _errors
from .buffer import Buffer

__all__ = [
    "KNOWN",
    "STREAMS_ITSELF",
    "read_material",
    "read_mixture",
    "read_recorder",
    "read_tobject",
    "read_tprocessid",
    "read_tref",
    "read_trefarray",
]

#: ``TObject::kHasUUID``: the reference names its process by UUID rather than by number.
HAS_UUID = 1 << 5


def read_recorder(_described: Any) -> Callable[[Buffer], dict[str, Any]]:
    """How a ``TRecorder`` reads: its ``TObject``, then the file its events went to."""

    def read(buf: Buffer) -> dict[str, Any]:
        version, end = buf.header()
        if version != 2:
            raise _errors.unsupported_error(
                f"this TRecorder is version {version}, and without the file's description "
                f"of it only the version 2 that TRecorder.h declares is known"
            )
        unique, bits = buf.tobject()
        row = {"TObject": {"fUniqueID": unique, "fBits": bits}, "fFilename": buf.string()}
        buf.resume(end)
        return row

    return read


def read_tobject(_described: Any) -> Callable[[Buffer], dict[str, Any]]:
    """How a bare ``TObject`` reads, which ROOT writes no description of: ``TObject::Streamer``,
    no byte count, and for one a ``TRef`` may point at, which ``ProcessID`` record numbered it."""

    def read(buf: Buffer) -> dict[str, Any]:
        unique, bits, process = buf.referenced()
        found: dict[str, Any] = {"fUniqueID": unique, "fBits": bits}
        if process is not None:
            found["pidf"] = process
        return found

    return read


def read_tprocessid(_described: Any) -> Callable[[Buffer], dict[str, Any]]:
    """How a ``TProcessID`` reads when its file does not describe it: a ``TNamed`` - the
    record's name, ``ProcessID0`` and on, and the process's UUID as its title."""

    def read(buf: Buffer) -> dict[str, Any]:
        _version, end = buf.header()
        name, title = buf.named()
        buf.resume(end)
        return {"TNamed": {"fName": name, "fTitle": title}}

    return read


def read_tref(_described: Any) -> Callable[[Buffer], dict[str, Any]]:
    """How a ``TRef`` reads: a ``TObject`` whose identifier is the referenced object's.

    ``TRef::Streamer`` writes its ``TObject`` with no byte count and then the
    process the object belongs to - its number, or for ``kHasUUID`` its UUID
    as a string. The object itself is whichever one in the same file carries
    that identifier; resolving it is left to whoever holds both.
    """

    def read(buf: Buffer) -> dict[str, Any]:
        unique, bits = buf.tobject()
        process = buf.string() if bits & HAS_UUID else buf.process()
        return {"TObject": {"fUniqueID": unique, "fBits": bits}, "fPID": process}

    return read


def read_trefarray(_described: Any) -> Callable[[Buffer], dict[str, Any]]:
    """How a ``TRefArray`` reads: its ``TObject`` and name, how many slots and the lower bound,
    the process its objects belong to, and each object's identifier - ``TRefArray::Streamer``."""

    def read(buf: Buffer) -> dict[str, Any]:
        _version, end = buf.header()
        unique, bits = buf.tobject()
        name = buf.string()
        count, lower = buf.i32(), buf.i32()
        process = buf.process()
        uids = [buf.u32() for _ in range(count)]
        buf.resume(end)
        row = {"TObject": {"fUniqueID": unique, "fBits": bits}, "fName": name}
        return {**row, "fLowerBound": lower, "fPID": process, "fUIDs": uids}

    return read


def _material(buf: Buffer) -> dict[str, Any]:
    """``TMaterial::Streamer``: its name, number, ``A``, ``Z`` and density, and - since version
    3, after them, where its description has it before - how it is filled and its lengths."""
    version, end = buf.header()
    _version, named = buf.header()
    unique, bits = buf.tobject()
    row: dict[str, Any] = {"TNamed": {"fName": buf.string(), "fTitle": buf.string(),
                                      "fUniqueID": unique, "fBits": bits}}  # fmt: skip
    buf.resume(named)
    row["fNumber"] = buf.i32()
    row |= {name: buf.f32() for name in ("fA", "fZ", "fDensity")}
    if version > 2:
        _version, filled = buf.header()
        row["TAttFill"] = {"fFillColor": buf.i16(), "fFillStyle": buf.i16()}
        buf.resume(filled)
        row |= {name: buf.f32() for name in ("fRadLength", "fInterLength")}
    buf.resume(end)
    return row


def read_material(_described: Any) -> Callable[[Buffer], dict[str, Any]]:
    """How a ``TMaterial`` of the first geometry package reads, in the order ROOT's own
    streamer writes it, which is not the order of its members."""
    return _material


def read_mixture(_described: Any) -> Callable[[Buffer], dict[str, Any]]:
    """How a ``TMixture`` reads: its ``TMaterial``, how many elements it is of - fewer than
    none where they were given by atoms - and their ``A``, ``Z`` and weights, each an array
    that says how long it is."""

    def read(buf: Buffer) -> dict[str, Any]:
        _version, end = buf.header()
        row = {"TMaterial": _material(buf), "fNmixt": buf.i32()}
        row |= {name: buf.run(buf.i32(), "float32") for name in ("fAmixt", "fZmixt", "fWmixt")}
        buf.resume(end)
        return row

    return read


#: Classes read here even when the file describes them: ``TObject::Streamer`` writes, for an
#: object a ``TRef`` may point at, two bytes its description does not mention,
#: ``TRefArray::Streamer`` writes its identifiers by hand, not as the ``fUIDs[fSize]`` its
#: description says, ``TRef::Streamer`` writes its ``TObject`` bare and then the process, where
#: its description names the base alone, and a material's members have an order of their own.
STREAMS_ITSELF = frozenset({"TObject", "TRef", "TRefArray", "TMaterial", "TMixture"})

#: The classes this module reads, against how each is read.
KNOWN: dict[str, Callable[[Any], Callable[[Buffer], Any]]] = {
    "TMaterial": read_material,
    "TMixture": read_mixture,
    "TRecorder": read_recorder,
    "TObject": read_tobject,
    "TProcessID": read_tprocessid,
    "TRef": read_tref,
    "TRefArray": read_trefarray,
}
