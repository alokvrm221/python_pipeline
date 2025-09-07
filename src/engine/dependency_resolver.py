"""
Dependency resolution for pipeline tasks.
"""

from typing import Dict, List, Set, Any
from collections import defaultdict, deque

try:
    from ..common.exceptions import DependencyException
except ImportError:
    from src.common.exceptions import DependencyException


class DependencyResolver:
    """Resolves task dependencies and determines execution order."""

    def __init__(self):
        self.tasks: Dict[str, Dict[str, Any]] = {}
        self.dependencies: Dict[str, List[str]] = {}
        self.dependents: Dict[str, List[str]] = defaultdict(list)

    def add_task(self, task_id: str, task_config: Dict[str, Any]) -> None:
        """Add a task with its configuration."""
        self.tasks[task_id] = task_config
        dependencies = task_config.get('dependencies', [])
        self.dependencies[task_id] = dependencies

        # Build reverse dependency mapping
        for dep in dependencies:
            self.dependents[dep].append(task_id)

    def validate_dependencies(self) -> None:
        """Validate that all dependencies exist and there are no cycles."""
        # Check if all dependencies exist
        for task_id, deps in self.dependencies.items():
            for dep in deps:
                if dep not in self.tasks:
                    raise DependencyException(
                        f"Task '{task_id}' depends on non-existent task '{dep}'"
                    )

        # Check for circular dependencies
        self._check_circular_dependencies()

    def _check_circular_dependencies(self) -> None:
        """Check for circular dependencies using DFS."""
        visited = set()
        rec_stack = set()

        def dfs(task_id: str) -> bool:
            visited.add(task_id)
            rec_stack.add(task_id)

            for dep in self.dependencies.get(task_id, []):
                if dep not in visited:
                    if dfs(dep):
                        return True
                elif dep in rec_stack:
                    raise DependencyException(
                        f"Circular dependency detected involving task '{task_id}' and '{dep}'"
                    )

            rec_stack.remove(task_id)
            return False

        for task_id in self.tasks:
            if task_id not in visited:
                dfs(task_id)

    def get_execution_order(self) -> List[str]:
        """Get topologically sorted execution order."""
        # Kahn's algorithm for topological sorting
        in_degree = {task_id: len(deps) for task_id, deps in self.dependencies.items()}
        queue = deque([task_id for task_id, degree in in_degree.items() if degree == 0])
        execution_order = []

        while queue:
            current = queue.popleft()
            execution_order.append(current)

            for dependent in self.dependents[current]:
                in_degree[dependent] -= 1
                if in_degree[dependent] == 0:
                    queue.append(dependent)

        if len(execution_order) != len(self.tasks):
            raise DependencyException("Circular dependency detected in task graph")

        return execution_order

    def get_parallel_groups(self) -> List[List[str]]:
        """Get groups of tasks that can be executed in parallel."""
        execution_order = self.get_execution_order()
        parallel_groups = []
        remaining_tasks = set(execution_order)

        while remaining_tasks:
            # Find tasks with no remaining dependencies
            ready_tasks = []
            for task_id in remaining_tasks:
                deps = self.dependencies.get(task_id, [])
                if all(dep not in remaining_tasks for dep in deps):
                    ready_tasks.append(task_id)

            if not ready_tasks:
                raise DependencyException("Unable to resolve dependencies")

            parallel_groups.append(ready_tasks)
            remaining_tasks -= set(ready_tasks)

        return parallel_groups

    def get_task_dependencies(self, task_id: str) -> List[str]:
        """Get direct dependencies for a specific task."""
        return self.dependencies.get(task_id, [])

    def get_task_dependents(self, task_id: str) -> List[str]:
        """Get tasks that depend on the specified task."""
        return self.dependents.get(task_id, [])


