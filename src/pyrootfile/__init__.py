"""Pure-Python classic CERN ROOT binary container, compression codec and streamer-info toolkit.

Reads ROOT binary file headers, ``TKey`` records, nested ``TDirectory`` trees, compressed blocks
(ZLIB, LZMA, LZ4, ZSTD), big-endian object streams, C++ typenames, and ``TStreamerInfo`` layouts
with NumPy as the only hard dependency (no CERN ROOT or XRootD required for local files).
"""

from __future__ import annotations

from . import rntuple
from .buffer import (
    BYTE_COUNT_MASK,
    CLASS_MASK,
    IS_REFERENCED,
    MAP_OFFSET,
    NEW_CLASS_TAG,
    Buffer,
    as_datetime,
    gather,
    numbers,
)
from .compression import CODES, LEVELS, algorithm, compress, decompress, spelled
from .container import MAGIC, Directory, Key, LocalSource, ROOTFile, open_file, read_keys
from .cxx import SEQUENCES, Complex, Mapping, Pair, Prim, Seq, Str, py_name
from .cxx import parse as parse_cxx
from .errors import (
    FormatError,
    ROOTFileError,
    UnsupportedFeatureError,
    use_error_types,
)
from .jagged import Jagged, concatenate, convert_with, scattered, take
from .known import KNOWN, STREAMS_ITSELF
from .rootarrays import ARRAYS
from .streamers import (
    Described,
    Member,
    read_infos,
    read_layouts,
    read_rules,
    read_streamers,
    reconcile,
)
from .wclasses import Layout, checksum, harvested
from .wdeclared import STL_KINDS, parse_type
from .winfo import INFOS, RULES, UNSTREAMED, WRITER, Element

__all__ = [
    "ARRAYS",
    "BYTE_COUNT_MASK",
    "CLASS_MASK",
    "CODES",
    "INFOS",
    "IS_REFERENCED",
    "KNOWN",
    "LEVELS",
    "MAGIC",
    "MAP_OFFSET",
    "NEW_CLASS_TAG",
    "RULES",
    "SEQUENCES",
    "STL_KINDS",
    "STREAMS_ITSELF",
    "UNSTREAMED",
    "WRITER",
    "Buffer",
    "Complex",
    "Described",
    "Directory",
    "Element",
    "FormatError",
    "Jagged",
    "Key",
    "Layout",
    "LocalSource",
    "Mapping",
    "Member",
    "Pair",
    "Prim",
    "ROOTFile",
    "ROOTFileError",
    "Seq",
    "Str",
    "UnsupportedFeatureError",
    "algorithm",
    "as_datetime",
    "checksum",
    "compress",
    "decompress",
    "gather",
    "harvested",
    "numbers",
    "open_file",
    "parse_cxx",
    "parse_type",
    "py_name",
    "read_infos",
    "read_keys",
    "read_layouts",
    "read_rules",
    "read_streamers",
    "concatenate",
    "convert_with",
    "reconcile",
    "rntuple",
    "scattered",
    "take",
    "spelled",
    "use_error_types",
]
