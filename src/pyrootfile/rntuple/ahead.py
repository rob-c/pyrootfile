"""Pages sent for before they are asked for, when a file is far away.

A loop over an RNTuple reads a column page after page, and over a network each page is a
request and a wait. ROOT brings home a cluster's pages together; this does the same for a
source that can read several places at once. A column's first page is read alone, so a look at
one entry costs a page; a column being read in order has the pages that follow brought with
the one it wants, twice as many bytes each time.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from .envelope import read_blob

if TYPE_CHECKING:
    from .envelope import SourceLike
    from .schema import Pages

__all__ = ["AHEAD", "BUDGET", "FIRST", "Ahead"]

#: How several places of a file are read at once.
Reader = Callable[[list[tuple[int, int]]], list[bytes]]

#: How many bytes are asked for the first time a column is seen to be read in order, and at most.
FIRST, AHEAD = 1 << 19, 8 << 20
#: The bytes the columns being read share for what is brought before it is wanted.
BUDGET = 96 << 20


class _Walk:
    """One column being read: the page last taken, and those brought home after it."""

    __slots__ = ("held", "last", "room")

    def __init__(self) -> None:
        self.last = -1
        self.room = 0
        self.held: dict[int, bytes] = {}

    def follows(self, pages: Pages, index: int) -> bool:
        """Is this the page after the last one taken - or the first of another cluster?"""
        return self.last >= 0 and (index == 0 or pages.offsets[index - 1] == self.last)


class Ahead:
    """The pages of one RNTuple as the file keeps them, read ahead of the columns walked.

    A source that has a ``vector`` method says with it how several places are read at once: it
    answers a function of ``(offset, size)`` pairs giving the bytes of each, or ``None``.
    """

    __slots__ = ("_max_key", "_source", "_walks")

    def __init__(self, source: SourceLike, max_key: int) -> None:
        self._source, self._max_key = source, max_key
        self._walks: dict[int, _Walk] = {}

    def page(self, column: int, pages: Pages, index: int) -> bytes:
        """One page of a column, and the checksum after it if it has one."""
        offset = pages.offsets[index]
        walk = self._walks.setdefault(column, _Walk())
        found = walk.held.pop(offset, None)
        if found is None:
            found = self._read(walk, pages, index)
        walk.last = offset
        return found

    def _read(self, walk: _Walk, pages: Pages, index: int) -> bytes:
        """The page from the file, with as many of those after it as the walk has earned."""
        more = max(2 * walk.room, FIRST) if walk.follows(pages, index) else 0
        walk.room = min(more, AHEAD, BUDGET // len(self._walks))
        walk.held.clear()
        wanted = self._run(pages, index, walk.room)
        brought = self._together(wanted) if len(wanted) > 1 else None
        if brought is None:
            return read_blob(self._source, *_span(pages, index), self._max_key)
        walk.held.update(zip((offset for offset, _ in wanted), brought, strict=True))
        return walk.held.pop(pages.offsets[index])

    def _run(self, pages: Pages, index: int, room: int) -> list[tuple[int, int]]:
        """The places of the page ``index`` and of those after it that fit in ``room`` bytes,
        up to one that ROOT split across keys, which is not in one place."""
        wanted: list[tuple[int, int]] = []
        for at in range(index, len(pages.offsets)):
            offset, size = _span(pages, at)
            room -= size
            if (wanted and room < 0) or 0 < self._max_key < size:
                break
            wanted.append((offset, size))
        return wanted

    def _together(self, wanted: list[tuple[int, int]]) -> list[bytes] | None:
        """The bytes of every place ``wanted``, or ``None`` where they cannot be had at once -
        when a read fails or comes back short, the page's own read says what is wrong, if
        anything still is."""
        offered: Any = getattr(self._source, "vector", None)
        read: Reader | None = None if offered is None else offered()
        if read is None:
            return None
        try:
            brought = read(wanted)
        except Exception:
            return None
        whole = all(len(found) == size for found, (_, size) in zip(brought, wanted, strict=True))
        return brought if whole else None


def _span(pages: Pages, index: int) -> tuple[int, int]:
    """Where a page is and how long it is, with the checksum that may follow it."""
    return pages.offsets[index], pages.sizes[index] + (8 if pages.checked[index] else 0)
