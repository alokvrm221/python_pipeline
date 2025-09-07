"""
Task factory implementation for creating different types of tasks.
"""

from typing import Dict, Any, List

try:
    from ..common.interfaces import ITaskFactory, ITask
    from ..common.exceptions import ConfigurationException
    from .python_task import PythonTask
    from .api_task import ApiTask
    from .llm_task import LLMTask
except ImportError:
    from common.interfaces import ITaskFactory, ITask
    from common.exceptions import ConfigurationException
    from tasks.python_task import PythonTask
    from tasks.api_task import ApiTask
    from tasks.llm_task import LLMTask


class TaskFactory(ITaskFactory):
    """Factory for creating task instances."""

    def __init__(self):
        self._task_types = {
            'python': PythonTask,
            'api': ApiTask,
            'llm': LLMTask
        }

    def create_task(self, task_type: str, task_id: str, config: Dict[str, Any]) -> ITask:
        """Create a task instance based on type and configuration."""
        if task_type not in self._task_types:
            raise ConfigurationException(
                f"Unsupported task type: {task_type}. "
                f"Supported types: {list(self._task_types.keys())}"
            )

        task_class = self._task_types[task_type]
        task_instance = task_class(task_id, config)

        # Validate the task configuration
        task_instance.validate_config()

        return task_instance

    def get_supported_types(self) -> List[str]:
        """Get list of supported task types."""
        return list(self._task_types.keys())

    def register_task_type(self, task_type: str, task_class: type) -> None:
        """Register a new task type (for extensibility)."""
        if not issubclass(task_class, ITask):
            raise ConfigurationException(
                f"Task class must inherit from ITask: {task_class}"
            )

        self._task_types[task_type] = task_class

    def unregister_task_type(self, task_type: str) -> None:
        """Unregister a task type."""
        if task_type in self._task_types:
            del self._task_types[task_type]


