"""
Main pipeline execution engine.
"""

import asyncio
import time
import uuid
from typing import Dict, Any, Optional, List

try:
    from ..common.interfaces import (
        IPipelineEngine, IProgressNotifier, TaskResult, TaskStatus,
        PipelineEvent, ExecutionMode
    )
    from ..common.exceptions import (
        PipelineException, TaskExecutionException, ConfigurationException
    )
    from ..tasks.task_factory import TaskFactory
    from .dependency_resolver import DependencyResolver
except ImportError:
    from src.common.interfaces import (
        IPipelineEngine, IProgressNotifier, TaskResult, TaskStatus,
        PipelineEvent, ExecutionMode
    )
    from src.common.exceptions import (
        PipelineException, TaskExecutionException, ConfigurationException
    )
    from src.tasks.task_factory import TaskFactory
    from src.engine.dependency_resolver import DependencyResolver


class PipelineEngine(IPipelineEngine):
    """Main engine for executing task pipelines."""

    def __init__(self, task_factory: Optional[TaskFactory] = None):
        self.task_factory = task_factory or TaskFactory()
        self.pipeline_id = None
        self.notifier: Optional[IProgressNotifier] = None
        self.task_results: Dict[str, TaskResult] = {}
        self.execution_context: Dict[str, Any] = {}

    async def execute_pipeline(
            self,
            config: Dict[str, Any],
            initial_inputs: Dict[str, Any] = None,
            notifier: Optional[IProgressNotifier] = None
    ) -> Dict[str, TaskResult]:
        """Execute a pipeline based on configuration."""
        self.pipeline_id = str(uuid.uuid4())
        self.notifier = notifier
        self.task_results = {}
        self.execution_context = initial_inputs or {}

        try:
            # Validate configuration
            if not self.validate_pipeline_config(config):
                raise ConfigurationException("Invalid pipeline configuration")

            # Notify pipeline start
            await self._notify(PipelineEvent(
                event_type="pipeline_started",
                pipeline_id=self.pipeline_id,
                data={"config": config, "initial_inputs": initial_inputs}
            ))

            # Setup dependency resolver
            resolver = DependencyResolver()
            tasks_config = config.get('tasks', {})

            for task_id, task_config in tasks_config.items():
                resolver.add_task(task_id, task_config)

            resolver.validate_dependencies()

            # Determine execution mode
            execution_mode = ExecutionMode(config.get('execution_mode', 'sequential'))

            print(f"Execution_mode ::  ===>> {execution_mode}")

            if execution_mode == ExecutionMode.SEQUENTIAL:
                await self._execute_sequential(resolver, tasks_config)
            else:
                await self._execute_parallel(resolver, tasks_config)

            # Notify pipeline completion
            await self._notify(PipelineEvent(
                event_type="pipeline_completed",
                pipeline_id=self.pipeline_id,
                data={"results": {k: v.__dict__ for k, v in self.task_results.items()}}
            ))

            return self.task_results

        except Exception as e:
            # Notify pipeline failure
            await self._notify(PipelineEvent(
                event_type="pipeline_failed",
                pipeline_id=self.pipeline_id,
                data={"error": str(e)}
            ))
            raise PipelineException(f"Pipeline execution failed: {str(e)}") from e

    async def _execute_sequential(
            self,
            resolver: DependencyResolver,
            tasks_config: Dict[str, Dict[str, Any]]
    ) -> None:
        """Execute tasks in sequential order."""
        execution_order = resolver.get_execution_order()

        for task_id in execution_order:
            await self._execute_single_task(task_id, tasks_config[task_id])

    async def _execute_parallel(
            self,
            resolver: DependencyResolver,
            tasks_config: Dict[str, Dict[str, Any]]
    ) -> None:
        """Execute tasks in parallel groups."""
        parallel_groups = resolver.get_parallel_groups()

        for group in parallel_groups:
            # Execute all tasks in the current group concurrently
            tasks = [
                self._execute_single_task(task_id, tasks_config[task_id])
                for task_id in group
            ]

            await asyncio.gather(*tasks, return_exceptions=True)

    async def _execute_single_task(
            self,
            task_id: str,
            task_config: Dict[str, Any]
    ) -> None:
        """Execute a single task."""
        try:
            # Notify task start
            await self._notify(PipelineEvent(
                event_type="task_started",
                task_id=task_id,
                pipeline_id=self.pipeline_id,
                data={"config": task_config}
            ))

            # Create task instance
            task_type = task_config.get('type')
            if not task_type:
                raise ConfigurationException(f"Task '{task_id}' missing 'type' field")

            task = self.task_factory.create_task(task_type, task_id, task_config)

            # Prepare task inputs
            task_inputs = self._prepare_task_inputs(task_id, task_config)

            # Execute task
            result = await task.execute(task_inputs)
            self.task_results[task_id] = result

            # Update execution context with task output
            if result.status == TaskStatus.COMPLETED and result.output is not None:
                output_mapping = task_config.get('output_mapping', {})
                if output_mapping:
                    # Map specific fields from output
                    for context_key, output_key in output_mapping.items():
                        if isinstance(result.output, dict) and output_key in result.output:
                            self.execution_context[context_key] = result.output[output_key]
                        else:
                            self.execution_context[context_key] = result.output
                else:
                    # Use task_id as key for the entire output
                    self.execution_context[task_id] = result.output

            # Notify task completion
            await self._notify(PipelineEvent(
                event_type="task_completed",
                task_id=task_id,
                pipeline_id=self.pipeline_id,
                data={
                    "status": result.status.value,
                    "execution_time": result.execution_time,
                    "output": result.output
                }
            ))

        except Exception as e:
            # Create failed result
            result = TaskResult(
                task_id=task_id,
                status=TaskStatus.FAILED,
                error=str(e)
            )
            self.task_results[task_id] = result

            # Notify task failure
            await self._notify(PipelineEvent(
                event_type="task_failed",
                task_id=task_id,
                pipeline_id=self.pipeline_id,
                data={"error": str(e)}
            ))

            # Decide whether to continue or stop pipeline
            continue_on_failure = task_config.get('continue_on_failure', False)
            if not continue_on_failure:
                raise TaskExecutionException(task_id, str(e), e)

    def _prepare_task_inputs(
            self,
            task_id: str,
            task_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Prepare inputs for a task based on its configuration and context."""
        task_inputs = {}

        # Add initial pipeline inputs (execution context) - this was missing!
        task_inputs.update(self.execution_context)

        # Add static inputs from configuration (these can override initial inputs)
        static_inputs = task_config.get('inputs', {})
        task_inputs.update(static_inputs)

        # Add dynamic inputs from execution context via input mapping
        input_mapping = task_config.get('input_mapping', {})
        for input_key, context_key in input_mapping.items():
            if context_key in self.execution_context:
                task_inputs[input_key] = self.execution_context[context_key]

        # Add dependency outputs
        dependencies = task_config.get('dependencies', [])
        for dep_task_id in dependencies:
            if dep_task_id in self.task_results:
                dep_result = self.task_results[dep_task_id]
                if dep_result.status == TaskStatus.COMPLETED and dep_result.output is not None:
                    # Use dependency task ID as key
                    task_inputs[dep_task_id] = dep_result.output

        return task_inputs

    async def _notify(self, event: PipelineEvent) -> None:
        """Send notification if notifier is available."""
        if self.notifier:
            try:
                await self.notifier.notify(event)
            except Exception as e:
                # Don't let notification failures stop pipeline execution
                print(f"Notification failed: {str(e)}")

    def validate_pipeline_config(self, config: Dict[str, Any]) -> bool:
        """Validate pipeline configuration."""
        if not isinstance(config, dict):
            raise ConfigurationException("Pipeline configuration must be a dictionary")

        if 'tasks' not in config:
            raise ConfigurationException("Pipeline configuration missing 'tasks' field")

        tasks = config['tasks']
        if not isinstance(tasks, dict):
            raise ConfigurationException("'tasks' field must be a dictionary")

        if not tasks:
            raise ConfigurationException("Pipeline must contain at least one task")

        # Validate each task configuration
        for task_id, task_config in tasks.items():
            if not isinstance(task_config, dict):
                raise ConfigurationException(f"Task '{task_id}' configuration must be a dictionary")

            if 'type' not in task_config:
                raise ConfigurationException(f"Task '{task_id}' missing 'type' field")

            task_type = task_config['type']
            if task_type not in self.task_factory.get_supported_types():
                raise ConfigurationException(
                    f"Task '{task_id}' has unsupported type: {task_type}"
                )

        # Validate execution mode
        execution_mode = config.get('execution_mode', 'sequential')
        if execution_mode not in ['sequential', 'parallel']:
            raise ConfigurationException(f"Invalid execution_mode: {execution_mode}")

        return True