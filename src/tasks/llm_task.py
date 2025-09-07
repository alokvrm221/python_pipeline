"""
LLM (Large Language Model) task implementation.
"""

import asyncio
import time
import json
from typing import Dict, Any, Optional, List
import aiohttp

try:
    from ..common.interfaces import ITask, TaskResult, TaskStatus
    from ..common.exceptions import TaskExecutionException, ValidationException
except ImportError:
    from common.interfaces import ITask, TaskResult, TaskStatus
    from common.exceptions import TaskExecutionException, ValidationException


class LLMTask(ITask):
    """Task that calls LLM APIs for prompt-driven tasks."""

    def __init__(self, task_id: str, config: Dict[str, Any]):
        super().__init__(task_id, config)
        self.provider = config.get('provider', 'openai')  # openai, mock
        self.model = config.get('model', 'gpt-4')
        self.prompt_template = config.get('prompt_template', '')
        self.system_prompt = config.get('system_prompt', '')
        self.max_tokens = config.get('max_tokens', 1000)
        self.temperature = config.get('temperature', 0.7)
        self.api_key = config.get('api_key', '')
        self.api_url = config.get('api_url', '')
        self.response_format = config.get('response_format', 'text')  # text, json
        self.retry_count = config.get('retry_count', 2)
        self.retry_delay = config.get('retry_delay', 1.0)

    def validate_config(self) -> bool:
        """Validate the LLM task configuration."""
        if not self.prompt_template:
            raise ValidationException(f"LLM task '{self.task_id}' missing 'prompt_template' configuration")

        if self.provider not in ['openai', 'mock']:
            raise ValidationException(f"LLM task '{self.task_id}' unsupported provider: {self.provider}")

        if self.provider != 'mock' and not self.api_key:
            raise ValidationException(f"LLM task '{self.task_id}' missing 'api_key' for provider: {self.provider}")

        return True

    async def execute(self, inputs: Dict[str, Any]) -> TaskResult:
        """Execute the LLM call with given inputs."""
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

            # Prepare the prompt
            prompt = self._prepare_prompt(inputs)

            # Execute LLM call based on provider
            if self.provider == 'mock':
                response = await self._mock_llm_call(prompt, inputs)
            elif self.provider == 'openai':
                response = await self._openai_call(prompt)
            else:
                raise TaskExecutionException(self.task_id, f"Unsupported provider: {self.provider}")

            # Process response based on format
            processed_response = self._process_response(response)

            execution_time = time.time() - start_time

            return TaskResult(
                task_id=self.task_id,
                status=TaskStatus.COMPLETED,
                output=processed_response,
                execution_time=execution_time
            )

        except asyncio.TimeoutError:
            execution_time = time.time() - start_time
            return TaskResult(
                task_id=self.task_id,
                status=TaskStatus.FAILED,
                error=f"LLM call timed out after {self.timeout} seconds",
                execution_time=execution_time
            )

        except Exception as e:
            execution_time = time.time() - start_time
            error_msg = f"LLM call failed: {str(e)}"

            return TaskResult(
                task_id=self.task_id,
                status=TaskStatus.FAILED,
                error=error_msg,
                execution_time=execution_time
            )

    def _prepare_prompt(self, inputs: Dict[str, Any]) -> str:
        """Prepare the prompt by substituting variables."""
        prompt = self.prompt_template
        for key, value in inputs.items():
            placeholder = f"{{{key}}}"
            if placeholder in prompt:
                prompt = prompt.replace(placeholder, str(value))
        return prompt

    async def _mock_llm_call(self, prompt: str, inputs: Dict[str, Any]) -> str:
        """Mock LLM call for testing purposes."""
        # Simulate API delay
        await asyncio.sleep(0.5)

        # Generate a mock response based on the prompt
        mock_responses = {
            'summarize': f"Summary of the provided content: {prompt[:100]}...",
            'translate': f"Translated text: {prompt}",
            'analyze': f"Analysis result: The input contains {len(prompt)} characters.",
            'generate': f"Generated content based on: {prompt[:50]}..."
        }

        # Try to match prompt keywords to response types
        prompt_lower = prompt.lower()
        for keyword, response in mock_responses.items():
            if keyword in prompt_lower:
                return response

        # Default mock response
        return f"Mock LLM response for prompt: {prompt[:100]}..."

    async def _openai_call(self, prompt: str) -> str:
        """Make a call to OpenAI API."""
        url = self.api_url or "http://api.openai.com/v1/chat/completions"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        messages = []
        if self.system_prompt:
            messages.append({"role": "system", "content": self.system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature
        }

        return await self._make_api_call(url, headers, payload)

    async def _make_api_call(self, url: str, headers: Dict[str, str], payload: Dict[str, Any]) -> str:
        """Make the actual API call with retry logic."""
        last_exception = None

        for attempt in range(self.retry_count + 1):
            try:
                timeout = aiohttp.ClientTimeout(total=self.timeout) if self.timeout else None

                async with aiohttp.ClientSession() as session:
                    async with session.post(url, headers=headers, json=payload, timeout=timeout) as response:
                        response.raise_for_status()
                        response_data = await response.json()

                        # Extract content based on provider
                        if self.provider == 'openai':
                            return response_data['choices'][0]['message']['content']
                        else:
                            return str(response_data)

            except Exception as e:
                last_exception = e
                if attempt < self.retry_count:
                    await asyncio.sleep(self.retry_delay * (2 ** attempt))
                    continue
                else:
                    raise TaskExecutionException(self.task_id, str(e), e)

    def _process_response(self, response: str) -> Any:
        """Process the LLM response based on the configured format."""
        if self.response_format == 'json':
            try:
                return json.loads(response)
            except json.JSONDecodeError:
                # If JSON parsing fails, return as text with a warning
                return {
                    "text": response,
                    "warning": "Response was not valid JSON, returned as text"
                }
        else:
            return response