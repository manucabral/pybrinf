"""Parser for Chromium SNSS binary session files."""

from __future__ import annotations

import os
from pathlib import Path
from typing import BinaryIO

from pybrinf.commands import (
    Command,
    CommandTabNavigation,
    CommandType,
    SetPinnedState,
    SetSelectedNavigationIndex,
    SetSelectedTabInIndex,
    SetTabIndexInWindow,
    SetTabWindow,
    TabClosed,
)
from pybrinf.exceptions import ParserError
from pybrinf.reader import Reader

SNSS_SIGNATURE = 0x53534E53  # b"SNSS"


class Parser:
    """Parse Chromium SNSS session and tab files into typed Command objects."""

    def __init__(self, file: str | Path) -> None:
        self._file = Path(file)

    def _open(self) -> BinaryIO:
        try:
            return self._file.open("rb")
        except FileNotFoundError as exc:
            raise ParserError(f"File {self._file} not found") from exc
        except OSError as exc:
            raise ParserError(f"Cannot open {self._file}") from exc

    @staticmethod
    def _size(stream: BinaryIO) -> int:
        stream.seek(0, os.SEEK_END)
        end = stream.tell()
        stream.seek(0, os.SEEK_SET)
        return end

    @staticmethod
    def _identify_command(command_id: int, command_content: bytes) -> Command | None:
        if command_id not in CommandType:
            return None
        try:
            if command_id == CommandType.SetTabWindow.value:
                return SetTabWindow(command_id, command_content)
            if command_id == CommandType.SetTabIndexInWindow.value:
                return SetTabIndexInWindow(command_id, command_content)
            if command_id == CommandType.UpdateTabNavigation.value:
                return CommandTabNavigation(command_id, command_content)
            if command_id == CommandType.SetSelectedNavigationIndex.value:
                return SetSelectedNavigationIndex(command_id, command_content)
            if command_id == CommandType.SetSelectedTabInIndex.value:
                return SetSelectedTabInIndex(command_id, command_content)
            if command_id == CommandType.TabClosed.value:
                return TabClosed(command_id, command_content)
            if command_id == CommandType.SetPinnedState.value:
                return SetPinnedState(command_id, command_content)
        except ParserError:
            return None
        return Command(command_id, command_content)

    @staticmethod
    def filter_command(commands: list[Command], command_id: int) -> list[Command]:
        """Filter a list of parsed commands by numeric command ID."""
        return [command for command in commands if command.id == command_id]

    @property
    def commands(self) -> list[Command]:
        """Read and decode all supported commands from the SNSS file."""
        commands: list[Command] = []
        with self._open() as stream:
            file_size = self._size(stream)
            if file_size < 8:
                raise ParserError("Invalid SNSS file. File is shorter than 8-byte header")
            signature = Reader.uInt32(stream)
            _version = Reader.uInt32(stream)
            if signature != SNSS_SIGNATURE:
                raise ParserError("Invalid SNSS file. Signature does not match")

            while file_size - stream.tell() > 0:
                if file_size - stream.tell() < 2:
                    break
                command_size = Reader.uInt16(stream)
                if command_size == 0:
                    raise ParserError("Invalid command size, maybe corrupted file")
                command_id = Reader.uInt8(stream)
                payload_length = command_size - 1
                command_content = stream.read(payload_length)
                if len(command_content) != payload_length:
                    raise ParserError("Truncated command payload in SNSS file")
                command = self._identify_command(command_id, command_content)
                if command is not None:
                    commands.append(command)
        return commands
