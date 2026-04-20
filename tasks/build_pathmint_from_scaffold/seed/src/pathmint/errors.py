class GenerationError(Exception):
    """Raised for validation, backend selection, generation, and packaging failures."""


class UnexpectedFormatError(Exception):
    """Raised for parse, load-shape, and unsupported-format failures."""
