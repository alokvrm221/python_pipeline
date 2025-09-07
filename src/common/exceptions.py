

"""
Custom exceptions for the pipeline system.
"""


class PipelineException(Exception):
    """Base exception for pipeline-related errors."""
    pass


class TaskExecutionException(PipelineException):
    """Exception raised during task execution."""

    def __init__(self, task_id: str, message: str, original_exception: Exception = None):
        self.task_id = task_id
        self.original_exception = original_exception
        super().__init__(f"Task '{task_id}' failed: {message}")


class ConfigurationException(PipelineException):
    """Exception raised for configuration errors."""
    pass


class DependencyException(PipelineException):
    """Exception raised for dependency resolution errors."""
    pass


class ValidationException(PipelineException):
    """Exception raised for validation errors."""
    pass


class TimeoutException(PipelineException):
    """Exception raised when task execution times out."""

    def __init__(self, task_id: str, timeout: float):
        self.task_id = task_id
        self.timeout = timeout
        super().__init__(f"Task '{task_id}' timed out after {timeout} seconds")
