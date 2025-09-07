"""
Progress notification implementations.
"""

import asyncio
import json
import logging
from typing import List, Callable, Any, Dict, Optional
from datetime import datetime

try:
    from ..common.interfaces import IProgressNotifier, PipelineEvent
except ImportError:
    from src.common.interfaces import IProgressNotifier, PipelineEvent


class ConsoleNotifier(IProgressNotifier):
    """Console-based progress notifier."""

    def __init__(self, verbose: bool = True):
        self.verbose = verbose
        self.logger = logging.getLogger(__name__)

    async def notify(self, event: PipelineEvent) -> None:
        """Print progress to console."""
        timestamp = event.timestamp.strftime("%H:%M:%S.%f")[:-3]

        if event.event_type == "pipeline_started":
            print(f"[{timestamp}] 🚀 Pipeline {event.pipeline_id} started")
            if self.verbose and event.data:
                print(f"    Initial inputs: {event.data.get('initial_inputs', {})}")

        elif event.event_type == "task_started":
            print(f"[{timestamp}] ⏳ Task '{event.task_id}' started")
            if self.verbose and event.data:
                task_type = event.data.get('config', {}).get('type', 'unknown')
                print(f"    Type: {task_type}")

        elif event.event_type == "task_completed":
            status = event.data.get('status', 'unknown')
            exec_time = event.data.get('execution_time', 0)
            print(f"[{timestamp}] ✅ Task '{event.task_id}' completed ({exec_time:.2f}s)")
            if self.verbose and event.data.get('output'):
                output_preview = str(event.data['output'])[:100]
                if len(str(event.data['output'])) > 100:
                    output_preview += "..."
                print(f"    Output: {output_preview}")

        elif event.event_type == "task_failed":
            print(f"[{timestamp}] ❌ Task '{event.task_id}' failed")
            if event.data and event.data.get('error'):
                print(f"    Error: {event.data['error']}")

        elif event.event_type == "pipeline_completed":
            print(f"[{timestamp}] 🎉 Pipeline {event.pipeline_id} completed successfully")
            if self.verbose and event.data:
                results = event.data.get('results', {})
                completed_tasks = sum(1 for r in results.values()
                                      if r.get('status') == 'completed')
                print(f"    Tasks completed: {completed_tasks}/{len(results)}")

        elif event.event_type == "pipeline_failed":
            print(f"[{timestamp}] 💥 Pipeline {event.pipeline_id} failed")
            if event.data and event.data.get('error'):
                print(f"    Error: {event.data['error']}")


class CallbackNotifier(IProgressNotifier):
    """Callback-based progress notifier."""

    def __init__(self, callback: Callable[[PipelineEvent], None]):
        self.callback = callback

    async def notify(self, event: PipelineEvent) -> None:
        """Call the registered callback function."""
        try:
            if asyncio.iscoroutinefunction(self.callback):
                await self.callback(event)
            else:
                self.callback(event)
        except Exception as e:
            logging.error(f"Callback notification failed: {str(e)}")


class WebhookNotifier(IProgressNotifier):
    """Webhook-based progress notifier."""

    def __init__(self, webhook_url: str, headers: Optional[Dict[str, str]] = None):
        self.webhook_url = webhook_url
        self.headers = headers or {'Content-Type': 'application/json'}

    async def notify(self, event: PipelineEvent) -> None:
        """Send progress to webhook endpoint."""
        try:
            import aiohttp

            payload = {
                'event_type': event.event_type,
                'pipeline_id': event.pipeline_id,
                'task_id': event.task_id,
                'timestamp': event.timestamp.isoformat(),
                'data': event.data
            }

            async with aiohttp.ClientSession() as session:
                async with session.post(
                        self.webhook_url,
                        json=payload,
                        headers=self.headers,
                        timeout=aiohttp.ClientTimeout(total=10)
                ) as response:
                    if response.status >= 400:
                        logging.warning(
                            f"Webhook notification failed with status {response.status}"
                        )

        except Exception as e:
            logging.error(f"Webhook notification failed: {str(e)}")


class FileNotifier(IProgressNotifier):
    """File-based progress notifier."""

    def __init__(self, file_path: str, append: bool = True):
        self.file_path = file_path
        self.mode = 'a' if append else 'w'

    async def notify(self, event: PipelineEvent) -> None:
        """Write progress to file."""
        try:
            log_entry = {
                'timestamp': event.timestamp.isoformat(),
                'event_type': event.event_type,
                'pipeline_id': event.pipeline_id,
                'task_id': event.task_id,
                'data': event.data
            }

            # Write to file in a thread to avoid blocking
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._write_to_file, log_entry)

        except Exception as e:
            logging.error(f"File notification failed: {str(e)}")

    def _write_to_file(self, log_entry: Dict[str, Any]) -> None:
        """Write log entry to file."""
        with open(self.file_path, self.mode) as f:
            f.write(json.dumps(log_entry, default=self._json_serializer) + '\n')
            f.flush()

    def _json_serializer(self, obj):
        """Custom JSON serializer for non-serializable objects."""
        if hasattr(obj, 'value'):  # Handle enums
            return obj.value
        elif hasattr(obj, '__dict__'):  # Handle objects with __dict__
            return obj.__dict__
        else:
            return str(obj)


class CompositeNotifier(IProgressNotifier):
    """Composite notifier that sends to multiple notifiers."""

    def __init__(self, notifiers: List[IProgressNotifier]):
        self.notifiers = notifiers

    async def notify(self, event: PipelineEvent) -> None:
        """Send notification to all registered notifiers."""
        tasks = [notifier.notify(event) for notifier in self.notifiers]
        # Use gather with return_exceptions to prevent one failure from stopping others
        await asyncio.gather(*tasks, return_exceptions=True)

    def add_notifier(self, notifier: IProgressNotifier) -> None:
        """Add a new notifier."""
        self.notifiers.append(notifier)

    def remove_notifier(self, notifier: IProgressNotifier) -> None:
        """Remove a notifier."""
        if notifier in self.notifiers:
            self.notifiers.remove(notifier)


class BufferedNotifier(IProgressNotifier):
    """Buffered notifier that batches notifications."""

    def __init__(
            self,
            underlying_notifier: IProgressNotifier,
            buffer_size: int = 10,
            flush_interval: float = 5.0
    ):
        self.underlying_notifier = underlying_notifier
        self.buffer_size = buffer_size
        self.flush_interval = flush_interval
        self.buffer: List[PipelineEvent] = []
        self.last_flush = datetime.now()
        self._lock = asyncio.Lock()

    async def notify(self, event: PipelineEvent) -> None:
        """Buffer notification and flush when needed."""
        async with self._lock:
            self.buffer.append(event)

            # Check if we need to flush
            should_flush = (
                    len(self.buffer) >= self.buffer_size or
                    (datetime.now() - self.last_flush).total_seconds() >= self.flush_interval or
                    event.event_type in ['pipeline_completed', 'pipeline_failed']
            )

            if should_flush:
                await self._flush_buffer()

    async def _flush_buffer(self) -> None:
        """Flush the buffer to the underlying notifier."""
        if not self.buffer:
            return

        # Send all buffered events
        for event in self.buffer:
            try:
                await self.underlying_notifier.notify(event)
            except Exception as e:
                logging.error(f"Buffered notification failed: {str(e)}")

        # Clear buffer and update flush time
        self.buffer.clear()
        self.last_flush = datetime.now()

    async def flush(self) -> None:
        """Manually flush the buffer."""
        async with self._lock:
            await self._flush_buffer()