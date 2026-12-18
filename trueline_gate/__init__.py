"""trueline: a regression test for retrieval.

The package version lives in pyproject.toml; this module keeps it importable so a caller
can report what produced a verdict.
"""

try:                                   # the installed metadata is the source
    from importlib.metadata import version as _v
    __version__ = _v("trueline-gate")
except Exception:                      # a source tree that was never installed
    __version__ = "0.0.0+unknown"
