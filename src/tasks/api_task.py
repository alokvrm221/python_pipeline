"""
External API task implementation.
"""

import asyncio
import time
import json
from typing import Dict, Any, Optional
import aiohttp

try:
    from ..common.interfaces import ITask, TaskResult, TaskStatus
    from ..common.exceptions import TaskExecutionException, ValidationException
except ImportError:
    from common.interfaces import ITask, TaskResult, TaskStatus
    from common.exceptions import TaskExecutionException, ValidationException


class ApiTask(ITask):
    """Task that calls external APIs."""

    def __init__(self, task_id: str, config: Dict[str, Any]):
        super().__init__(task_id, config)
        self.url = config.get('url', '')
        self.method = config.get('method', 'GET').upper()
        self.headers = config.get('headers', {})
        self.query_params = config.get('query_params', {})
        self.body_template = config.get('body_template', {})
        self.response_mapping = config.get('response_mapping', {})
        self.retry_count = config.get('retry_count', 0)
        self.retry_delay = config.get('retry_delay', 1.0)

    def validate_config(self) -> bool:
        """Validate the API task configuration."""
        if not self.url:
            raise ValidationException(f"API task '{self.task_id}' missing 'url' configuration")

        if self.method not in ['GET', 'POST', 'PUT', 'DELETE', 'PATCH']:
            raise ValidationException(f"API task '{self.task_id}' unsupported method: {self.method}")

        if not isinstance(self.headers, dict):
            raise ValidationException(f"API task '{self.task_id}' 'headers' must be a dictionary")

        return True

    async def execute(self, inputs: Dict[str, Any]) -> TaskResult:
        """Execute the API call with given inputs."""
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

            # Prepare request parameters
            url = self._substitute_variables(self.url, inputs)
            headers = self._substitute_dict_variables(self.headers, inputs)
            query_params = self._substitute_dict_variables(self.query_params, inputs)

            # Prepare request body
            body = None
            if self.body_template and self.method in ['POST', 'PUT', 'PATCH']:
                body = self._substitute_dict_variables(self.body_template, inputs)

            # Execute with retry logic
            response_data = await self._execute_with_retry(
                url, headers, query_params, body
            )

            # Apply response mapping if configured
            if self.response_mapping:
                response_data = self._apply_response_mapping(response_data, inputs)

            execution_time = time.time() - start_time

            return TaskResult(
                task_id=self.task_id,
                status=TaskStatus.COMPLETED,
                output=response_data,
                execution_time=execution_time
            )

        except asyncio.TimeoutError:
            execution_time = time.time() - start_time
            return TaskResult(
                task_id=self.task_id,
                status=TaskStatus.FAILED,
                error=f"API call timed out after {self.timeout} seconds",
                execution_time=execution_time
            )

        except Exception as e:
            execution_time = time.time() - start_time
            error_msg = f"API call failed: {str(e)}"

            return TaskResult(
                task_id=self.task_id,
                status=TaskStatus.FAILED,
                error=error_msg,
                execution_time=execution_time
            )

    async def _execute_with_retry(
            self,
            url: str,
            headers: Dict[str, str],
            query_params: Dict[str, Any],
            body: Optional[Dict[str, Any]]
    ) -> Any:
        """Execute API call with retry logic."""
        last_exception = None

        for attempt in range(self.retry_count + 1):
            try:
                async with aiohttp.ClientSession() as session:
                    kwargs = {
                        'headers': headers,
                        'params': query_params
                    }

                    if body is not None:
                        if 'content-type' in {k.lower() for k in headers.keys()}:
                            content_type = next(v for k, v in headers.items()
                                                if k.lower() == 'content-type')
                            if 'application/json' in content_type.lower():
                                kwargs['json'] = body
                            else:
                                kwargs['data'] = body
                        else:
                            kwargs['json'] = body

                    if self.timeout:
                        kwargs['timeout'] = aiohttp.ClientTimeout(total=self.timeout)

                    async with session.request(self.method, url, **kwargs) as response:
                        response.raise_for_status()

                        # Try to parse as JSON, fallback to text
                        try:
                            return await response.json()
                        except:
                            return await response.text()

            except Exception as e:
                last_exception = e
                if attempt < self.retry_count:
                    await asyncio.sleep(self.retry_delay * (2 ** attempt))  # Exponential backoff
                    continue
                else:
                    raise TaskExecutionException(self.task_id, str(e), e)

    def _substitute_variables(self, template: str, inputs: Dict[str, Any]) -> str:
        """Substitute variables in string template."""
        result = template
        for key, value in inputs.items():
            placeholder = f"{{{key}}}"
            if placeholder in result:
                result = result.replace(placeholder, str(value))
        return result

    def _substitute_dict_variables(self, template: Dict[str, Any], inputs: Dict[str, Any]) -> Dict[str, Any]:
        """Substitute variables in dictionary template."""
        result = {}
        for key, value in template.items():
            if isinstance(value, str):
                result[key] = self._substitute_variables(value, inputs)
            elif isinstance(value, dict):
                result[key] = self._substitute_dict_variables(value, inputs)
            else:
                result[key] = value
        return result

    def _apply_response_mapping(self, response_data: Any, inputs: Dict[str, Any]) -> Any:
        """Apply response mapping to extract specific fields."""
        if not isinstance(response_data, dict):
            return response_data

        mapped_response = {}
        for output_key, mapping_config in self.response_mapping.items():
            if isinstance(mapping_config, str):
                # Simple field extraction
                mapped_response[output_key] = self._extract_field(response_data, mapping_config)
            elif isinstance(mapping_config, dict):
                # Complex mapping with transformations
                field_path = mapping_config.get('field')
                default_value = mapping_config.get('default')

                if field_path:
                    mapped_response[output_key] = self._extract_field(
                        response_data, field_path, default_value
                    )

        return mapped_response if mapped_response else response_data

    def _extract_field(self, data: Dict[str, Any], field_path: str, default: Any = None) -> Any:
        """Extract field from nested dictionary using dot notation."""
        try:
            current = data
            for part in field_path.split('.'):
                current = current[part]
            return current
        except (KeyError, TypeError):
            return default