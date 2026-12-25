"""Tests for RNTuple page-level storage helpers and preserved ``char`` field spelling."""

from __future__ import annotations

import pathlib

from pyrootfile.rntuple import (
    RCluster,
    RClusterPool,
    REntryRange,
    ROnDiskPage,
    ROnDiskPageMapHeap,
    RPage,
    RPageAllocatorHeap,
    RPagePool,
    RPageSource,
    RPageSourceFile,
    RSealedPage,
    every_sealed_page,
    sealed_page,
)
from pyrootfile.rntuple import (
    open as open_rntuple,
)
from pyrootfile.rntuple.writer import WritableRNTuple

STAFF = pathlib.Path(__file__).parent / "data" / "rntuple" / "ntpl001_staff_rntuple_v1-0-0-0.root"


class _StubDir:
    def __init__(self) -> None:
        self.closed = False
        self._codes = 0
        self._file = self
        self.records: list[tuple[str, str, bytes]] = []

    def _put(
        self,
        classname: str,
        name: str,
        title: str,
        payload: bytes,
        cycle: int,
        listed: bool,
        packed: bool = True,
        extra: bytes = b"",
    ) -> tuple[int, int]:
        self.records.append((classname, name, payload))
        return len(self.records) * 100, len(payload)


def test_char_field_preserves_char_spelling_distinct_from_int8() -> None:
    stub = _StubDir()
    nt = WritableRNTuple(
        stub,  # type: ignore[arg-type]
        "ntpl",
        {"c": "char", "i8": "std::int8_t", "vc": "std::vector<char>"},
        cycle=1,
    )
    types = {
        field.name: field.type
        for field in nt._schema.fields
        if field.name in ("c", "i8", "vc")
    }
    assert types == {"c": "char", "i8": "std::int8_t", "vc": "std::vector<char>"}


def test_page_pool_and_cluster_loading() -> None:
    alloc = RPageAllocatorHeap()
    page = alloc.NewPage(4, 3)
    page.GrowUnchecked(3)
    page.SetWindow(10, RPage.RClusterInfo(1, 10))
    src = RPageSource("ntpl")
    pool = RPagePool(src)
    key = RPagePool.RKey(0, float)
    ref = pool.RegisterPage(page, key)
    assert not ref.Get().IsNull()
    assert ref.Get().GetGlobalRangeFirst() == 10
    assert ref.Get().GetGlobalRangeLast() == 12
    ref.Release()
    assert pool.GetPage(key, 11).Get().IsNull()

    src.SetEntryRange(REntryRange(0, 3))
    assert src.GetEntryRange() == REntryRange(0, 3)

    sealed = RSealedPage(bytearray(12), 12, 1, has_checksum=True)
    assert sealed.GetDataSize() == 4

    cluster = RCluster(0)
    pm = ROnDiskPageMapHeap(bytearray(4))
    pm.Register(ROnDiskPage.Key(0, 0), ROnDiskPage(bytearray(4), 4))
    cluster.Adopt(pm)
    cluster.SetColumnAvailable(0)
    assert cluster.ContainsColumn(0) and cluster.GetNOnDiskPages() == 1

    fsrc = RPageSourceFile("Staff", STAFF)
    fsrc.Attach()
    loaded = fsrc.LoadClusters([RCluster.RKey(0, {0})])
    assert len(loaded) == 1 and loaded[0].GetNOnDiskPages() >= 1
    cpool = RClusterPool(fsrc, 1)
    assert cpool.GetCluster(0, {0}).GetId() == 0

    nt = open_rntuple(STAFF, "Staff")
    pages_seen = list(every_sealed_page(nt, 0))
    assert len(pages_seen) >= 1

    class _Idx:
        """ROOT's ``RNTupleLocalIndex``: a cluster, and an index counted from that cluster's own
        start - the second number ROOT spells ``GetIndexInCluster()``."""

        def GetClusterId(self) -> int:
            return 0

        def GetIndexInCluster(self) -> int:
            return 0

    raw, count, _checked = sealed_page(nt, 0, _Idx())
    assert count > 0 and len(raw) > 0


def test_a_page_reference_releases_its_page_when_a_scope_ends() -> None:
    """A translated C++ local calls ``_destruct``; ROOT's ``~RPageRef`` gives the page back."""
    alloc = RPageAllocatorHeap()
    page = alloc.NewPage(2, 2)
    page.GrowUnchecked(2)
    page.SetWindow(0, RPage.RClusterInfo(1, 2))
    pool = RPagePool(None)
    key = RPagePool.RKey(1, float)
    first = pool.RegisterPage(page, key)
    second = pool.RegisterPage(page, key)
    assert not pool.GetPage(key, 1).Get().IsNull()

    first._destruct()
    assert not pool.GetPage(key, 1).Get().IsNull(), "a page another reference holds stays"

    second._destruct()
    assert pool.GetPage(key, 1).Get().IsNull(), "the last reference out frees the page"
    second._destruct()
    assert pool.GetPage(key, 1).Get().IsNull(), "a destructor runs once, so nothing is freed twice"


def test_a_page_is_found_by_an_element_said_in_its_cluster_s_numbers() -> None:
    """``RPagePool::GetPage(key, RNTupleLocalIndex)``: ROOT's pages are also looked up by the
    cluster an element is in and its place inside that cluster.

    ``ntuple_pages.cxx``'s ``Pages.Pool`` registers a page of 10 elements whose window starts at
    global element 50 in a cluster whose elements start at 40 - so the page holds local elements
    10 to 19 - and then asks for ``RNTupleLocalIndex(0, 15)``, which is another cluster's, and for
    ``RNTupleLocalIndex(2, 15)``, which is the page's own. The wrong cluster, the wrong type and a
    place past the window all answer an empty page, as ROOT's ``RPage::Contains`` does.
    """

    class Local:
        """``ROOT::RNTupleLocalIndex``, as ROOT spells it."""

        __slots__ = ("cluster", "at")

        def __init__(self, cluster: int, at: int) -> None:
            self.cluster, self.at = cluster, at

        def GetClusterId(self) -> int:
            return self.cluster

        def GetIndexInCluster(self) -> int:
            return self.at

    alloc = RPageAllocatorHeap()
    page = alloc.NewPage(1, 10)
    page.GrowUnchecked(10)
    page.SetWindow(50, RPage.RClusterInfo(2, 40))
    pool = RPagePool(None)
    key = RPagePool.RKey(1, "void")
    registered = pool.RegisterPage(page, key)

    assert pool.GetPage(key, Local(2, 15)).Get().IsNull() is False
    assert pool.GetPage(key, Local(2, 10)).Get().GetGlobalRangeFirst() == 50
    assert pool.GetPage(key, Local(0, 15)).Get().IsNull(), "another cluster's page is not this one"
    assert pool.GetPage(key, Local(2, 20)).Get().IsNull(), "the window ends at local element 19"
    assert pool.GetPage(RPagePool.RKey(1, "int"), Local(2, 15)).Get().IsNull(), "another type"
    assert pool.GetPage(key, 55).Get().GetGlobalRangeFirst() == 50, "and by a global index still"
    assert registered.Get() is page, "a reference nobody let go of still holds its page"
