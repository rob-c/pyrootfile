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
