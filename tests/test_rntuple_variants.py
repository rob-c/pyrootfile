"""Check the actual pages across batch, cluster and type boundaries."""

import numpy as np
import pytest

from pyrootfile.rntuple.reader import RNTuple
from pyrootfile.rntuple.writer import CollectionSpec, StreamerSpec, VariantSpec, WritableRNTuple


class Memory:
    """The key payloads share a byte stream, as in a file with real locators."""

    _algorithm = None
    _codes = 0
    closed = False

    def __init__(self):
        self._file = self
        self.data = bytearray()

    def _put(self, classname, name, title, payload, cycle, **options):
        offset = len(self.data)
        self.data.extend(payload)
        if classname == "ROOT::RNTuple":
            self.anchor = payload
        return offset, len(payload)

    def read(self, offset, size):
        return bytes(self.data[offset:offset + size])

    def reopen(self, writer):
        writer._finish()
        return RNTuple._anchored(writer.name, self.anchor, self)


def test_variant_alternatives_keep_their_cluster_local_indices_and_nested_tags():
    file = Memory()
    choice = VariantSpec(np.int32, VariantSpec(str, np.int32))
    writer = WritableRNTuple(file, "t", {"v": choice}, 1, page_size=12, cluster_size=74)
    values = [(0, 8), (0, 9), (1, (1, 7)), None, (1, (0, "foo")), (0, 3)]
    writer.fill(v=values[0])
    writer.extend({"v": values[1:]})
    writer.extend({"v": values})
    tree = file.reopen(writer)
    assert tree["v"].array(1, -1, tagged=True) == (values * 2)[1:-1]
    assert tree["v"].array() == [8, 9, 7, None, "foo", 3] * 2
    assert len(tree._store.clusters(0)) > 1


def test_optional_and_owning_pointer_fields_can_be_absent_in_a_whole_cluster():
    file = Memory()
    writer = WritableRNTuple(file, "t", {
        "x": CollectionSpec("std::optional<float>", np.float32),
        "y": CollectionSpec("std::unique_ptr<std::string>", str),
        "b": "std::byte",
    }, 1, cluster_size=1, page_checksums=False)
    writer.fill(x=None, y="abc", b=0)
    writer.fill(x=0.5, y=None, b=255)
    tree = file.reopen(writer)
    assert tree["x"].array() == [None, 0.5]
    assert tree["y"].array() == ["abc", None]
    assert tree["b"].cxx_type == "std::byte"
    assert tree["b"].array().tolist() == [0, 255]
    assert not tree._store.clusters(0)[0].columns[0].checked[0]


def test_repeated_pages_share_storage_only_when_requested():
    for merge in (False, True):
        file = Memory()
        writer = WritableRNTuple(file, "t", {"a": bool, "b": bool}, 1,
                                 page_size=1, merge_pages=merge)
        writer.extend({"a": [True] + [False]*7 + [True], "b": [False]*9})
        tree = file.reopen(writer)
        pages = tree._store.clusters(0)[0].columns[0]
        assert (pages.offsets[0] == pages.offsets[-1]) == merge
        assert tree["a"].array().tolist() == [True] + [False]*7 + [True]
    with pytest.raises(ValueError, match="requires page checksums"):
        WritableRNTuple(file, "t", {"a": int}, 1, page_checksums=False, merge_pages=True)


def test_invalid_alternatives_are_rejected_before_the_batch_is_added():
    with pytest.raises(ValueError, match="one alternative"):
        VariantSpec()
    file = Memory()
    writer = WritableRNTuple(file, "t", {"x": VariantSpec(int, float)}, 1)
    with pytest.raises(ValueError, match="Invalid alternative"):
        writer.extend({"x": [(0, 1), (2, 2)]})
    assert len(writer) == 0


def test_entries_without_fields_can_be_counted_explicitly():
    file = Memory()
    writer = WritableRNTuple(file, "t", {}, 1, allow_empty=True)
    writer.fill()
    writer.extend([{}, {}])
    writer.extend({})
    assert len(file.reopen(writer)) == 3


def test_streamer_fields_preserve_object_bytes_and_the_footer_metadata():
    file = Memory()
    writer = WritableRNTuple(file, "t", {"obj": StreamerSpec("Point", (2, 1234))}, 1)
    with pytest.raises(ValueError, match="requires bytes"):
        writer.extend({"obj": ["text"]})
    writer.extend({"obj": [b"", b"\xff\x00"]})
    writer.commit_cluster()
    writer.fill(obj=b"abc")
    writer.extra_type_info.extend([(0, 0, "", b"\x88\x00"), (4, 1, "Other", b"x")])
    tree = file.reopen(writer)
    assert tree._store.schema.extra_type_info == writer.extra_type_info
    values = tree["obj"].array()
    assert values == [b"", b"\xff\x00", b"abc"]
    assert tree["obj"].array(1, 3) == values[1:]
    assert tree["obj"].array(0, 0) == []
    assert values[0].infos == (b"\x88\x00",)
    assert tree["obj"].node.field.type_version == 2
    assert tree["obj"].node.field.checksum == 1234


def test_a_wrapper_retains_its_type_while_the_child_holds_the_values():
    from pyrootfile.rntuple.schema import LEAF
    from pyrootfile.rntuple.writer import WrapperSpec

    file = Memory()
    fields = {
        "count": WrapperSpec("std::atomic<std::int32_t>", np.int32),
        "colour": WrapperSpec("Colour", np.uint8, "value", (1, 77)),
    }
    writer = WritableRNTuple(file, "events", fields, 1, cluster_size=1)
    writer.extend({"count": [-2, 0, 7], "colour": [0, 3, 5]})
    tree = file.reopen(writer)
    count = tree["count"].node
    assert count.field.type == "std::atomic<std::int32_t>"
    assert count.field.role == LEAF and not count.field.columns
    assert count.inner.field.name == "_0" and count.inner.field.type == "std::int32_t"
    assert tree["count"].array().tolist() == [-2, 0, 7]
    colour = tree["colour"].node
    assert (colour.field.type_version, colour.field.checksum) == (1, 77)
    assert colour.inner.field.name == "value"
    assert tree["colour"].array().tolist() == [0, 3, 5]
    with pytest.raises(ValueError, match="name"):
        WrapperSpec("Bad", np.int32, "bad.name")
