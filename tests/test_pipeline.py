"""
Basic tests for the pipeline system.
"""

import pytest
import asyncio
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.pipeline import Pipeline
from src.common.exceptions import ValidationException, ConfigurationException


class TestPipeline:
    """Test cases for Pipeline class."""

    def test_pipeline_initialization(self):
        """Test pipeline initialization."""
        pipeline = Pipeline()
        assert pipeline is not None
        assert pipeline.config is None

    def test_config_validation_valid(self):
        """Test validation of valid configuration."""
        valid_config = {
            "tasks": {
                "test_task": {
                    "type": "python",
                    "code": "def execute(inputs): return {'result': 42}"
                }
            }
        }

        pipeline = Pipeline()
        assert pipeline.validate_config(valid_config) is True

    def test_config_validation_invalid(self):
        """Test validation of invalid configuration."""
        invalid_config = {
            "tasks": {
                "test_task": {
                    "type": "unknown_type"
                }
            }
        }

        pipeline = Pipeline()
        with pytest.raises(ConfigurationException):
            pipeline.validate_config(invalid_config)

    def test_config_validation_missing_tasks(self):
        """Test validation with missing tasks."""
        invalid_config = {}

        pipeline = Pipeline()
        with pytest.raises(ConfigurationException):
            pipeline.validate_config(invalid_config)

    @pytest.mark.asyncio
    async def test_simple_python_task_execution(self):
        """Test execution of simple Python task."""
        config = {
            "tasks": {
                "simple_task": {
                    "type": "python",
                    "code": "def execute(inputs): return {'doubled': inputs['value'] * 2}",
                    "required_inputs": ["value"]
                }
            }
        }

        pipeline = Pipeline(config)
        results = await pipeline.execute(inputs={'value': 21})

        assert len(results) == 1
        assert 'simple_task' in results
        result = results['simple_task']
        assert result.status.value == 'completed'
        assert result.output == {'doubled': 42}

    @pytest.mark.asyncio
    async def test_sequential_execution(self):
        """Test sequential task execution."""
        config = {
            "execution_mode": "sequential",
            "tasks": {
                "task1": {
                    "type": "python",
                    "code": "def execute(inputs): return {'step1': inputs['value'] + 1}",
                    "required_inputs": ["value"]
                },
                "task2": {
                    "type": "python",
                    "dependencies": ["task1"],
                    "code": "def execute(inputs): return {'step2': inputs['task1']['step1'] * 2}",
                    "input_mapping": {"task1": "task1"}
                }
            }
        }

        pipeline = Pipeline(config)
        results = await pipeline.execute(inputs={'value': 5})

        assert len(results) == 2
        assert results['task1'].output == {'step1': 6}
        assert results['task2'].output == {'step2': 12}

    @pytest.mark.asyncio
    async def test_mock_llm_task(self):
        """Test mock LLM task execution."""
        config = {
            "tasks": {
                "llm_task": {
                    "type": "llm",
                    "provider": "mock",
                    "prompt_template": "Analyze this: {text}",
                    "required_inputs": ["text"]
                }
            }
        }

        pipeline = Pipeline(config)
        results = await pipeline.execute(inputs={'text': 'test input'})

        assert len(results) == 1
        result = results['llm_task']
        assert result.status.value == 'completed'
        assert isinstance(result.output, str)
        assert len(result.output) > 0  # Just verify we got some output from the mock LLM


if __name__ == "__main__":
    pytest.main([__file__])