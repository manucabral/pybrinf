"""Command types and binary command decoders for Chromium SNSS session files."""

from __future__ import annotations

import enum
import io

from pybrinf.reader import Reader


class MetaEnum(enum.EnumMeta):
    """Enum metaclass supporting membership tests by integer command value."""

    def __contains__(cls, item: object) -> bool:
        return item in cls._value2member_map_


class CommandType(enum.Enum, metaclass=MetaEnum):
    """SNSS command identifiers defined by Chromium's session_service_commands.cc."""

    SetTabWindow = 0
    SetTabIndexInWindow = 2
    UpdateTabNavigation = 6
    SetSelectedNavigationIndex = 7
    SetSelectedTabInIndex = 8
    SetPinnedState = 12
    TabClosed = 16


class Command:
    """Base SNSS command record."""

    def __init__(self, _id: int, content: bytes) -> None:
        self.id = _id
        self.raw_content = content

    def __str__(self) -> str:
        return f"{self.__class__.__name__}(id={self.id})"

    def __repr__(self) -> str:
        return self.__str__()


class SetTabWindow(Command):
    """Command 0: Associate a tab with a browser window."""

    def __init__(self, _id: int, content: bytes) -> None:
        super().__init__(_id, content)
        self.content = io.BytesIO(content)
        self.window_id = Reader.uInt32(self.content)
        self.tab_id = Reader.uInt32(self.content)


class SetTabIndexInWindow(Command):
    """Command 2: Set the visual index of a tab inside its window."""

    def __init__(self, _id: int, content: bytes) -> None:
        super().__init__(_id, content)
        self.content = io.BytesIO(content)
        self.tab_id = Reader.uInt32(self.content)
        self.index = Reader.uInt32(self.content)


class CommandTabNavigation(Command):
    """Command 6: UpdateTabNavigation Pickle record containing tab URL and title."""

    def __init__(self, _id: int, content: bytes) -> None:
        super().__init__(_id, content)
        self.content = io.BytesIO(content)
        self.payload_size = Reader.uInt32(self.content)
        self.tab_id = Reader.uInt32(self.content)
        self.index = Reader.uInt32(self.content)
        self.url = Reader.string(self.content)
        self.title = Reader.string16(self.content)


class SetSelectedNavigationIndex(Command):
    """Command 7: Active navigation history index for a tab."""

    def __init__(self, _id: int, content: bytes) -> None:
        super().__init__(_id, content)
        self.content = io.BytesIO(content)
        self.tab_id = Reader.uInt32(self.content)
        self.index = Reader.uInt32(self.content)


class SetSelectedTabInIndex(Command):
    """Command 8: Active tab index within a window."""

    def __init__(self, _id: int, content: bytes) -> None:
        super().__init__(_id, content)
        self.content = io.BytesIO(content)
        self.window_id = Reader.uInt32(self.content)
        self.index = (
            Reader.uInt32(self.content) if len(content) >= 8 else self.window_id
        )


class SetPinnedState(Command):
    """Command 12: Pinned state flag for a tab."""

    def __init__(self, _id: int, content: bytes) -> None:
        super().__init__(_id, content)
        self.content = io.BytesIO(content)
        self.tab_id = Reader.uInt32(self.content)
        remaining = len(content) - 4
        if remaining >= 4:
            self.pinned = bool(Reader.uInt32(self.content))
        elif remaining >= 1:
            self.pinned = bool(Reader.uInt8(self.content))
        else:
            self.pinned = False


class TabClosed(Command):
    """Command 16: Notification that a tab was closed."""

    def __init__(self, _id: int, content: bytes) -> None:
        super().__init__(_id, content)
        self.content = io.BytesIO(content)
        self.tab_id = Reader.uInt32(self.content)
