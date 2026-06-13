"""Unit tests for utils/xianyu_utils.py - pure functions and MessagePackDecoder"""

import pytest
import struct
import hashlib
import time

import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# We import specific functions/classes that don't require JS runtime
# The module-level execjs compilation may fail, so we isolate the testable parts
from utils.xianyu_utils import (
    trans_cookies,
    generate_mid,
    generate_uuid,
    generate_device_id,
    generate_sign,
    MessagePackDecoder,
)


class TestTransCookies:
    def test_basic_cookie_string(self):
        result = trans_cookies("key1=value1; key2=value2")
        assert result == {"key1": "value1", "key2": "value2"}

    def test_cookie_with_equals_in_value(self):
        result = trans_cookies("token=abc=def=ghi; name=test")
        assert result == {"token": "abc=def=ghi", "name": "test"}

    def test_single_cookie(self):
        result = trans_cookies("session_id=abc123")
        assert result == {"session_id": "abc123"}

    def test_empty_string_raises_value_error(self):
        with pytest.raises(ValueError, match="cookies不能为空"):
            trans_cookies("")

    def test_none_raises_value_error(self):
        with pytest.raises(ValueError):
            trans_cookies(None)

    def test_cookie_with_empty_value(self):
        result = trans_cookies("key=; other=val")
        assert result == {"key": "", "other": "val"}


class TestGenerateMid:
    def test_returns_string(self):
        result = generate_mid()
        assert isinstance(result, str)

    def test_ends_with_space_zero(self):
        result = generate_mid()
        assert result.endswith(" 0")

    def test_contains_timestamp_portion(self):
        before = int(time.time() * 1000)
        result = generate_mid()
        after = int(time.time() * 1000)
        # Extract the timestamp part (after the random prefix, before " 0")
        numeric_part = result.replace(" 0", "")
        # The timestamp should be in there somewhere
        assert len(numeric_part) >= 13  # At least a millisecond timestamp

    def test_unique_on_consecutive_calls(self):
        results = {generate_mid() for _ in range(100)}
        # Should have many unique values (timestamp changes)
        assert len(results) > 50


class TestGenerateUuid:
    def test_returns_string(self):
        result = generate_uuid()
        assert isinstance(result, str)

    def test_starts_with_dash(self):
        result = generate_uuid()
        assert result.startswith("-")

    def test_ends_with_one(self):
        result = generate_uuid()
        assert result.endswith("1")

    def test_contains_timestamp(self):
        before = int(time.time() * 1000)
        result = generate_uuid()
        after = int(time.time() * 1000)
        ts_str = result[1:-1]  # Remove leading '-' and trailing '1'
        ts = int(ts_str)
        assert before <= ts <= after


class TestGenerateDeviceId:
    def test_returns_string(self):
        result = generate_device_id("user123")
        assert isinstance(result, str)

    def test_ends_with_user_id(self):
        result = generate_device_id("testuser")
        assert result.endswith("-testuser")

    def test_uuid_format_with_dashes(self):
        result = generate_device_id("uid")
        # Remove the trailing "-uid" part
        uuid_part = result.rsplit("-", 1)[0]
        # UUID-like format: 8-4-4-4-12
        parts = uuid_part.split("-")
        assert len(parts) == 5
        assert len(parts[0]) == 8
        assert len(parts[1]) == 4
        assert len(parts[2]) == 4
        assert len(parts[3]) == 4
        assert len(parts[4]) == 12

    def test_position_14_is_always_4(self):
        for _ in range(20):
            result = generate_device_id("x")
            uuid_part = result.rsplit("-", 1)[0]
            # Position 14 in the original 36-char string should be '4'
            assert uuid_part[14] == "4"


class TestGenerateSign:
    def test_returns_md5_hex_string(self):
        result = generate_sign("1000", "mytoken", "somedata")
        assert isinstance(result, str)
        assert len(result) == 32  # MD5 hex length

    def test_deterministic(self):
        r1 = generate_sign("1000", "token", "data")
        r2 = generate_sign("1000", "token", "data")
        assert r1 == r2

    def test_different_inputs_produce_different_sign(self):
        r1 = generate_sign("1000", "token1", "data")
        r2 = generate_sign("1000", "token2", "data")
        assert r1 != r2

    def test_matches_manual_md5(self):
        t, token, data = "12345", "mytoken", "payload"
        app_key = "34839810"
        msg = f"{token}&{t}&{app_key}&{data}"
        expected = hashlib.md5(msg.encode("utf-8")).hexdigest()
        assert generate_sign(t, token, data) == expected


class TestMessagePackDecoder:
    def test_decode_positive_fixint(self):
        # 0x05 encodes integer 5
        decoder = MessagePackDecoder(bytes([0x05]))
        assert decoder.decode() == 5

    def test_decode_negative_fixint(self):
        # 0xff encodes -1
        decoder = MessagePackDecoder(bytes([0xff]))
        assert decoder.decode() == -1

    def test_decode_nil(self):
        decoder = MessagePackDecoder(bytes([0xc0]))
        assert decoder.decode() is None

    def test_decode_false(self):
        decoder = MessagePackDecoder(bytes([0xc2]))
        assert decoder.decode() is False

    def test_decode_true(self):
        decoder = MessagePackDecoder(bytes([0xc3]))
        assert decoder.decode() is True

    def test_decode_uint8(self):
        # 0xcc followed by uint8 value
        decoder = MessagePackDecoder(bytes([0xcc, 0xfe]))
        assert decoder.decode() == 254

    def test_decode_uint16(self):
        data = bytes([0xcd]) + struct.pack(">H", 1000)
        decoder = MessagePackDecoder(data)
        assert decoder.decode() == 1000

    def test_decode_uint32(self):
        data = bytes([0xce]) + struct.pack(">I", 100000)
        decoder = MessagePackDecoder(data)
        assert decoder.decode() == 100000

    def test_decode_uint64(self):
        data = bytes([0xcf]) + struct.pack(">Q", 2**40)
        decoder = MessagePackDecoder(data)
        assert decoder.decode() == 2**40

    def test_decode_int8(self):
        data = bytes([0xd0]) + struct.pack(">b", -50)
        decoder = MessagePackDecoder(data)
        assert decoder.decode() == -50

    def test_decode_int16(self):
        data = bytes([0xd1]) + struct.pack(">h", -1000)
        decoder = MessagePackDecoder(data)
        assert decoder.decode() == -1000

    def test_decode_int32(self):
        data = bytes([0xd2]) + struct.pack(">i", -100000)
        decoder = MessagePackDecoder(data)
        assert decoder.decode() == -100000

    def test_decode_int64(self):
        data = bytes([0xd3]) + struct.pack(">q", -(2**40))
        decoder = MessagePackDecoder(data)
        assert decoder.decode() == -(2**40)

    def test_decode_float32(self):
        data = bytes([0xca]) + struct.pack(">f", 3.14)
        decoder = MessagePackDecoder(data)
        assert abs(decoder.decode() - 3.14) < 0.001

    def test_decode_float64(self):
        data = bytes([0xcb]) + struct.pack(">d", 3.141592653589793)
        decoder = MessagePackDecoder(data)
        assert decoder.decode() == pytest.approx(3.141592653589793)

    def test_decode_fixstr(self):
        # fixstr with length 5: 0xa5 + "hello"
        text = "hello"
        data = bytes([0xa0 | len(text)]) + text.encode("utf-8")
        decoder = MessagePackDecoder(data)
        assert decoder.decode() == "hello"

    def test_decode_str8(self):
        text = "a" * 40
        data = bytes([0xd9, len(text)]) + text.encode("utf-8")
        decoder = MessagePackDecoder(data)
        assert decoder.decode() == text

    def test_decode_fixarray(self):
        # fixarray with 2 elements: [1, 2]
        data = bytes([0x92, 0x01, 0x02])
        decoder = MessagePackDecoder(data)
        assert decoder.decode() == [1, 2]

    def test_decode_fixmap(self):
        # fixmap with 1 entry: {"a": 1}
        data = bytes([0x81, 0xa1]) + b"a" + bytes([0x01])
        decoder = MessagePackDecoder(data)
        assert decoder.decode() == {"a": 1}

    def test_decode_bin8(self):
        payload = b"\x01\x02\x03"
        data = bytes([0xc4, len(payload)]) + payload
        decoder = MessagePackDecoder(data)
        assert decoder.decode() == payload

    def test_decode_nested_structure(self):
        # fixmap with 1 entry: {"nums": [1, 2, 3]}
        key = b"\xa4nums"  # fixstr "nums"
        val = bytes([0x93, 0x01, 0x02, 0x03])  # fixarray [1,2,3]
        data = bytes([0x81]) + key + val
        decoder = MessagePackDecoder(data)
        result = decoder.decode()
        assert result == {"nums": [1, 2, 3]}

    def test_read_byte_past_end_raises(self):
        decoder = MessagePackDecoder(b"")
        with pytest.raises(ValueError, match="Unexpected end of data"):
            decoder.read_byte()

    def test_read_bytes_past_end_raises(self):
        decoder = MessagePackDecoder(b"\x01")
        decoder.read_byte()  # consume the single byte
        with pytest.raises(ValueError, match="Unexpected end of data"):
            decoder.read_bytes(1)
