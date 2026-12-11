"""Error types for RNTuple reading and writing, shared with :mod:`pyrootfile.errors`."""

from __future__ import annotations

from .. import errors as _root_errors

__all__ = ["FormatError", "UnsupportedFeatureError", "use"]

FormatError: type[Exception] = _root_errors._FORMAT_ERROR
UnsupportedFeatureError: type[Exception] = _root_errors._UNSUPPORTED_ERROR


def use(format: type[Exception], unsupported: type[Exception]) -> None:
    """Install host error classes for both RNTuple and classic ROOT file operations."""
    globals()["FormatError"] = format
    globals()["UnsupportedFeatureError"] = unsupported
    _root_errors.use_error_types(format, unsupported)
