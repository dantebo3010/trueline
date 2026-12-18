"""trueline: a regression test for retrieval.

The package version lives in pyproject.toml; this module keeps it importable so a caller
can report what produced a verdict.
"""

try:                                   # the installed metadata is the source
    from importlib.metadata import version as _v
    __version__ = _v("trueline-gate")
except Exception:                      # a source tree that was never installed
    from pathlib import Path as _P
    import re as _re
    _py = _P(__file__).resolve().parent.parent / "pyproject.toml"
    _m = _re.search(r'^version\s*=\s*"([^"]+)"', _py.read_text(), _re.M) if _py.exists() else None
    __version__ = _m.group(1) if _m else "0.0.0+unknown"
