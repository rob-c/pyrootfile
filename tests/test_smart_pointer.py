"""Checksums use the in-memory type even where the streamer uses a raw pointer."""

from pyrootfile.wdeclared import Catalogue, Declaration, Field


def test_an_owning_pointer_keeps_the_class_checksum_that_root_wrote():
    base = Declaration("StreamerBase", 2, False, (), (Field("fBase", "int", "", ()),))
    pointer = Field("fPtr", "StreamerBase*", "", (),
                    "unique_ptr<StreamerBase,default_delete<StreamerBase> >")
    owner = Declaration("StreamerContainer", 2, False, (), (pointer,))
    checksum, version, elements = Catalogue({base.name: base, owner.name: owner}).info(owner.name)
    assert (checksum, version) == (2499333481, 2)
    assert elements[0][8] == "StreamerBase*"
