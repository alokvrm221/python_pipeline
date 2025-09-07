

# !/usr/bin/env python3
"""
Standalone demo of synchronous pipeline execution.
This shows how to use execute_pipeline_sync() in a non-async context.
"""

import sys
import os

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from pipeline import execute_pipeline_sync, Pipeline


def main():
    """Demonstrate synchronous pipeline execution."""
    print("=" * 60)
    print("SYNCHRONOUS PIPELINE EXECUTION DEMO")
    print("=" * 60)

    print("\nThis demonstrates execute_pipeline_sync() in a non-async context.")
    print("Perfect for scripts, batch jobs, or non-async applications.\n")

    # Method 1: Using the convenience function
    print("Method 1: Using execute_pipeline_sync() convenience function")
    print("-" * 50)

    inputs = {'raw_data': [1, 2, 3, 4, 5]}

    results = execute_pipeline_sync(
        config='simple_demo.json',
        inputs=inputs,
        verbose=True
    )

    print(f"\n✅ Completed {len(results)} tasks synchronously")
    for task_id, result in results.items():
        print(f"   {task_id}: {result.status.value} ({result.execution_time:.3f}s)")

    # Method 2: Using Pipeline class with execute_sync()
    print("\n\nMethod 2: Using Pipeline.execute_sync() method")
    print("-" * 50)

    pipeline = Pipeline('simple_demo.json')
    results2 = pipeline.execute_sync(
        inputs={'raw_data': [10, 20, 30]},
        verbose=True
    )

    print(f"\n✅ Completed {len(results2)} tasks using Pipeline.execute_sync()")
    for task_id, result in results2.items():
        print(f"   {task_id}: {result.status.value} ({result.execution_time:.3f}s)")

    print("\n" + "=" * 60)
    print("SYNCHRONOUS EXECUTION DEMO COMPLETE")
    print("Both methods work perfectly in non-async contexts!")
    print("=" * 60)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"Demo failed: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)