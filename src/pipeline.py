"""
Main pipeline interface - simplified API for users.
"""

import asyncio
from typing import Dict, Any, Optional, Union

# Handle both relative and absolute imports
try:
    from src.engine.pipeline_engine import PipelineEngine
    from .tasks.task_factory import TaskFactory
    from .config.validator import ConfigLoader
    from .notifications.notifiers import (
        ConsoleNotifier, CallbackNotifier, WebhookNotifier,
        FileNotifier, CompositeNotifier
    )
    from .common.interfaces import IProgressNotifier, TaskResult
except ImportError:
    from src.engine import PipelineEngine
    from tasks.task_factory import TaskFactory
    from config.validator import ConfigLoader
    from notifications.notifiers import (
        ConsoleNotifier, CallbackNotifier, WebhookNotifier,
        FileNotifier, CompositeNotifier
    )
    from common.interfaces import IProgressNotifier, TaskResult


class Pipeline:
    """Main pipeline class - simplified interface for users."""

    def __init__(self, config: Optional[Union[str, Dict[str, Any]]] = None):
        """
        Initialize pipeline.

        Args:
            config: Pipeline configuration (file path or dict)
        """
        self.task_factory = TaskFactory()
        self.engine = PipelineEngine(self.task_factory)
        self.config_loader = ConfigLoader()
        self.config = None

        if config:
            self.load_config(config)

    def load_config(self, config: Union[str, Dict[str, Any]]) -> None:
        """
        Load pipeline configuration.

        Args:
            config: Configuration file path or dictionary
        """
        if isinstance(config, str):
            self.config = self.config_loader.load_from_file(config)
        else:
            self.config = self.config_loader.load_from_dict(config)

    async def execute(
            self,
            inputs: Optional[Dict[str, Any]] = None,
            notifier: Optional[IProgressNotifier] = None,
            verbose: bool = True
    ) -> Dict[str, TaskResult]:
        """
        Execute the pipeline.

        Args:
            inputs: Initial inputs for the pipeline
            notifier: Progress notifier (defaults to console if verbose=True)
            verbose: Whether to show console output

        Returns:
            Dictionary of task results
        """
        if not self.config:
            raise ValueError("No configuration loaded. Use load_config() first.")

        # Use console notifier by default if verbose and no notifier provided
        if notifier is None and verbose:
            notifier = ConsoleNotifier(verbose=True)

        return await self.engine.execute_pipeline(
            config=self.config,
            initial_inputs=inputs or {},
            notifier=notifier
        )

    def execute_sync(
            self,
            inputs: Optional[Dict[str, Any]] = None,
            notifier: Optional[IProgressNotifier] = None,
            verbose: bool = True
    ) -> Dict[str, TaskResult]:
        """
        Execute the pipeline synchronously.

        Args:
            inputs: Initial inputs for the pipeline
            notifier: Progress notifier
            verbose: Whether to show console output

        Returns:
            Dictionary of task results
        """
        return asyncio.run(self.execute(inputs, notifier, verbose))

    def validate_config(self, config: Optional[Union[str, Dict[str, Any]]] = None) -> bool:
        """
        Validate pipeline configuration.

        Args:
            config: Configuration to validate (uses loaded config if None)

        Returns:
            True if valid

        Raises:
            ValidationException: If configuration is invalid
        """
        if config:
            if isinstance(config, str):
                # When provided a file path, use the loader (schema + business validation)
                test_config = self.config_loader.load_from_file(config)
            else:
                # When provided a dict directly, defer to engine validation to align with expected exceptions
                test_config = config
        else:
            if not self.config:
                raise ValueError("No configuration to validate")
            test_config = self.config

        return self.engine.validate_pipeline_config(test_config)

    def add_task_type(self, task_type: str, task_class: type) -> None:
        """
        Register a new task type.

        Args:
            task_type: Name of the task type
            task_class: Task class implementation
        """
        self.task_factory.register_task_type(task_type, task_class)

    def get_supported_task_types(self) -> list:
        """Get list of supported task types."""
        return self.task_factory.get_supported_types()

    @staticmethod
    def create_notifier(
            notifier_type: str,
            **kwargs
    ) -> IProgressNotifier:
        """
        Create a progress notifier.

        Args:
            notifier_type: Type of notifier ('console', 'callback', 'webhook', 'file', 'composite')
            **kwargs: Notifier-specific arguments

        Returns:
            Progress notifier instance
        """
        if notifier_type == 'console':
            return ConsoleNotifier(verbose=kwargs.get('verbose', True))
        elif notifier_type == 'callback':
            return CallbackNotifier(kwargs['callback'])
        elif notifier_type == 'webhook':
            return WebhookNotifier(
                webhook_url=kwargs['webhook_url'],
                headers=kwargs.get('headers')
            )
        elif notifier_type == 'file':
            return FileNotifier(
                file_path=kwargs['file_path'],
                append=kwargs.get('append', True)
            )
        elif notifier_type == 'composite':
            return CompositeNotifier(kwargs.get('notifiers', []))
        else:
            raise ValueError(f"Unsupported notifier type: {notifier_type}")


# Convenience functions for common use cases
async def execute_pipeline(
        config: Union[str, Dict[str, Any]],
        inputs: Optional[Dict[str, Any]] = None,
        verbose: bool = True
) -> Dict[str, TaskResult]:
    """
    Execute a pipeline with minimal setup.

    Args:
        config: Pipeline configuration (file path or dict)
        inputs: Initial inputs
        verbose: Whether to show console output

    Returns:
        Dictionary of task results
    """
    pipeline = Pipeline(config)
    return await pipeline.execute(inputs=inputs, verbose=verbose)


def execute_pipeline_sync(
        config: Union[str, Dict[str, Any]],
        inputs: Optional[Dict[str, Any]] = None,
        verbose: bool = True
) -> Dict[str, TaskResult]:
    """
    Execute a pipeline synchronously with minimal setup.

    Args:
        config: Pipeline configuration (file path or dict)
        inputs: Initial inputs
        verbose: Whether to show console output

    Returns:
        Dictionary of task results
    """
    return asyncio.run(execute_pipeline(config, inputs, verbose))