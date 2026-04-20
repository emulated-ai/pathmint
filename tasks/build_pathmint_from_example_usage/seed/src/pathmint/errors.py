class GenerationError(Exception):
    """Raised for validation, generation, and packaging failures."""


class UnexpectedFormatError(Exception):
    """Raised for parse, load-shape, and unsupported-format failures."""
