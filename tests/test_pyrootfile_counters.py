"""Which members a class's description calls counters, as ``TStreamerBasicPointer::Init`` has it."""

from __future__ import annotations

from pyrootfile.wdeclared import Catalogue, Declaration, Field


def _class(name: str, *fields: Field, bases: tuple[str, ...] = ()) -> Declaration:
    return Declaration(name, 3 if name == "N" else 1, False, bases, fields)


COUNT = Field("fN", "int", "", ())
OTHER = Field("fM", "int", "", ())
ARRAY = Field("fX", "float*", "[fN]", ())


def _types(catalogue: Catalogue, name: str) -> dict[str, int]:
    return {str(element[1]): int(element[3]) for element in catalogue.info(name)[2]}


def test_the_counter_of_an_array_is_one_in_the_base_that_has_it() -> None:
    """ROOT 6.40 describes ``N::fN`` with type 6 once ``X``, two classes below, counts by it."""
    classes = [_class("O", OTHER), _class("N", COUNT, OTHER), _class("M", OTHER, bases=("N",)),
               _class("X", ARRAY, bases=("TObject", "O", "M"))]  # fmt: skip
    catalogue = Catalogue({each.name: each for each in classes})
    assert _types(catalogue, "N") == {"fN": 3, "fM": 3}
    assert _types(catalogue, "X") == {"TObject": 66, "O": 0, "M": 0, "fX": 45}
    assert _types(catalogue, "N") == {"fN": 6, "fM": 3}
    # ROOT names the class that has the member, and reads nothing where it has not.
    assert catalogue.info("X")[2][-1][9] == (3, "fN", "N")
    assert _types(catalogue, "M") == {"N": 0, "fM": 3} and _types(catalogue, "O") == {"fM": 3}


def test_a_counter_no_class_has_changes_no_description() -> None:
    classes = [_class("O", OTHER), _class("X", ARRAY, bases=("O",))]
    catalogue = Catalogue({each.name: each for each in classes})
    assert catalogue.info("X")[2][-1][9] == (1, "fN", "X")
    assert _types(catalogue, "X") == {"O": 0, "fX": 45} and _types(catalogue, "O") == {"fM": 3}
