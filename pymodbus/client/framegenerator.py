"""Modbus client async serial communication."""

from __future__ import annotations

import contextlib
from copy import copy
from typing import Any

from ..framer import FRAMER_NAME_TO_CLASS, FramerType
from ..pdu import DecodePDU, ModbusPdu
from .mixin import ModbusClientMixin


class ModbusFrameGenerator(
    ModbusClientMixin[bytes], contextlib.AbstractContextManager["ModbusFrameGenerator"]
):
    """Build serial requests and decode responses offline.

    ``slave`` selects the device address used when generating requests. Responses
    can come from any device, as required by passive capture consumers.
    """

    def __init__(self, framer: FramerType = FramerType.RTU, slave: int = 0) -> None:
        """Initialize an offline RTU or ASCII generator."""
        super().__init__()
        if framer not in (FramerType.RTU, FramerType.ASCII):
            raise TypeError("Only RTU/ASCII allowed.")
        self.framer = FRAMER_NAME_TO_CLASS[framer](DecodePDU(False))
        self.slave = slave

    def register(self, custom_response_class: type[ModbusPdu]) -> None:
        """Register a custom response with the frame decoder."""
        DecodePDU.add_pdu(custom_response_class)

    def build_request(self, request: ModbusPdu) -> bytes:
        """Frame the request using the configured device address."""
        message = copy(request)
        message.dev_id = self.slave
        return self.framer.buildFrame(message)

    def execute(self, no_response_expected: bool, request: ModbusPdu) -> bytes:
        """Return the encoded request for offline use."""
        return self.build_request(request)

    def send(self, request: bytes, addr: tuple[Any, ...] | None = None) -> int:
        """Report the request length without transmitting."""
        _ = addr
        return len(request) if request else 0

    def recv(self, size: int | None) -> bytes:
        """Return an empty stream for this offline generator."""
        _ = size
        return b""

    def connect(self) -> bool:
        """Keep the generator offline, including inside a context manager."""
        return False

    @property
    def connected(self) -> bool:
        """An offline generator has no active connection."""
        return False

    def is_socket_open(self) -> bool:
        """Return false because the generator never opens a serial port."""
        return False

    def close(self) -> None:
        """Finish offline use without accessing a transport."""

    def __exit__(self, *exc_info: object) -> None:
        """Finish the offline session."""
        self.close()

    def parse_response(self, response: bytes) -> ModbusPdu:
        """Decode the first available response, accepting any device address."""
        _, pdu = self.framer.handleFrame(response, 0, 0)
        if pdu is None:
            raise ValueError("Failed to decode response")
        return pdu
