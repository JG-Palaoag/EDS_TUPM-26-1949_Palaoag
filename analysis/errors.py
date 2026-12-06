class PipelineError(Exception):
    """Expected, user-readable data-pipeline failure (file, column, empty subset, ...)."""


class InsufficientDataError(PipelineError):
    """Not enough valid observations for a calculation."""
