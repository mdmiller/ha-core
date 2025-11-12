"""Code to handle an AudioControl receiver."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import json
import logging
import struct
from typing import Any

import httpx

_LOGGER = logging.getLogger(__name__)

# Control port discovered from packet capture
CONTROL_PORT = 40967


class AudioControlReceiver:
    """Class to handle communication with AudioControl receiver."""

    def __init__(
        self,
        host: str,
        timeout: float,
        async_client_getter: Callable[[], httpx.AsyncClient],
    ) -> None:
        """Initialize the AudioControl receiver."""
        self._host = host
        self._timeout = timeout
        self._get_client = async_client_getter
        self._client: httpx.AsyncClient | None = None
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None

        # Device information
        self.manufacturer: str | None = "AudioControl"
        self.model_name: str | None = None
        self.name: str | None = None
        self.serial_number: str | None = None

        # State information
        self.power: str = "OFF"
        self.volume: float | None = None
        self.muted: bool = False
        self.input_func: str | None = None
        self.input_func_list: list[str] = []

        # Zones
        self.zones: dict[str, AudioControlReceiver] = {"Main": self}

    @property
    def host(self) -> str:
        """Return the host."""
        return self._host

    async def async_setup(self) -> None:
        """Set up the receiver connection."""
        self._client = self._get_client()
        # Connect to control port (discovered from packet capture)
        try:
            self._reader, self._writer = await asyncio.wait_for(
                asyncio.open_connection(self._host, CONTROL_PORT),
                timeout=self._timeout,
            )
        except (TimeoutError, OSError) as err:
            _LOGGER.error("Error connecting to AudioControl receiver: %s", err)
            raise

        # Fetch device information and initial state
        await self.async_update()

    async def _send_command(self, command: dict[str, Any]) -> dict[str, Any] | None:
        """Send a command to the receiver and wait for response."""
        if not self._writer:
            await self.async_setup()

        if not self._writer:
            return None

        try:
            # Protocol appears to be: 4-byte length prefix + JSON payload
            # Based on packet capture analysis
            json_data = json.dumps(command).encode("utf-8")
            # Length prefix (4 bytes, big-endian)
            length = struct.pack(">I", len(json_data))
            message = length + json_data

            self._writer.write(message)
            await self._writer.drain()

            # Read response
            if self._reader:
                # Read length prefix
                length_bytes = await asyncio.wait_for(
                    self._reader.readexactly(4), timeout=self._timeout
                )
                response_length = struct.unpack(">I", length_bytes)[0]

                # Read JSON payload
                response_data = await asyncio.wait_for(
                    self._reader.readexactly(response_length), timeout=self._timeout
                )
                return json.loads(response_data.decode("utf-8"))
        except (TimeoutError, OSError, json.JSONDecodeError) as err:
            _LOGGER.error("Error sending command to AudioControl receiver: %s", err)
            return None

        return None

    async def async_update(self) -> None:
        """Update receiver state."""
        if not self._writer:
            await self.async_setup()

        # Request current state
        # Based on packet capture, the protocol uses JSON commands
        # Exact command format needs to be determined from full packet analysis
        try:
            # Command format to be determined from packet capture analysis
            # This is a placeholder based on the JSON response structure found
            response = await self._send_command({"action": "GetState"})

            if response and "controls" in response:
                controls = response["controls"]
                if "volume" in controls:
                    vol_data = controls["volume"]
                    self.volume = vol_data.get("value", 0) / 99.0  # Convert 0-99 to 0-1
                    self.muted = vol_data.get("mute", False)
                if "source" in controls:
                    source_val = controls["source"].get("value")
                    if source_val and source_val != "not_selected":
                        self.input_func = source_val
                    else:
                        self.input_func = None

                # Determine power state based on volume/source availability
                if self.volume is not None:
                    self.power = "ON"
                else:
                    self.power = "OFF"
        except Exception as err:
            _LOGGER.error("Error updating AudioControl receiver: %s", err)
            raise

    async def async_power_on(self) -> None:
        """Turn the receiver on."""
        # Command format to be determined from packet capture analysis
        await self._send_command({"action": "SetPower", "value": "on"})
        await self.async_update()

    async def async_power_off(self) -> None:
        """Turn the receiver off."""
        # Command format to be determined from packet capture analysis
        await self._send_command({"action": "SetPower", "value": "off"})
        await self.async_update()

    async def async_set_input(self, source: str) -> None:
        """Set the input source."""
        # Command format to be determined from packet capture analysis
        await self._send_command({"action": "SetSource", "value": source})
        await self.async_update()

    async def async_volume_up(self) -> None:
        """Increase volume."""
        # Command format to be determined from packet capture analysis
        await self._send_command({"action": "SetVolume", "direction": "up"})
        await self.async_update()

    async def async_volume_down(self) -> None:
        """Decrease volume."""
        # Command format to be determined from packet capture analysis
        await self._send_command({"action": "SetVolume", "direction": "down"})
        await self.async_update()

    async def async_set_volume(self, volume: float) -> None:
        """Set volume level (0-1)."""
        # Convert 0-1 to device units (0-99)
        volume_device = int(volume * 99)
        # Command format to be determined from packet capture analysis
        await self._send_command({"action": "SetVolume", "value": volume_device})
        await self.async_update()

    async def async_mute(self, mute: bool) -> None:
        """Mute or unmute."""
        # Command format to be determined from packet capture analysis
        await self._send_command({"action": "SetMute", "value": mute})
        await self.async_update()
