"""Unit tests for order_event_hub.py"""

import pytest
import queue
import time
import threading

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from order_event_hub import OrderEventHub, build_order_update_event


class TestOrderEventHub:
    def setup_method(self):
        self.hub = OrderEventHub()

    def test_subscribe_returns_queue(self):
        subscriber = self.hub.subscribe(user_id=1)
        assert isinstance(subscriber, queue.Queue)

    def test_subscribe_with_custom_maxsize(self):
        subscriber = self.hub.subscribe(user_id=1, maxsize=5)
        assert subscriber.maxsize == 5

    def test_publish_delivers_event_to_subscriber(self):
        subscriber = self.hub.subscribe(user_id=1)
        event = {"type": "test", "data": "hello"}
        self.hub.publish(user_id=1, event=event)
        received = subscriber.get_nowait()
        assert received == event

    def test_publish_to_multiple_subscribers(self):
        sub1 = self.hub.subscribe(user_id=1)
        sub2 = self.hub.subscribe(user_id=1)
        event = {"type": "test"}
        self.hub.publish(user_id=1, event=event)
        assert sub1.get_nowait() == event
        assert sub2.get_nowait() == event

    def test_publish_different_users_isolated(self):
        sub1 = self.hub.subscribe(user_id=1)
        sub2 = self.hub.subscribe(user_id=2)
        event = {"type": "for_user_1"}
        self.hub.publish(user_id=1, event=event)
        assert sub1.get_nowait() == event
        assert sub2.empty()

    def test_unsubscribe_removes_subscriber(self):
        subscriber = self.hub.subscribe(user_id=1)
        self.hub.unsubscribe(user_id=1, subscriber=subscriber)
        event = {"type": "test"}
        self.hub.publish(user_id=1, event=event)
        assert subscriber.empty()

    def test_unsubscribe_nonexistent_user_does_not_raise(self):
        subscriber = self.hub.subscribe(user_id=1)
        # Should not raise
        self.hub.unsubscribe(user_id=999, subscriber=subscriber)

    def test_unsubscribe_last_subscriber_cleans_up(self):
        subscriber = self.hub.subscribe(user_id=1)
        self.hub.unsubscribe(user_id=1, subscriber=subscriber)
        assert 1 not in self.hub._subscribers

    def test_publish_to_full_queue_drops_oldest(self):
        subscriber = self.hub.subscribe(user_id=1, maxsize=2)
        self.hub.publish(user_id=1, event={"seq": 1})
        self.hub.publish(user_id=1, event={"seq": 2})
        self.hub.publish(user_id=1, event={"seq": 3})
        # After overflow, oldest should be dropped
        items = []
        while not subscriber.empty():
            items.append(subscriber.get_nowait())
        assert {"seq": 3} in items
        assert len(items) == 2

    def test_publish_no_subscribers_does_not_raise(self):
        # Should not raise
        self.hub.publish(user_id=999, event={"type": "noop"})

    def test_thread_safety_concurrent_publish_subscribe(self):
        results = []

        def subscriber_thread():
            sub = self.hub.subscribe(user_id=1)
            for _ in range(10):
                try:
                    item = sub.get(timeout=1)
                    results.append(item)
                except queue.Empty:
                    break

        def publisher_thread():
            for i in range(10):
                self.hub.publish(user_id=1, event={"seq": i})
                time.sleep(0.01)

        t1 = threading.Thread(target=subscriber_thread)
        t2 = threading.Thread(target=publisher_thread)
        t1.start()
        time.sleep(0.05)  # Ensure subscriber is registered
        t2.start()
        t1.join(timeout=5)
        t2.join(timeout=5)
        assert len(results) == 10


class TestBuildOrderUpdateEvent:
    def test_returns_correct_structure(self):
        order = {"id": "123", "status": "paid"}
        event = build_order_update_event(order, source="payment")
        assert event["type"] == "order.updated"
        assert event["source"] == "payment"
        assert event["order"] == order
        assert "timestamp" in event

    def test_default_source_is_unknown(self):
        event = build_order_update_event({})
        assert event["source"] == "unknown"

    def test_timestamp_is_milliseconds(self):
        before = int(time.time() * 1000)
        event = build_order_update_event({})
        after = int(time.time() * 1000)
        assert before <= event["timestamp"] <= after
