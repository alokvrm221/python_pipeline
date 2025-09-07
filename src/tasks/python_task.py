"""
Python code execution task implementation.
"""

import asyncio
import time
import traceback
from typing import Dict, Any

try:
    from ..common.interfaces import ITask, TaskResult, TaskStatus
    from ..common.exceptions import TaskExecutionException, ValidationException
except ImportError:
    from common.interfaces import ITask, TaskResult, TaskStatus
    from common.exceptions import TaskExecutionException, ValidationException


class PythonTask(ITask):
    """Task that executes Python code."""

    def __init__(self, task_id: str, config: Dict[str, Any]):
        super().__init__(task_id, config)
        self.code = config.get('code', '')
        self.function_name = config.get('function_name', 'execute')
        self.globals_context = config.get('globals', {})

    def validate_config(self) -> bool:
        """Validate the Python task configuration."""
        if not self.code:
            raise ValidationException(f"Python task '{self.task_id}' missing 'code' configuration")

        if not isinstance(self.code, str):
            raise ValidationException(f"Python task '{self.task_id}' 'code' must be a string")

        return True

    async def execute(self, inputs: Dict[str, Any]) -> TaskResult:
        """Execute the Python code with given inputs."""
        start_time = time.time()

        try:
            # Validate required inputs
            required_inputs = self.get_required_inputs()
            missing_inputs = [key for key in required_inputs if key not in inputs]
            if missing_inputs:
                raise TaskExecutionException(
                    self.task_id,
                    f"Missing required inputs: {missing_inputs}"
                )

            # Prepare execution context
            local_context = {
                'inputs': inputs,
                **self.globals_context
            }

            # Execute the code
            if self.timeout:
                result = await asyncio.wait_for(
                    self._execute_code(local_context),
                    timeout=self.timeout
                )
            else:
                result = await self._execute_code(local_context)

            execution_time = time.time() - start_time

            return TaskResult(
                task_id=self.task_id,
                status=TaskStatus.COMPLETED,
                output=result,
                execution_time=execution_time
            )

        except asyncio.TimeoutError:
            execution_time = time.time() - start_time
            return TaskResult(
                task_id=self.task_id,
                status=TaskStatus.FAILED,
                error=f"Task timed out after {self.timeout} seconds",
                execution_time=execution_time
            )

        except Exception as e:
            execution_time = time.time() - start_time
            error_msg = f"Python execution failed: {str(e)}\n{traceback.format_exc()}"

            return TaskResult(
                task_id=self.task_id,
                status=TaskStatus.FAILED,
                error=error_msg,
                execution_time=execution_time
            )

    async def _execute_code(self, context: Dict[str, Any]) -> Any:
        """Execute the Python code in a separate thread to avoid blocking."""
        loop = asyncio.get_event_loop()

        def _run_code():
            try:
                # Compile and execute the code
                compiled_code = compile(self.code, f"<task_{self.task_id}>", "exec")
                exec(compiled_code, context)

                # Try to call the specified function if it exists
                if self.function_name in context and callable(context[self.function_name]):
                    return context[self.function_name](context['inputs'])

                # Otherwise, return the 'result' variable if it exists
                if 'result' in context:
                    return context['result']

                # If no function or result, return the entire context (minus built-ins)
                return {k: v for k, v in context.items()
                        if not k.startswith('__') and k != 'inputs'}

            except Exception as e:
                raise TaskExecutionException(self.task_id, str(e), e)

        # Run in thread pool to avoid blocking the event loop
        return await loop.run_in_executor(None, _run_code)


