"""Canonical jagged-row array, aliased to :mod:`pyrootfile.jagged`."""

from __future__ import annotations

import sys

from .. import jagged as _jagged

sys.modules[__name__] = _jagged
