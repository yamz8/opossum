"""opossum - create and maintain GitHub style awesome lists."""

__version__ = "0.1.0"

__all__ = ["__version__", "parse", "Document"]


def __getattr__(name):
    if name == "parse":
        from .parser import parse

        return parse
    if name == "Document":
        from .model import Document

        return Document
    raise AttributeError(name)
