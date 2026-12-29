"""Check media exports against a delivery spec, on your own computer."""
__version__ = "0.10.0"

from .scanner import batch, scan  # noqa: E402

__all__ = ["__version__", "batch", "scan"]
