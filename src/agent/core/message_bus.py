"""
Internal message bus for component communication.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any, Callable, Dict, List, Set

from shared.protocol import Envelope, MessageType


class MessageBus:
    """Simple pub/sub message bus for internal component communication."""

    def __init__(self):
        self._subscribers: Dict[MessageType, Set[Callable]] = defaultdict(set)
        self._wildcard_subscribers: Set[Callable] = set()
        self._history: List[Envelope] = []
        self._max_history = 1000

    def subscribe(self, msg_type: MessageType, handler: Callable[[Envelope], Any]):
        """Subscribe to a message type."""
        self._subscribers[msg_type].add(handler)

    def subscribe_all(self, handler: Callable[[Envelope], Any]):
        """Subscribe to all messages."""
        self._wildcard_subscribers.add(handler)

    def unsubscribe(self, msg_type: MessageType, handler: Callable[[Envelope], Any]):
        """Unsubscribe from a message type."""
        self._subscribers[msg_type].discard(handler)

    def unsubscribe_all(self, handler: Callable[[Envelope], Any]):
        """Unsubscribe from all messages."""
        self._wildcard_subscribers.discard(handler)

    async def publish(self, envelope: Envelope):
        """Publish a message to all subscribers."""
        # Record in history
        self._history.append(envelope)
        if len(self._history) > self._max_history:
            self._history.pop(0)

        # Call specific subscribers
        for handler in self._subscribers.get(envelope.msg_type, set()):
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(envelope)
                else:
                    handler(envelope)
            except Exception as e:
                print(f"Handler error for {envelope.msg_type}: {e}")

        # Call wildcard subscribers
        for handler in self._wildcard_subscribers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    await handler(envelope)
                else:
                    handler(envelope)
            except Exception as e:
                print(f"Wildcard handler error: {e}")

    def get_history(self, msg_type: MessageType = None, limit: int = 100) -> List[Envelope]:
        """Get message history."""
        if msg_type:
            return [e for e in self._history if e.msg_type == msg_type][-limit:]
        return self._history[-limit:]

    def clear_history(self):
        """Clear message history."""
        self._history.clear()