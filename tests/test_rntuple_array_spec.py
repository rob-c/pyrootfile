"""Tests for pyrntuple v1.1.0: fixed-size ``ArraySpec`` (``std::array<T, N>``) writing."""

from __future__ import annotations

import numpy as np
import pytest

from pyrootfile.rntuple.schema import LEAF, REPETITIVE
from pyrootfile.rntuple.writer import ArraySpec, WritableRNTuple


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


def test_array_spec_declares_repetitive_field_and_writes_batches() -> None:
    spec = ArraySpec("std::array<float,3>", np.float32, 3)
    assert "std::array<float,3>" in repr(spec)

    stub = _StubDir()
    nt = WritableRNTuple(stub, "events", {"vec": spec}, cycle=1)  # type: ignore[arg-type]
    field = nt._schema.fields[0]
    assert field.role == LEAF and (field.flags & REPETITIVE) and field.array_size == 3
    assert nt._schema.fields[1].name == "_0"

    nt.extend({"vec": np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]], dtype=np.float32)})
    nt.extend({"vec": [[7.0, 8.0, 9.0]]})
    nt.extend({"vec": []})
    assert len(nt) == 3

    with pytest.raises(ValueError, match="holds 3 items"):
        nt.extend({"vec": np.zeros((2, 4), dtype=np.float32)})
    with pytest.raises(ValueError, match="holds 3 items"):
        nt.extend({"vec": [[1.0, 2.0]]})
