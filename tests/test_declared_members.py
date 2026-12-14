"""How members of a declared class that are ROOT's own two base classes are described."""

from __future__ import annotations

import pytest

from pyrootfile.wdeclared import Catalogue, Declaration, Field


@pytest.mark.parametrize(
    ("spelled", "alone", "in_an_array"), [("TNamed", 67, 87), ("TObject", 66, 86), ("Part", 61, 81)]
)
def test_a_tobject_and_a_tnamed_member_have_streamer_types_of_their_own(
    spelled: str, alone: int, in_an_array: int
) -> None:
    """``kTObject`` and ``kTNamed``, as ROOT 6.40's ``TStreamerInfo`` lists them for members
    ``TNamed n; TNamed m[2]; TObject o; TObject p[2];`` - an object of any other class that
    derives from ``TObject`` is ``kObject``."""
    fields = (Field("one", spelled, "", ()), Field("two", spelled, "", (2,)))
    part = Declaration("Part", 1, True, ("TObject",), (Field("x", "int", "", ()),), True)
    holder = Declaration("Holder", 1, True, ("TObject",), fields, True)
    _version, _sum, elements = Catalogue({"Part": part, "Holder": holder}).info("Holder")
    described = {element[1]: (element[0], element[3], element[8]) for element in elements}
    assert described["one"] == ("TStreamerObject", alone, spelled)
    assert described["two"] == ("TStreamerObject", in_an_array, spelled)


def test_an_array_of_strings_is_one_string_s_element_with_the_array_on_it() -> None:
    """As ROOT 6.40.04 describes ``TString t[3]`` and ``std::string s[2]``, whose type in
    memory it prints as 320 and whose room as 48 bytes."""
    fields = (Field("t", "TString", "", (3,)), Field("s", "std::string", "", (2,)))
    holder = Declaration("Holder", 1, True, (), fields, True)
    _version, _sum, (many, two) = Catalogue({"Holder": holder}).info("Holder")
    assert many == ("TStreamerString", "t", "", 85, 72, 3, 1, (3, 0, 0, 0, 0), "TString", ())
    assert two == (
        "TStreamerSTLstring", "s", "", 320, 48, 2, 1, (2, 0, 0, 0, 0), "string", (365, 365),
    )  # fmt: skip
