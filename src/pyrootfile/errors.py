"""Exception hierarchy and host-override seam for ``pyrootfile``."""

from __future__ import annotations

import sys

__all__ = [
    "ROOTFileError",
    "FormatError",
    "UnsupportedFeatureError",
    "use_error_types",
    "format_error",
    "unsupported_error",
]


class ROOTFileError(Exception):
    """Base error for classic ROOT binary file and RNTuple decoding and encoding."""


class FormatError(ROOTFileError, ValueError):
    """Raised when a ROOT binary file, RNTuple, key, or stream record is malformed or truncated."""


class UnsupportedFeatureError(ROOTFileError, NotImplementedError):
    """Raised when an unsupported compression codec, version, or schema layout is encountered."""


_FORMAT_ERROR: type[Exception] = FormatError
_UNSUPPORTED_ERROR: type[Exception] = UnsupportedFeatureError


def use_error_types(
    format_error_type: type[Exception] | None = None,
    unsupported_error_type: type[Exception] | None = None,
) -> None:
    """Install host exception types raised by ``pyrootfile`` (both classic ROOT and RNTuple)."""
    global _FORMAT_ERROR, _UNSUPPORTED_ERROR
    if format_error_type is not None:
        _FORMAT_ERROR = format_error_type
    if unsupported_error_type is not None:
        _UNSUPPORTED_ERROR = unsupported_error_type
    rntuple_errors = sys.modules.get("pyrootfile.rntuple.errors")
    if rntuple_errors is not None:
        if format_error_type is not None:
            rntuple_errors.FormatError = format_error_type
        if unsupported_error_type is not None:
            rntuple_errors.UnsupportedFeatureError = unsupported_error_type


def format_error(message: str) -> Exception:
    """Construct the active format-error exception with ``message``."""
    return _FORMAT_ERROR(message)


def unsupported_error(message: str) -> Exception:
    """Construct the active unsupported-feature exception with ``message``."""
    return _UNSUPPORTED_ERROR(message)
