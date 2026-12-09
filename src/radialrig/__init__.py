"""Governed-record engine: retrieval, authoring, validation, catalogs.

The import name and the distribution name are both `radialrig`.
"""

from __future__ import annotations

__all__ = ["__version__"]


def __getattr__(name: str) -> str:
    """`__version__`, looked up the first time something asks for it.

    `importlib.metadata` costs about 85 ms to import, and the checker and
    most entry points never print a version, so the package doesn't load
    it at import. The first read stores the value as a real attribute, so
    later reads, and a test that sets the attribute, never come back here.
    """
    if name != "__version__":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    from importlib.metadata import PackageNotFoundError, version

    try:
        value = version("radialrig")
    except PackageNotFoundError:  # running from a source tree, uninstalled
        value = "0+unknown"
    globals()["__version__"] = value
    return value
