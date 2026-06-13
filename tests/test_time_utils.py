"""Unit tests for utils/time_utils.py"""

import pytest
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.time_utils import (
    DB_DATETIME_FORMAT,
    LOCAL_DATE_FORMAT,
    UTC,
    LOCAL_TIMEZONE,
    get_local_now,
    parse_db_timestamp,
    to_db_utc_string,
    local_date_to_utc_start,
    local_date_to_utc_end_exclusive,
    utc_timestamp_to_local_date_string,
    utc_timestamp_to_local_datetime,
)


class TestGetLocalNow:
    def test_returns_datetime_with_shanghai_timezone(self):
        now = get_local_now()
        assert now.tzinfo == LOCAL_TIMEZONE

    def test_returns_current_time(self):
        before = datetime.now(LOCAL_TIMEZONE)
        now = get_local_now()
        after = datetime.now(LOCAL_TIMEZONE)
        assert before <= now <= after


class TestParseDbTimestamp:
    def test_iso_format_with_utc_z_suffix(self):
        result = parse_db_timestamp("2024-01-15T10:30:00Z")
        assert result is not None
        assert result.tzinfo == UTC
        assert result.hour == 10
        assert result.minute == 30

    def test_iso_format_with_offset(self):
        result = parse_db_timestamp("2024-01-15T18:30:00+08:00")
        assert result is not None
        assert result.tzinfo == UTC
        assert result.hour == 10
        assert result.minute == 30

    def test_db_datetime_format(self):
        result = parse_db_timestamp("2024-01-15 10:30:00")
        assert result is not None
        assert result.tzinfo == UTC
        assert result.year == 2024
        assert result.month == 1
        assert result.day == 15
        assert result.hour == 10

    def test_empty_string_returns_none(self):
        assert parse_db_timestamp("") is None

    def test_none_input_returns_none(self):
        assert parse_db_timestamp(None) is None

    def test_whitespace_only_returns_none(self):
        assert parse_db_timestamp("   ") is None

    def test_invalid_format_returns_none(self):
        assert parse_db_timestamp("not-a-date") is None

    def test_naive_datetime_gets_utc_timezone(self):
        result = parse_db_timestamp("2024-06-01 12:00:00")
        assert result.tzinfo == UTC


class TestToDbUtcString:
    def test_utc_datetime(self):
        dt = datetime(2024, 1, 15, 10, 30, 0, tzinfo=UTC)
        result = to_db_utc_string(dt)
        assert result == "2024-01-15 10:30:00"

    def test_shanghai_datetime_converts_to_utc(self):
        dt = datetime(2024, 1, 15, 18, 30, 0, tzinfo=LOCAL_TIMEZONE)
        result = to_db_utc_string(dt)
        assert result == "2024-01-15 10:30:00"

    def test_naive_datetime_treated_as_local(self):
        dt = datetime(2024, 1, 15, 8, 0, 0)
        result = to_db_utc_string(dt)
        assert result == "2024-01-15 00:00:00"

    def test_output_format_matches_db_format(self):
        dt = datetime(2024, 12, 31, 23, 59, 59, tzinfo=UTC)
        result = to_db_utc_string(dt)
        # Should be parseable with the DB_DATETIME_FORMAT
        parsed = datetime.strptime(result, DB_DATETIME_FORMAT)
        assert parsed.year == 2024
        assert parsed.month == 12


class TestLocalDateToUtcStart:
    def test_valid_date_string(self):
        result = local_date_to_utc_start("2024-01-15")
        assert result is not None
        # 2024-01-15 00:00:00 Shanghai = 2024-01-14 16:00:00 UTC
        assert result == "2024-01-14 16:00:00"

    def test_empty_string_returns_none(self):
        assert local_date_to_utc_start("") is None

    def test_none_returns_none(self):
        assert local_date_to_utc_start(None) is None

    def test_invalid_date_returns_none(self):
        assert local_date_to_utc_start("invalid") is None

    def test_wrong_format_returns_none(self):
        assert local_date_to_utc_start("15/01/2024") is None


class TestLocalDateToUtcEndExclusive:
    def test_valid_date_string(self):
        result = local_date_to_utc_end_exclusive("2024-01-15")
        assert result is not None
        # 2024-01-16 00:00:00 Shanghai = 2024-01-15 16:00:00 UTC
        assert result == "2024-01-15 16:00:00"

    def test_empty_string_returns_none(self):
        assert local_date_to_utc_end_exclusive("") is None

    def test_none_returns_none(self):
        assert local_date_to_utc_end_exclusive(None) is None

    def test_invalid_date_returns_none(self):
        assert local_date_to_utc_end_exclusive("abc") is None

    def test_end_is_one_day_after_start(self):
        start = local_date_to_utc_start("2024-06-15")
        end = local_date_to_utc_end_exclusive("2024-06-15")
        start_dt = datetime.strptime(start, DB_DATETIME_FORMAT)
        end_dt = datetime.strptime(end, DB_DATETIME_FORMAT)
        assert (end_dt - start_dt) == timedelta(days=1)


class TestUtcTimestampToLocalDateString:
    def test_valid_utc_timestamp(self):
        # 2024-01-14 16:00:00 UTC = 2024-01-15 00:00:00 Shanghai
        result = utc_timestamp_to_local_date_string("2024-01-14 16:00:00")
        assert result == "2024-01-15"

    def test_empty_returns_none(self):
        assert utc_timestamp_to_local_date_string("") is None

    def test_invalid_returns_none(self):
        assert utc_timestamp_to_local_date_string("bad") is None


class TestUtcTimestampToLocalDatetime:
    def test_valid_utc_timestamp(self):
        result = utc_timestamp_to_local_datetime("2024-01-15 10:30:00")
        assert result is not None
        assert result.tzinfo == LOCAL_TIMEZONE
        assert result.hour == 18
        assert result.minute == 30

    def test_empty_returns_none(self):
        assert utc_timestamp_to_local_datetime("") is None

    def test_invalid_returns_none(self):
        assert utc_timestamp_to_local_datetime("xyz") is None
