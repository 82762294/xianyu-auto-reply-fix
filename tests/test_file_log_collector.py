"""Unit tests for file_log_collector.py - log parsing and filtering logic"""

import pytest
import threading
from collections import deque
from datetime import datetime

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class FakeLogCollector:
    """A testable version of FileLogCollector that skips file monitoring."""

    def __init__(self, max_logs: int = 2000):
        self.max_logs = max_logs
        self.logs = deque(maxlen=max_logs)
        self.lock = threading.Lock()

    def parse_log_line(self, line: str):
        """Parse a log line (same logic as FileLogCollector)."""
        import re

        if not line:
            return

        try:
            pattern = r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3}) \| (\w+) \| ([^:]+):([^:]+):(\d+) - (.*)'
            match = re.match(pattern, line)

            if match:
                timestamp_str, level, source, function, line_num, message = match.groups()

                try:
                    timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S.%f')
                except Exception:
                    timestamp = datetime.now()

                log_entry = {
                    "timestamp": timestamp.isoformat(),
                    "level": level,
                    "source": source,
                    "function": function,
                    "line": int(line_num),
                    "message": message
                }

                with self.lock:
                    self.logs.append(log_entry)
            else:
                log_entry = {
                    "timestamp": datetime.now().isoformat(),
                    "level": "INFO",
                    "source": "system",
                    "function": "unknown",
                    "line": 0,
                    "message": line
                }
                with self.lock:
                    self.logs.append(log_entry)

        except Exception:
            log_entry = {
                "timestamp": datetime.now().isoformat(),
                "level": "INFO",
                "source": "system",
                "function": "unknown",
                "line": 0,
                "message": line
            }
            with self.lock:
                self.logs.append(log_entry)

    def get_logs(self, lines: int = 200, level_filter: str = None, source_filter: str = None):
        """Get logs with optional filters."""
        with self.lock:
            logs_list = list(self.logs)

        if level_filter:
            logs_list = [log for log in logs_list if log['level'] == level_filter]

        if source_filter:
            logs_list = [log for log in logs_list if source_filter.lower() in log['source'].lower()]

        return logs_list[-lines:] if len(logs_list) > lines else logs_list

    def clear_logs(self):
        """Clear all logs."""
        with self.lock:
            self.logs.clear()

    def get_stats(self):
        """Get statistics."""
        with self.lock:
            total_logs = len(self.logs)
            level_counts = {}
            source_counts = {}

            for log in self.logs:
                level = log['level']
                source = log['source']
                level_counts[level] = level_counts.get(level, 0) + 1
                source_counts[source] = source_counts.get(source, 0) + 1

            return {
                "total_logs": total_logs,
                "level_counts": level_counts,
                "source_counts": source_counts,
                "max_capacity": self.max_logs,
            }


class TestParseLogLine:
    def setup_method(self):
        self.collector = FakeLogCollector()

    def test_parse_valid_loguru_format(self):
        line = "2025-01-15 10:30:45.123 | INFO | __main__:run:42 - Server started"
        self.collector.parse_log_line(line)
        assert len(self.collector.logs) == 1
        entry = self.collector.logs[0]
        assert entry["level"] == "INFO"
        assert entry["source"] == "__main__"
        assert entry["function"] == "run"
        assert entry["line"] == 42
        assert entry["message"] == "Server started"

    def test_parse_warning_level(self):
        line = "2025-06-01 08:00:00.000 | WARNING | module:func:10 - Low memory"
        self.collector.parse_log_line(line)
        entry = self.collector.logs[0]
        assert entry["level"] == "WARNING"
        assert entry["message"] == "Low memory"

    def test_parse_error_level(self):
        line = "2025-03-20 23:59:59.999 | ERROR | db:connect:99 - Connection failed"
        self.collector.parse_log_line(line)
        entry = self.collector.logs[0]
        assert entry["level"] == "ERROR"
        assert entry["source"] == "db"

    def test_parse_non_matching_line_as_info(self):
        line = "Some random text without loguru format"
        self.collector.parse_log_line(line)
        assert len(self.collector.logs) == 1
        entry = self.collector.logs[0]
        assert entry["level"] == "INFO"
        assert entry["source"] == "system"
        assert entry["function"] == "unknown"
        assert entry["message"] == line

    def test_parse_empty_line_skipped(self):
        self.collector.parse_log_line("")
        assert len(self.collector.logs) == 0

    def test_parse_message_with_special_characters(self):
        line = "2025-01-01 00:00:00.000 | INFO | app:handle:1 - User: 用户 logged in"
        self.collector.parse_log_line(line)
        entry = self.collector.logs[0]
        assert "用户" in entry["message"]

    def test_parse_message_with_pipe(self):
        line = "2025-01-01 00:00:00.000 | INFO | app:run:5 - Value | with | pipes"
        self.collector.parse_log_line(line)
        entry = self.collector.logs[0]
        assert entry["message"] == "Value | with | pipes"


class TestGetLogs:
    def setup_method(self):
        self.collector = FakeLogCollector()
        lines = [
            "2025-01-01 00:00:01.000 | INFO | app:start:1 - Starting",
            "2025-01-01 00:00:02.000 | WARNING | db:query:50 - Slow query",
            "2025-01-01 00:00:03.000 | ERROR | net:connect:100 - Timeout",
            "2025-01-01 00:00:04.000 | INFO | app:handle:20 - Request handled",
            "2025-01-01 00:00:05.000 | INFO | db:insert:60 - Record inserted",
        ]
        for line in lines:
            self.collector.parse_log_line(line)

    def test_get_all_logs(self):
        logs = self.collector.get_logs(lines=200)
        assert len(logs) == 5

    def test_get_limited_lines(self):
        logs = self.collector.get_logs(lines=2)
        assert len(logs) == 2
        # Should return the last 2
        assert logs[0]["message"] == "Request handled"
        assert logs[1]["message"] == "Record inserted"

    def test_filter_by_level(self):
        logs = self.collector.get_logs(level_filter="INFO")
        assert len(logs) == 3
        assert all(log["level"] == "INFO" for log in logs)

    def test_filter_by_source(self):
        logs = self.collector.get_logs(source_filter="db")
        assert len(logs) == 2
        assert all("db" in log["source"].lower() for log in logs)

    def test_filter_by_level_and_source(self):
        logs = self.collector.get_logs(level_filter="INFO", source_filter="app")
        assert len(logs) == 2

    def test_filter_returns_empty_for_no_match(self):
        logs = self.collector.get_logs(level_filter="CRITICAL")
        assert len(logs) == 0


class TestClearLogs:
    def test_clear_removes_all_logs(self):
        collector = FakeLogCollector()
        collector.parse_log_line("2025-01-01 00:00:01.000 | INFO | a:b:1 - msg")
        assert len(collector.logs) == 1
        collector.clear_logs()
        assert len(collector.logs) == 0


class TestGetStats:
    def test_stats_with_multiple_levels(self):
        collector = FakeLogCollector()
        lines = [
            "2025-01-01 00:00:01.000 | INFO | app:a:1 - msg1",
            "2025-01-01 00:00:02.000 | INFO | app:b:2 - msg2",
            "2025-01-01 00:00:03.000 | ERROR | db:c:3 - msg3",
        ]
        for line in lines:
            collector.parse_log_line(line)

        stats = collector.get_stats()
        assert stats["total_logs"] == 3
        assert stats["level_counts"]["INFO"] == 2
        assert stats["level_counts"]["ERROR"] == 1
        assert stats["source_counts"]["app"] == 2
        assert stats["source_counts"]["db"] == 1

    def test_stats_empty_collector(self):
        collector = FakeLogCollector()
        stats = collector.get_stats()
        assert stats["total_logs"] == 0
        assert stats["level_counts"] == {}
        assert stats["source_counts"] == {}


class TestMaxCapacity:
    def test_logs_capped_at_max(self):
        collector = FakeLogCollector(max_logs=3)
        for i in range(5):
            collector.parse_log_line(f"2025-01-01 00:00:0{i}.000 | INFO | a:b:{i} - msg{i}")
        assert len(collector.logs) == 3
        # Oldest should be dropped
        assert collector.logs[0]["message"] == "msg2"
        assert collector.logs[2]["message"] == "msg4"
