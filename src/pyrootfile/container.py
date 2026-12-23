"""Standalone classic ROOT binary container reader (zero external transport dependencies).

Reads ROOT 32-bit and 64-bit file headers, ``TKey`` records, nested ``TDirectory`` trees,
compressed payloads (ZLIB, LZMA, LZ4, ZSTD), and ``TStreamerInfo`` schema blocks from any
local path or seekable binary stream.
"""

from __future__ import annotations

import datetime
import pathlib
import struct
from typing import IO, Any

from . import errors as _errors
from .buffer import Buffer, as_datetime
from .compression import decompress

__all__ = [
    "MAGIC",
    "Directory",
    "Key",
    "LocalSource",
    "ROOTFile",
    "open_file",
    "read_keys",
]

#: Magic four-byte prefix of every classic ROOT binary file.
MAGIC = b"root"


class LocalSource:
    """Seekable byte source over a local file path or open binary handle."""

    __slots__ = ("handle", "name", "owned", "info")

    def __init__(self, handle: IO[bytes], name: str, owned: bool = True) -> None:
        self.handle = handle
        self.name = name
        self.owned = owned
        self.info: tuple[int, int] = (0, 0)

    def read(self, offset: int, size: int) -> bytes:
        """Read exactly ``size`` bytes starting at ``offset``."""
        self.handle.seek(offset)
        data = self.handle.read(size)
        if len(data) < size:
            raise _errors.format_error(
                f"{self.name} ends at {offset + len(data)}, where {size} bytes were expected "
                f"from {offset}: the file is truncated"
            )
        return data

    def close(self) -> None:
        """Close the underlying handle when owned by this source."""
        if self.owned:
            self.handle.close()

    def __del__(self) -> None:
        """Close an owned file handle if the caller dropped this source without closing it."""
        handle = getattr(self, "handle", None)
        if getattr(self, "owned", False) and handle is not None:
            handle.close()


class Key:
    """The ``TKey`` header in front of every record in a ROOT file."""

    __slots__ = (
        "nbytes",
        "version",
        "objlen",
        "datime",
        "keylen",
        "cycle",
        "seek_key",
        "seek_pdir",
        "classname",
        "name",
        "title",
    )

    def __init__(self, buf: Buffer) -> None:
        self.nbytes = buf.i32()
        self.version = buf.u16()
        self.objlen = buf.i32()
        self.datime = buf.u32()
        self.keylen = buf.i16()
        self.cycle = buf.i16()
        big = self.version > 1000
        self.seek_key = buf.i64() if big else buf.i32()
        self.seek_pdir = buf.i64() if big else buf.i32()
        self.classname = buf.string()
        self.name = buf.string()
        self.title = buf.string()

    def __repr__(self) -> str:
        return f"<Key {self.name!r};{self.cycle} of class {self.classname}>"

    @property
    def time(self) -> datetime.datetime:
        """Timestamp when this record was written."""
        return as_datetime(self.datime)

    @property
    def compressed(self) -> bool:
        """Whether the record's payload is compressed."""
        return self.objlen != self.nbytes - self.keylen

    def payload(self, source: Any) -> bytes:
        """Decompressed payload bytes for this record."""
        raw = source.read(self.seek_key + self.keylen, self.nbytes - self.keylen)
        return decompress(raw, self.objlen) if self.compressed else raw

    def buffer(self, source: Any) -> Buffer:
        """Decompressed payload wrapped in a :class:`Buffer` with ROOT's key offset."""
        return Buffer(self.payload(source), self.keylen)


def read_keys(source: Any, seek: int, nbytes: int) -> list[Key]:
    """Read a directory's ``TKey`` list at ``seek``."""
    buf = Buffer(source.read(seek, nbytes))
    Key(buf)
    return [Key(buf) for _ in range(buf.i32())]


def _directory_record(source: Any, seek: int, empty: bool = False) -> dict[str, int]:
    """Parse the fixed header of a ``TDirectory`` / ``TDirectoryFile``."""
    buf = Buffer(source.read(seek, 42))
    version = buf.u16()
    buf.u32()
    buf.u32()
    nbytes_keys, _nbytes_name = buf.i32(), buf.i32()
    big = version > 1000
    buf.i64() if big else buf.i32()
    buf.i64() if big else buf.i32()
    seek_keys = buf.i64() if big else buf.i32()
    if empty and seek_keys == 0 and nbytes_keys == 0:
        return {}
    if seek_keys <= 0 or nbytes_keys <= 0:
        raise _errors.format_error("a directory in this file has no key list to read")
    return {"seek_keys": seek_keys, "nbytes_keys": nbytes_keys}


class Directory:
    """A directory of named ``TKey`` records inside a ROOT file."""

    __slots__ = ("_source", "_keys", "path")

    def __init__(self, source: Any, keys: list[Key], path: str = "") -> None:
        self._source = source
        self._keys = keys
        self.path = path

    def keys(self) -> list[str]:
        """Unique key names in file order (newest cycle wins)."""
        seen: dict[str, None] = {}
        for key in self._keys:
            seen[key.name] = None
        return list(seen)

    def classnames(self) -> dict[str, str]:
        """Mapping from key name to ROOT class name (newest cycle)."""
        out: dict[str, str] = {}
        cycles: dict[str, int] = {}
        for key in self._keys:
            if key.name not in cycles or key.cycle > cycles[key.name]:
                cycles[key.name] = key.cycle
                out[key.name] = key.classname
        return out

    def key(self, name: str) -> Key:
        """Look up ``name`` (or ``"name;cycle"``) and return its :class:`Key`."""
        wanted, _, cycle = name.partition(";")
        found: Key | None = None
        for entry in self._keys:
            if entry.name != wanted:
                continue
            if cycle:
                if str(entry.cycle) == cycle:
                    return entry
            elif found is None or entry.cycle > found.cycle:
                found = entry
        if found is None:
            raise KeyError(f"{name!r} is not in {self.path or '/'}")
        return found

    def raw(self, name: str) -> bytes:
        """Decompressed payload bytes for key ``name``."""
        return self.key(name).payload(self._source)

    def directory(self, name: str) -> Directory:
        """Open a nested ``TDirectory`` / ``TDirectoryFile`` key."""
        entry = self.key(name)
        if entry.classname not in ("TDirectory", "TDirectoryFile"):
            raise TypeError(f"{name!r} is a {entry.classname}, not a directory")
        record = _directory_record(self._source, entry.seek_key + entry.keylen, empty=True)
        sub_keys = (
            read_keys(self._source, record["seek_keys"], record["nbytes_keys"]) if record else []
        )
        prefix = f"{self.path}/{entry.name}" if self.path else entry.name
        return Directory(self._source, sub_keys, prefix)


class ROOTFile(Directory):
    """An open classic ROOT binary container."""

    __slots__ = ("version", "compression", "begin", "end", "_closed")

    def __init__(self, source: Any) -> None:
        header = source.read(0, 100)
        if not header.startswith(MAGIC):
            raise _errors.format_error(
                f"{source.name} does not start with {MAGIC!r}: it is not a ROOT file"
            )
        version, begin = struct.unpack_from(">ii", header, 4)
        wide = version >= 1000000
        form = ">qqiiiBiqi" if wide else ">iiiiiBiii"
        (end, _free, _nfree_bytes, _nfree, nbytes_name, _units, compression, info, ninfo) = (
            struct.unpack_from(form, header, 12)
        )
        self.version = version % 1000000
        self.compression = compression
        self.begin = begin
        self.end = end
        source.info = (info, ninfo)
        record = _directory_record(source, begin + nbytes_name)
        super().__init__(source, read_keys(source, record["seek_keys"], record["nbytes_keys"]))
        self._closed = False

    def streamers(self) -> dict[str, dict[str, Any]]:
        """Read the file's ``TStreamerInfo`` member descriptions."""
        from .streamers import read_streamers

        return read_streamers(self._source)

    def layouts(self) -> dict[str, list[Any]]:
        """Read the file's versioned ``TStreamerInfo`` layouts."""
        from .streamers import read_layouts

        return read_layouts(self._source)

    def close(self) -> None:
        """Close the underlying byte source."""
        if not self._closed:
            self._source.close()
            self._closed = True

    def __enter__(self) -> ROOTFile:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


def open_file(target: str | pathlib.Path | IO[bytes]) -> ROOTFile:
    """Open a local ``.root`` file path or seekable binary stream."""
    if isinstance(target, (str, pathlib.Path)):
        path = pathlib.Path(target)
        handle = path.open("rb")
        try:
            return ROOTFile(LocalSource(handle, str(path), owned=True))
        except BaseException:
            handle.close()
            raise
    return ROOTFile(LocalSource(target, str(getattr(target, "name", "<stream>")), owned=False))
