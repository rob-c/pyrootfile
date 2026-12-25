"""RNTuple page-level storage: pages, allocators, page pools, clusters and cluster pools.

ROOT's internal page-level layer (``ROOT::Internal``) sits directly on top of the on-disk
page lists and column buffers: ``RPage``, ``RPageAllocatorHeap``, ``RPagePool``, ``RCluster``,
``RClusterPool``, ``RPageSource`` and ``RPageSourceFile``, plus the raw sealed-page readers
``sealed_page`` and ``every_sealed_page``.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from typing import Any

__all__ = [
    "REntryRange",
    "RPage",
    "RPageAllocator",
    "RPageAllocatorHeap",
    "RPageRef",
    "RPagePool",
    "RSealedPage",
    "ROnDiskPage",
    "ROnDiskPageMap",
    "ROnDiskPageMapHeap",
    "RCluster",
    "RClusterPool",
    "RColumn",
    "RPageSource",
    "RPageSourceFile",
    "sealed_page",
    "every_sealed_page",
]


class REntryRange:
    """A half-open entry range ``[fFirstEntry, fFirstEntry + fNEntries)``."""

    __slots__ = ("fFirstEntry", "fNEntries")

    def __init__(self, first: Any = 0, count: Any = 0) -> None:
        self.fFirstEntry = int(first)
        self.fNEntries = int(count)

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, REntryRange)
            and self.fFirstEntry == other.fFirstEntry
            and self.fNEntries == other.fNEntries
        )

    def __repr__(self) -> str:
        return f"<REntryRange [{self.fFirstEntry}, +{self.fNEntries})>"


class RPage:
    """One in-memory page of column elements, with its global and cluster-local element window."""

    class RClusterInfo:
        """Which cluster a page belongs to and where that cluster's elements start globally."""

        __slots__ = ("_id", "_offset")

        def __init__(self, cluster_id: Any = 0, index_offset: Any = 0) -> None:
            self._id = int(cluster_id)
            self._offset = int(index_offset)

        def GetId(self) -> int:
            return self._id

        def GetIndexOffset(self) -> int:
            return self._offset

    def __init__(
        self,
        buffer: Any = None,
        allocator: Any = None,
        element_size: Any = 0,
        max_elements: Any = 0,
    ) -> None:
        self._buffer = buffer
        self._allocator = allocator
        self._element_size = int(element_size)
        self._max_elements = int(max_elements)
        self._n_elements = 0
        self._range_first = 0
        self._cluster_info = RPage.RClusterInfo()

    def IsNull(self) -> bool:
        return self._buffer is None

    def GetBuffer(self) -> Any:
        return self._buffer

    def GetAllocator(self) -> Any:
        return self._allocator

    def GetElementSize(self) -> int:
        return self._element_size

    def GetMaxElements(self) -> int:
        return self._max_elements

    def GetNElements(self) -> int:
        return self._n_elements

    def GetNBytes(self) -> int:
        return self._n_elements * self._element_size

    def GrowUnchecked(self, n_elements: Any) -> None:
        self._n_elements += int(n_elements)

    def Reset(self, range_first: Any = 0) -> None:
        self._n_elements = 0
        self._range_first = int(range_first)

    def SetWindow(self, range_first: Any, cluster_info: Any) -> None:
        self._range_first = int(range_first)
        self._cluster_info = cluster_info

    def GetClusterInfo(self) -> RPage.RClusterInfo:
        return self._cluster_info

    def GetClusterId(self) -> int:
        return self._cluster_info.GetId()

    def GetGlobalRangeFirst(self) -> int:
        return self._range_first

    def GetGlobalRangeLast(self) -> int:
        return self._range_first + self._n_elements - 1

    def GetLocalRangeFirst(self) -> int:
        return self._range_first - self._cluster_info.GetIndexOffset()

    def GetLocalRangeLast(self) -> int:
        return self.GetLocalRangeFirst() + self._n_elements - 1

    def Contains(self, index: Any) -> bool:
        """Whether ``index`` falls in this page, said either from the column's start or from its
        own cluster's.

        ROOT has both overloads. ``Contains(RNTupleLocalIndex)`` asks the cluster by identity
        first - a page of one cluster never holds an element of another - and then compares
        against the page's window counted from where its cluster starts; the C++ spelling of the
        second number is ``GetIndexInCluster()``.
        """
        if self._n_elements <= 0:
            return False
        if hasattr(index, "GetClusterId") and hasattr(index, "GetIndexInCluster"):
            if int(index.GetClusterId()) != self._cluster_info.GetId():
                return False
            local = int(index.GetIndexInCluster())
            return self.GetLocalRangeFirst() <= local <= self.GetLocalRangeLast()
        at = int(index)
        return self._range_first <= at <= self.GetGlobalRangeLast()


class RPageAllocator:
    """Base page allocator."""

    def NewPage(self, element_size: Any, max_elements: Any) -> RPage:
        raise NotImplementedError

    def DeletePage(self, page: RPage) -> None:
        pass


class RPageAllocatorHeap(RPageAllocator):
    """Heap-backed page allocator using a mutable ``bytearray`` per page."""

    def NewPage(self, element_size: Any, max_elements: Any) -> RPage:
        size, count = int(element_size), int(max_elements)
        return RPage(bytearray(size * count), self, size, count)


class _PoolEntry:
    """One cached page inside an :class:`RPagePool` and its active reference count."""

    __slots__ = ("page", "key", "refs")

    def __init__(self, page: RPage, key: Any, refs: int) -> None:
        self.page = page
        self.key = key
        self.refs = refs


class RPageRef:
    """RAII reference to a page held in an :class:`RPagePool`."""

    def __init__(
        self,
        page: RPage | None = None,
        pool: RPagePool | None = None,
        entry: _PoolEntry | None = None,
    ) -> None:
        self._page = RPage() if page is None else page
        self._pool = pool
        self._entry = entry
        self._released = False

    def Get(self) -> RPage:
        return self._page

    def Release(self) -> None:
        if self._released:
            return
        self._released = True
        if self._pool is not None and self._entry is not None:
            self._pool._release(self._entry)

    def _destruct(self) -> None:
        """``RPageRef``'s destructor: the reference goes out of scope and gives its page back.

        ROOT's ``RPageRef`` releases the page it holds in ``~RPageRef``, and the collector of a
        translated ``.cxx`` reaching a scope's end calls ``_destruct`` - the name every C++
        destructor is spelled by here - so this is where an ``RPageRef`` a test declares as a
        local is released. ``Release`` is idempotent, so a reference a caller released by hand
        and then let go of releases one reference and not two, and ``ntuple_pages.cxx``'s
        ``auto pageRef = pool.GetPage(...)`` frees its page at the end of its test body.
        """
        self.Release()

    def __enter__(self) -> RPageRef:
        return self

    def __exit__(self, *args: object) -> None:
        self.Release()

    def __del__(self) -> None:
        self.Release()


class RPagePool:
    """Reference-counted cache of unpacked column pages keyed by column and type."""

    class RKey:
        """``RPagePool::RKey``: physical column id and C++ in-memory ``type_index``."""

        __slots__ = ("fColumnId", "fInMemoryType")

        def __init__(self, column_id: Any = 0, in_memory_type: Any = None) -> None:
            self.fColumnId = int(column_id)
            self.fInMemoryType = in_memory_type

        def __eq__(self, other: object) -> bool:
            return (
                isinstance(other, RPagePool.RKey)
                and self.fColumnId == other.fColumnId
                and self.fInMemoryType == other.fInMemoryType
            )

        def __hash__(self) -> int:
            return hash((self.fColumnId, self.fInMemoryType))

    def __init__(self, page_source: Any = None) -> None:
        self._source = page_source
        self._entries: list[_PoolEntry] = []

    def _find(self, key: Any, index: Any) -> _PoolEntry | None:
        for entry in self._entries:
            if entry.key == key and entry.page.Contains(index):
                return entry
        return None

    def RegisterPage(self, page: RPage, key: Any) -> RPageRef:
        existing = self._find(key, page.GetGlobalRangeFirst())
        if existing is not None:
            existing.refs += 1
            return RPageRef(existing.page, self, existing)
        entry = _PoolEntry(page, key, 1)
        self._entries.append(entry)
        return RPageRef(page, self, entry)

    def PreloadPage(self, page: RPage, key: Any) -> None:
        if self._find(key, page.GetGlobalRangeFirst()) is None:
            self._entries.append(_PoolEntry(page, key, 0))

    def GetPage(self, key: Any, index: Any) -> RPageRef:
        entry = self._find(key, index)
        if entry is None:
            return RPageRef(RPage())
        entry.refs += 1
        return RPageRef(entry.page, self, entry)

    def _release(self, entry: _PoolEntry) -> None:
        entry.refs = max(0, entry.refs - 1)
        if entry.refs == 0 and entry in self._entries:
            pinned = (
                self._source is not None
                and hasattr(self._source, "IsClusterPinned")
                and self._source.IsClusterPinned(entry.page.GetClusterId())
            )
            if not pinned:
                self._entries.remove(entry)

    def Evict(self, cluster_id: Any) -> None:
        target = int(cluster_id)
        self._entries = [
            entry
            for entry in self._entries
            if not (entry.page.GetClusterId() == target and entry.refs == 0)
        ]


class RSealedPage:
    """A page's on-disk bytes (packed, optionally compressed and checksummed)."""

    kNBytesPageChecksum = 8

    def __init__(
        self,
        buffer: Any = None,
        buffer_size: Any = 0,
        n_elements: Any = 0,
        has_checksum: bool = False,
    ) -> None:
        self._buffer = buffer
        self._buffer_size = int(buffer_size)
        self._n_elements = int(n_elements)
        self._has_checksum = bool(has_checksum)

    def GetBuffer(self) -> Any:
        return self._buffer

    def SetBuffer(self, buffer: Any) -> None:
        self._buffer = buffer
        if buffer is not None and hasattr(buffer, "__len__"):
            self._buffer_size = len(buffer)

    def GetBufferSize(self) -> int:
        return self._buffer_size

    def SetBufferSize(self, buffer_size: Any) -> None:
        self._buffer_size = int(buffer_size)

    def GetDataSize(self) -> int:
        if self._has_checksum and self._buffer_size >= self.kNBytesPageChecksum:
            return self._buffer_size - self.kNBytesPageChecksum
        return self._buffer_size

    def GetNElements(self) -> int:
        return self._n_elements

    def SetNElements(self, n_elements: Any) -> None:
        self._n_elements = int(n_elements)

    def GetHasChecksum(self) -> bool:
        return self._has_checksum

    def SetHasChecksum(self, flag: Any) -> None:
        self._has_checksum = bool(flag)


class ROnDiskPage:
    """Location and byte length of one sealed page loaded into cluster memory."""

    class Key:
        __slots__ = ("fColumnId", "fPageNo")

        def __init__(self, column_id: Any = 0, page_no: Any = 0) -> None:
            self.fColumnId = int(column_id)
            self.fPageNo = int(page_no)

        def __eq__(self, other: object) -> bool:
            return (
                isinstance(other, ROnDiskPage.Key)
                and self.fColumnId == other.fColumnId
                and self.fPageNo == other.fPageNo
            )

        def __hash__(self) -> int:
            return hash((self.fColumnId, self.fPageNo))

    __slots__ = ("_address", "_size")

    def __init__(self, address: Any = None, size: Any = 0) -> None:
        self._address = address
        self._size = int(size)

    def GetAddress(self) -> Any:
        return self._address

    def GetSize(self) -> int:
        return self._size


class ROnDiskPageMap:
    """Map of ``ROnDiskPage.Key`` to :class:`ROnDiskPage` for one loaded cluster chunk."""

    def __init__(self) -> None:
        self._pages: dict[ROnDiskPage.Key, ROnDiskPage] = {}

    def Register(self, key: ROnDiskPage.Key, page: ROnDiskPage) -> None:
        self._pages[key] = page

    def GetOnDiskPage(self, key: ROnDiskPage.Key) -> ROnDiskPage | None:
        return self._pages.get(key)

    def GetNOnDiskPages(self) -> int:
        return len(self._pages)


class ROnDiskPageMapHeap(ROnDiskPageMap):
    """An :class:`ROnDiskPageMap` that owns its backing heap allocation."""

    def __init__(self, memory: Any = None) -> None:
        super().__init__()
        self._memory = memory


class RCluster:
    """On-disk pages and available columns for one RNTuple cluster."""

    ColumnSet_t = set

    class RKey:
        __slots__ = ("fClusterId", "fPhysicalColumnSet")

        def __init__(self, cluster_id: Any = 0, columns: Iterable[Any] | None = None) -> None:
            self.fClusterId = int(cluster_id)
            self.fPhysicalColumnSet: set[int] = (
                set() if columns is None else {int(c) for c in columns}
            )

    def __init__(self, cluster_id: Any = 0) -> None:
        self._id = int(cluster_id)
        self._pages: dict[ROnDiskPage.Key, ROnDiskPage] = {}
        self._maps: list[ROnDiskPageMap] = []
        self._columns: set[int] = set()

    def GetId(self) -> int:
        return self._id

    def Adopt(self, other: Any) -> None:
        if isinstance(other, RCluster):
            self._pages.update(other._pages)
            self._maps.extend(other._maps)
            self._columns.update(other._columns)
        elif isinstance(other, ROnDiskPageMap):
            self._maps.append(other)
            self._pages.update(other._pages)

    def SetColumnAvailable(self, column_id: Any) -> None:
        self._columns.add(int(column_id))

    def ContainsColumn(self, column_id: Any) -> bool:
        return int(column_id) in self._columns

    def GetOnDiskPage(self, key: ROnDiskPage.Key) -> ROnDiskPage | None:
        return self._pages.get(key)

    def GetNOnDiskPages(self) -> int:
        return len(self._pages)


class _DescriptorGuard:
    """Descriptor guard returned by ``GetSharedDescriptorGuard`` / ``GetExclDescriptorGuard``."""

    def __init__(self, source: RPageSource) -> None:
        self._source = source

    def MoveIn(self, descriptor: Any) -> None:
        self._source._descriptor = descriptor

    def __getattr__(self, name: str) -> Any:
        return getattr(self._source._descriptor, name)


class RClusterPool:
    """Cluster prefetching pool over an :class:`RPageSource`."""

    def __init__(self, page_source: RPageSource, cluster_bunch_size: Any = 1) -> None:
        self._source = page_source
        self._bunch = max(1, int(cluster_bunch_size))
        self._clusters: dict[int, RCluster] = {}

    def _valid_clusters(self, start_id: int) -> list[int]:
        desc = self._source._descriptor
        if desc is None:
            return [start_id]
        entry_range = self._source.GetEntryRange()
        lo = entry_range.fFirstEntry if entry_range is not None else 0
        hi = lo + entry_range.fNEntries if entry_range is not None else None
        ids: list[int] = []
        cur = start_id
        limit = 2 * self._bunch
        while len(ids) < limit:
            ids.append(cur)
            nxt = desc.FindNextClusterId(cur) if hasattr(desc, "FindNextClusterId") else None
            if nxt is None or int(nxt) < 0 or int(nxt) == cur:
                break
            nxt_id = int(nxt)
            if hi is not None and hasattr(desc, "GetClusterDescriptor"):
                cdesc = desc.GetClusterDescriptor(nxt_id)
                first = int(cdesc.GetFirstEntryIndex())
                count = int(cdesc.GetNEntries())
                if first >= hi or first + count <= lo:
                    break
            cur = nxt_id
        return ids

    def GetCluster(self, cluster_id: Any, columns: Iterable[Any]) -> RCluster:
        cid = int(cluster_id)
        wanted = {int(c) for c in columns}
        existing = self._clusters.get(cid)
        if existing is not None and wanted.issubset(existing._columns):
            return existing
        window = self._valid_clusters(cid)
        keys: list[RCluster.RKey] = []
        for target in window:
            held = self._clusters.get(target)
            missing = wanted if held is None else wanted - held._columns
            if missing:
                keys.append(RCluster.RKey(target, missing))
        if keys:
            loaded = self._source.LoadClusters(keys)
            for cluster in loaded:
                prev = self._clusters.get(cluster.GetId())
                if prev is None:
                    self._clusters[cluster.GetId()] = cluster
                else:
                    prev.Adopt(cluster)
        return self._clusters[cid]

    def WaitForInFlightClusters(self) -> None:
        pass


class _ColumnCreator:
    """``RColumn::Create<T>(columnType, colIndex, repIndex)``."""

    def __getitem__(self, kind: Any) -> _ColumnCreator:
        return self

    def __call__(self, column_type: Any, col_index: Any = 0, rep_index: Any = 0) -> RColumn:
        return RColumn(int(column_type), int(col_index), int(rep_index))


class RColumn:
    """Handle to a single physical column connected to an :class:`RPageSource`."""

    Create = _ColumnCreator()

    def __init__(self, column_type: int, col_index: int = 0, rep_index: int = 0) -> None:
        self._type = column_type
        self._index = col_index
        self._rep = rep_index
        self._field_id: int | None = None
        self._source: Any = None

    def ConnectPageSource(self, field_id: Any, source: Any) -> None:
        self._field_id = int(field_id)
        self._source = source


class RPageSource:
    """Base page source holding descriptor, entry range and cluster pins."""

    def __init__(self, ntuple_name: Any = "", options: Any = None) -> None:
        self._name = str(ntuple_name)
        self._options = options
        self._descriptor: Any = None
        self._entry_range: REntryRange | None = None
        self._pinned: set[int] = set()

    def SetEntryRange(self, entry_range: Any) -> None:
        if isinstance(entry_range, REntryRange):
            self._entry_range = entry_range
        elif isinstance(entry_range, (tuple, list)) and len(entry_range) == 2:
            self._entry_range = REntryRange(entry_range[0], entry_range[1])
        else:
            self._entry_range = REntryRange(
                getattr(entry_range, "fFirstEntry", 0),
                getattr(entry_range, "fNEntries", 0),
            )

    def GetEntryRange(self) -> REntryRange | None:
        return self._entry_range

    def PinCluster(self, cluster_id: Any) -> None:
        self._pinned.add(int(cluster_id))

    def UnpinCluster(self, cluster_id: Any) -> None:
        self._pinned.discard(int(cluster_id))

    def IsClusterPinned(self, cluster_id: Any) -> bool:
        return int(cluster_id) in self._pinned

    def GetExclDescriptorGuard(self) -> _DescriptorGuard:
        return _DescriptorGuard(self)

    def GetSharedDescriptorGuard(self) -> _DescriptorGuard:
        return _DescriptorGuard(self)

    def Attach(self) -> None:
        pass

    def LoadClusters(self, cluster_keys: Any) -> list[RCluster]:
        return []


class RPageSourceFile(RPageSource):
    """File-backed :class:`RPageSource` loading on-disk RNTuple pages by cluster and column."""

    def __init__(self, ntuple_name: Any, path: Any, options: Any = None) -> None:
        super().__init__(ntuple_name, options)
        self._path = str(path)
        self._ntuple: Any = None

    def Attach(self) -> None:
        from . import open as _open_rntuple

        self._ntuple = _open_rntuple(self._path, self._name)

    def LoadClusters(self, cluster_keys: Any) -> list[RCluster]:
        if self._ntuple is None:
            self.Attach()
        store = self._ntuple._store
        all_clusters = _all_clusters(store)
        result: list[RCluster] = []
        for key in cluster_keys:
            cid = int(key.fClusterId)
            cluster = RCluster(cid)
            disk = all_clusters[cid]
            for col_id in sorted(key.fPhysicalColumnSet):
                pages = disk.columns[col_id]
                for page_no in range(len(pages.offsets)):
                    raw = store._ahead.page(col_id, pages, page_no)
                    buf = bytearray(raw)
                    pmap = ROnDiskPageMapHeap(buf)
                    pmap.Register(ROnDiskPage.Key(col_id, page_no), ROnDiskPage(buf, len(buf)))
                    cluster.Adopt(pmap)
                cluster.SetColumnAvailable(col_id)
            result.append(cluster)
        return result


def _all_clusters(store: Any) -> list[Any]:
    out: list[Any] = []
    for index in range(len(store.groups)):
        out.extend(store.clusters(index))
    return out


def sealed_page(ntuple: Any, column_id: int, local_index: Any) -> tuple[bytes, int, bool]:
    """Read one raw sealed page as ``(bytes, count, checksummed)``."""
    store = ntuple._store
    cid = int(local_index.GetClusterId())
    getter = local_index.GetIndexInCluster
    at = int(getter())
    cluster = _all_clusters(store)[cid]
    pages = cluster.columns[int(column_id)]
    for page_no in range(len(pages.offsets)):
        start = int(pages.starts[page_no])
        count = int(pages.counts[page_no])
        if start <= at < start + count:
            raw = bytes(store._ahead.page(int(column_id), pages, page_no))
            return raw, count, bool(pages.checked[page_no])
    raise IndexError(f"column {column_id} in cluster {cid} has no page holding index {at}")


def every_sealed_page(ntuple: Any, cluster_id: int) -> Iterator[tuple[int, bytes, bool]]:
    """Yield ``(column_id, raw_bytes, checksummed)`` for every stored page in ``cluster_id``."""
    store = ntuple._store
    cluster = _all_clusters(store)[int(cluster_id)]
    for col_id, pages in enumerate(cluster.columns):
        if pages.suppressed:
            continue
        for page_no in range(len(pages.offsets)):
            raw = bytes(store._ahead.page(col_id, pages, page_no))
            yield col_id, raw, bool(pages.checked[page_no])
