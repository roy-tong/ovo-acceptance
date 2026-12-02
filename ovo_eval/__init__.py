"""OVO evaluation engine.

The package is a development dependency. It is not imported by the four
products at runtime and it does not replace ``ovo_acceptance``: runs, evidence
and verdicts reuse the family contracts; this layer schedules experiments and
keeps execution, service, user acceptance and business outcome separate.
"""
from __future__ import annotations

__version__ = "0.1.0"

__all__ = ["__version__"]
