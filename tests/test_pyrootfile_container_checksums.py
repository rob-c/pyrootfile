"""A class's checksum over the containers it holds, against ROOT 6.40.04's ``GetCheckSum``."""

from __future__ import annotations

from pyrootfile.wdeclared import Catalogue, Declaration, Field


def test_a_base_that_is_a_container_is_named_twice_and_counted_once() -> None:
    """``class Vb : public std::vector<unsigned short> { int a; }``: the element names the
    container in its own name and as its type, which ROOT looks the container up by - a file
    without the second crashes it - while the checksum counts the one name."""
    catalogue = Catalogue({
        "Vb": Declaration("Vb", 1, False, ("std::vector<unsigned short>",),
                          (Field("a", "int", "", ()),)),
    })  # fmt: skip
    checksum, _version, elements = catalogue.info("Vb")
    assert (elements[0][1], elements[0][8]) == ("vector<unsigned short>",) * 2
    assert checksum == 0xACE3DB46


def test_a_container_of_pointers_to_const_objects_is_told_from_one_of_pointers() -> None:
    """``list<const TObject*>`` and ``list<TObject*>`` hold the same and are spelled apart."""
    catalogue = Catalogue({
        "Vc": Declaration("Vc", 1, False, (),
                          (Field("l", "std::list<const TObject*>", "", ()),
                           Field("m", "std::list<TObject*>", "", ()))),
    })  # fmt: skip
    checksum, _version, elements = catalogue.info("Vc")
    assert [each[8] for each in elements] == ["list<const TObject*>", "list<TObject*>"]
    assert checksum == 0xFCB30A43


def test_a_container_of_pointers_to_a_const_class_of_the_program_s_is_described() -> None:
    """``vector<const Normal*>`` of ``roottest/root/io/const``: the class is ``Normal``."""
    catalogue = Catalogue({
        "Normal": Declaration("Normal", 1, False, (), ()),
        "Holder": Declaration("Holder", 1, False, (),
                              (Field("v1", "std::vector<const Normal*>", "", ()),)),
    })  # fmt: skip
    _checksum, _version, elements = catalogue.info("Holder")
    assert [each[8] for each in elements] == ["vector<const Normal*>"]
