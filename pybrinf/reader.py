"""Binary stream reader for Chromium SNSS and Pickle payloads."""

from __future__ import annotations

import struct
from typing import BinaryIO

from pybrinf.exceptions import ParserError


class Reader:
    """Read little-endian primitives and aligned Pickle strings from a binary stream."""

    _ENDIANNESS = "<"

    @staticmethod
    def _read_exact(stream: BinaryIO, size: int) -> bytes:
        data = stream.read(size)
        if len(data) != size:
            raise ParserError(f"Unexpected end of stream: expected {size} bytes, got {len(data)}")
        return data

    @staticmethod
    def _consume_padding(stream: BinaryIO, byte_length: int) -> None:
        remainder = byte_length % 4
        if remainder != 0:
            padding = 4 - remainder
            stream.read(padding)

    @staticmethod
    def uInt32(stream: BinaryIO) -> int:
        """Read a 32-bit unsigned integer (little-endian)."""
        return int(struct.unpack(Reader._ENDIANNESS + "I", Reader._read_exact(stream, 4))[0])

    @staticmethod
    def int32(stream: BinaryIO) -> int:
        """Read a 32-bit signed integer (little-endian)."""
        return int(struct.unpack(Reader._ENDIANNESS + "i", Reader._read_exact(stream, 4))[0])

    @staticmethod
    def uInt16(stream: BinaryIO) -> int:
        """Read a 16-bit unsigned integer (little-endian)."""
        return int(struct.unpack(Reader._ENDIANNESS + "H", Reader._read_exact(stream, 2))[0])

    @staticmethod
    def uInt8(stream: BinaryIO) -> int:
        """Read an 8-bit unsigned integer."""
        return int(struct.unpack(Reader._ENDIANNESS + "B", Reader._read_exact(stream, 1))[0])

    @staticmethod
    def string(stream: BinaryIO, align: bool = True) -> str:
        """Read a length-prefixed UTF-8 string from a Chromium Pickle payload."""
        length = Reader.uInt32(stream)
        if length == 0:
            return ""
        raw = Reader._read_exact(stream, length)
        if align:
            Reader._consume_padding(stream, length)
        return raw.decode("utf-8", errors="replace").rstrip("\x00")

    @staticmethod
    def string16(stream: BinaryIO, align: bool = True) -> str:
        """Read a length-prefixed UTF-16LE string from a Chromium Pickle payload."""
        char_count = Reader.uInt32(stream)
        if char_count == 0:
            return ""
        byte_length = char_count * 2
        raw = Reader._read_exact(stream, byte_length)
        if align:
            Reader._consume_padding(stream, byte_length)
        return raw.decode("utf-16-le", errors="replace").rstrip("\x00")
