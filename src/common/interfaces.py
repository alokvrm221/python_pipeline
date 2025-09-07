"""
Core interfaces and abstract base classes for the pipeline system.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Callable, Union
from enum import Enum
from dataclasses import dataclass
from datetime import datetime
import asyncio


class TaskStatus(Enum):
    """Task execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ExecutionMode(Enum):
    """Pipeline execution modes."""
    SEQUENTIAL = "sequential"
    PARALLEL = "parallel"


@dataclass
class TaskResult:
    """Result of a task execution."""
    task_id: str
    status: TaskStatus
    output: Any = None
    error: Optional[str] = None
    execution_time: Optional[float] = None
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


@dataclass
class PipelineEvent:
    """Event emitted during pipeline execution."""
    event_type: str  # task_started, task_completed, pipeline_completed, etc.
    task_id: Optional[str] = None
    pipeline_id: str = None
    data: Optional[Dict[str, Any]] = None
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


class IProgressNotifier(ABC):
    """Interface for progress notification."""

    @abstractmethod
    async def notify(self, event: PipelineEvent) -> None:
        """Send a notification about pipeline progress."""
        pass


class ITask(ABC):
    """Abstract base class for all task types."""

    def __init__(self, task_id: str, config: Dict[str, Any]):
        self.task_id = task_id
        self.config = config
        self.dependencies: List[str] = config.get('dependencies', [])
        self.timeout: Optional[float] = config.get('timeout')

    @abstractmethod
    async def execute(self, inputs: Dict[str, Any]) -> TaskResult:
        """Execute the task with given inputs."""
        pass

    @abstractmethod
    def validate_config(self) -> bool:
        """Validate the task configuration."""
        pass

    def get_required_inputs(self) -> List[str]:
        """Get list of required input keys."""
        return self.config.get('required_inputs', [])


class ITaskFactory(ABC):
    """Factory interface for creating tasks."""

    @abstractmethod
    def create_task(self, task_type: str, task_id: str, config: Dict[str, Any]) -> ITask:
        """Create a task instance based on type and configuration."""
        pass

    @abstractmethod
    def get_supported_types(self) -> List[str]:
        """Get list of supported task types."""
        pass


class IPipelineEngine(ABC):
    """Interface for pipeline execution engine."""

    @abstractmethod
    async def execute_pipeline(
            self,
            config: Dict[str, Any],
            initial_inputs: Dict[str, Any] = None,
            notifier: Optional[IProgressNotifier] = None
    ) -> Dict[str, TaskResult]:
        """Execute a pipeline based on configuration."""
        pass

    @abstractmethod
    def validate_pipeline_config(self, config: Dict[str, Any]) -> bool:
        """Validate pipeline configuration."""
        pass


class IConfigValidator(ABC):
    """Interface for configuration validation."""

    @abstractmethod
    def validate(self, config: Dict[str, Any]) -> tuple[bool, List[str]]:
        """Validate configuration and return (is_valid, error_messages)."""
        pass


# Type aliases for better readability
TaskInputs = Dict[str, Any]
TaskOutputs = Dict[str, Any]
PipelineConfig = Dict[str, Any]
NotificationCallback = Callable[[PipelineEvent], None]
