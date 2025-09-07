
"""
Configuration validation implementation.
"""

import json
from typing import Dict, Any, List, Tuple
import jsonschema

try:
    from ..common.interfaces import IConfigValidator
    from ..common.exceptions import ValidationException
    from .schema import PIPELINE_SCHEMA
except ImportError:
    from src.common.interfaces import IConfigValidator
    from src.common.exceptions import ValidationException
    from src.config.schema import PIPELINE_SCHEMA


class ConfigValidator(IConfigValidator):
    """JSON schema-based configuration validator."""

    def __init__(self):
        self.schema = PIPELINE_SCHEMA
        self.validator = jsonschema.Draft7Validator(self.schema)

    def validate(self, config: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """Validate configuration and return (is_valid, error_messages)."""
        errors = []

        try:
            # Schema validation
            schema_errors = list(self.validator.iter_errors(config))
            for error in schema_errors:
                path = " -> ".join(str(p) for p in error.absolute_path)
                if path:
                    errors.append(f"At '{path}': {error.message}")
                else:
                    errors.append(error.message)

            # Additional business logic validation
            if not schema_errors:  # Only do business validation if schema is valid
                business_errors = self._validate_business_logic(config)
                errors.extend(business_errors)

        except Exception as e:
            errors.append(f"Validation error: {str(e)}")

        return len(errors) == 0, errors

    def _validate_business_logic(self, config: Dict[str, Any]) -> List[str]:
        """Validate business logic rules."""
        errors = []
        tasks = config.get('tasks', {})

        # Validate task dependencies
        for task_id, task_config in tasks.items():
            dependencies = task_config.get('dependencies', [])

            # Check if dependencies exist
            for dep in dependencies:
                if dep not in tasks:
                    errors.append(f"Task '{task_id}' depends on non-existent task '{dep}'")

            # Check for self-dependency
            if task_id in dependencies:
                errors.append(f"Task '{task_id}' cannot depend on itself")

        # Check for circular dependencies
        circular_deps = self._find_circular_dependencies(tasks)
        if circular_deps:
            errors.append(f"Circular dependencies detected: {' -> '.join(circular_deps)}")

        # Note: Input/output mapping validation is skipped at config time
        # because initial pipeline inputs are not known during configuration validation.
        # The pipeline engine will validate inputs at runtime when they're actually available.

        return errors

    def _find_circular_dependencies(self, tasks: Dict[str, Dict[str, Any]]) -> List[str]:
        """Find circular dependencies using DFS."""
        visited = set()
        rec_stack = set()
        path = []

        def dfs(task_id: str) -> bool:
            if task_id in rec_stack:
                # Found a cycle, return the cycle path
                cycle_start = path.index(task_id)
                return path[cycle_start:] + [task_id]

            if task_id in visited:
                return False

            visited.add(task_id)
            rec_stack.add(task_id)
            path.append(task_id)

            dependencies = tasks.get(task_id, {}).get('dependencies', [])
            for dep in dependencies:
                if dep in tasks:  # Only check existing tasks
                    cycle = dfs(dep)
                    if cycle:
                        return cycle

            rec_stack.remove(task_id)
            path.pop()
            return False

        for task_id in tasks:
            if task_id not in visited:
                cycle = dfs(task_id)
                if cycle:
                    return cycle

        return []

    def _get_available_context_keys(self, task_id: str, tasks: Dict[str, Dict[str, Any]]) -> List[str]:
        """Get available context keys for a task."""
        available_keys = []

        # Add dependency task IDs as available keys
        dependencies = tasks.get(task_id, {}).get('dependencies', [])
        available_keys.extend(dependencies)

        # Add output mappings from dependency tasks
        for dep_id in dependencies:
            dep_config = tasks.get(dep_id, {})
            output_mapping = dep_config.get('output_mapping', {})
            available_keys.extend(output_mapping.keys())

        # Note: We can't validate initial pipeline inputs here since they're not known at config validation time
        # The pipeline engine will handle this at runtime
        # For now, we'll be more lenient with input mapping validation

        return available_keys


class ConfigLoader:
    """Configuration loader with validation."""

    def __init__(self, validator: IConfigValidator = None):
        self.validator = validator or ConfigValidator()

    def load_from_file(self, file_path: str) -> Dict[str, Any]:
        """Load and validate configuration from JSON file."""
        try:
            with open(file_path, 'r') as f:
                config = json.load(f)

            is_valid, errors = self.validator.validate(config)
            if not is_valid:
                raise ValidationException(f"Configuration validation failed:\n" + "\n".join(errors))

            return config

        except json.JSONDecodeError as e:
            raise ValidationException(f"Invalid JSON in configuration file: {str(e)}")
        except FileNotFoundError:
            raise ValidationException(f"Configuration file not found: {file_path}")
        except Exception as e:
            raise ValidationException(f"Failed to load configuration: {str(e)}")

    def load_from_dict(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Load and validate configuration from dictionary."""
        is_valid, errors = self.validator.validate(config)
        if not is_valid:
            raise ValidationException(f"Configuration validation failed:\n" + "\n".join(errors))

        return config

    def validate_config(self, config: Dict[str, Any]) -> None:
        """Validate configuration and raise exception if invalid."""
        is_valid, errors = self.validator.validate(config)
        if not is_valid:
            raise ValidationException(f"Configuration validation failed:\n" + "\n".join(errors))


