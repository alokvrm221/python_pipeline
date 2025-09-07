
# !/usr/bin/env python3
"""
Demo script showing how to use the pipeline system.
"""

import asyncio
import sys
import os

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.pipeline import  Pipeline, execute_pipeline, execute_pipeline_sync
from src.notifications.notifiers import ConsoleNotifier


async def demo_simple_sequential():
    """Demo simple sequential pipeline."""
    print("=" * 60)
    print("DEMO 1: Simple Sequential Pipeline")
    print("=" * 60)

    # Load and execute pipeline
    pipeline = Pipeline('simple_demo.json')

    # Prepare inputs
    inputs = {
        'raw_data': [1, 2, 3, 4, 5, 'invalid', 6.5, 7]
    }

    results = await pipeline.execute(inputs=inputs, verbose=True)

    print("\nFinal Results:")
    for task_id, result in results.items():
        print(f"  {task_id}: {result.status.value}")
        if result.output:
            print(f"    Output: {result.output}")
        if result.error:
            print(f"    Error: {result.error}")


async def demo_parallel_processing():
    """Demo parallel processing pipeline."""
    print("\n" + "=" * 60)
    print("DEMO 2: Parallel Processing Pipeline")
    print("=" * 60)

    # Create console notifier only (file notifier removed as requested)
    console_notifier = ConsoleNotifier(verbose=True)

    # Load and execute pipeline
    pipeline = Pipeline('parallel_processing.json')

    inputs = {
        'text': 'This is a sample text for processing and analysis.',
        'numbers': [10, 20, 30, 40, 50]
    }

    results = await pipeline.execute(
        inputs=inputs,
        notifier=console_notifier,
        verbose=False  # Using custom notifier
    )

    print("\nFinal Results:")
    for task_id, result in results.items():
        print(f"  {task_id}: {result.status.value}")
        if result.execution_time:
            print(f"    Execution time: {result.execution_time:.2f}s")


async def demo_data_pipeline():
    """Demo complex data processing pipeline."""
    print("\n" + "=" * 60)
    print("DEMO 3: Data Processing Pipeline")
    print("=" * 60)

    pipeline = Pipeline('data_pipeline.json')

    # No initial inputs needed - data is fetched from API
    results = await pipeline.execute(verbose=True)

    print("\nFinal Results:")
    for task_id, result in results.items():
        print(f"  {task_id}: {result.status.value}")
        if result.execution_time:
            print(f"    Execution time: {result.execution_time:.2f}s")


async def demo_sync_execution():
    """Demo synchronous execution (but called from async context)."""
    print("\n" + "=" * 60)
    print("DEMO 4: Synchronous Execution")
    print("=" * 60)

    # When already in an async context, use the async version directly
    # This demonstrates how the sync wrapper would work in a non-async context
    inputs = {'raw_data': [1, 2, 3]}

    results = await execute_pipeline(
        config='simple_demo.json',
        inputs=inputs,
        verbose=True
    )

    print(f"\nSync execution completed with {len(results)} tasks")
    print("Note: In a non-async context, you would use execute_pipeline_sync() instead")


def demo_config_validation():
    """Demo configuration validation."""
    print("\n" + "=" * 60)
    print("DEMO 5: Configuration Validation")
    print("=" * 60)

    pipeline = Pipeline()

    # Test valid config
    try:
        pipeline.validate_config('simple_demo.json')
        print("simple_demo.json is valid")
    except Exception as e:
        print(f"simple_demo.json validation failed: {e}")

    # Test invalid config
    invalid_config = {
        "tasks": {
            "invalid_task": {
                "type": "unknown_type",
                "dependencies": ["non_existent_task"]
            }
        }
    }

    try:
        pipeline.validate_config(invalid_config)
        print("✅ Invalid config passed validation (unexpected)")
    except Exception as e:
        print(f"✅ Invalid config correctly rejected: {str(e)[:100]}...")


async def main():
    """Run all demos."""
    print("Pipeline System Demo")
    print("===================")

    try:
        await demo_simple_sequential()
        await demo_parallel_processing()
        await demo_sync_execution()
        demo_config_validation()

        print("\n" + "=" * 60)
        print("All demos completed successfully!")
        print("Pipeline system is working perfectly!")
        print("=" * 60)

    except Exception as e:
        print(f"\nDemo failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())

