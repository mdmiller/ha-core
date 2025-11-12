"""Support for AudioControl receivers."""

from __future__ import annotations

from datetime import timedelta
import logging

import httpx

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.const import CONF_HOST, CONF_MODEL
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import AudioControlConfigEntry
from .const import DOMAIN
from .receiver import AudioControlReceiver

_LOGGER = logging.getLogger(__name__)

SCAN_INTERVAL = timedelta(seconds=10)
PARALLEL_UPDATES = 1

SUPPORT_AUDIOCONTROL = (
    MediaPlayerEntityFeature.VOLUME_STEP
    | MediaPlayerEntityFeature.VOLUME_MUTE
    | MediaPlayerEntityFeature.TURN_ON
    | MediaPlayerEntityFeature.TURN_OFF
    | MediaPlayerEntityFeature.SELECT_SOURCE
    | MediaPlayerEntityFeature.VOLUME_SET
)

POWER_STATE_MAPPING = {
    "ON": MediaPlayerState.ON,
    "OFF": MediaPlayerState.OFF,
}


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: AudioControlConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the AudioControl receiver from a config entry."""
    entities = []
    receiver = config_entry.runtime_data

    for zone_name, zone_receiver in receiver.zones.items():
        unique_id = f"{config_entry.unique_id or config_entry.entry_id}-{zone_name}"
        entities.append(AudioControlDevice(zone_receiver, unique_id, config_entry))

    _LOGGER.debug("AudioControl receiver at host %s initialized", receiver.host)

    async_add_entities(entities, update_before_add=True)


class AudioControlDevice(MediaPlayerEntity):
    """Representation of an AudioControl Media Player Device."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_device_class = MediaPlayerDeviceClass.RECEIVER

    def __init__(
        self,
        receiver: AudioControlReceiver,
        unique_id: str,
        config_entry: AudioControlConfigEntry,
    ) -> None:
        """Initialize the device."""
        self._attr_unique_id = unique_id
        self._receiver = receiver
        self._config_entry = config_entry

        self._attr_device_info = DeviceInfo(
            configuration_url=f"http://{config_entry.data[CONF_HOST]}/",
            identifiers={(DOMAIN, config_entry.unique_id or config_entry.entry_id)},
            manufacturer=receiver.manufacturer or "AudioControl",
            model=config_entry.data.get(CONF_MODEL) or receiver.model_name,
            name=receiver.name or receiver.model_name,
        )

    async def async_update(self) -> None:
        """Get the latest status information from device."""
        try:
            await self._receiver.async_update()
        except httpx.RequestError as err:
            _LOGGER.warning(
                "Error updating AudioControl receiver at %s: %s",
                self._receiver.host,
                err,
            )
            self._attr_available = False
        except Exception:
            _LOGGER.exception(
                "Unexpected error updating AudioControl receiver at %s",
                self._receiver.host,
            )
            self._attr_available = False
        else:
            self._attr_available = True

    @property
    def state(self) -> MediaPlayerState | None:
        """Return the state of the device."""
        if not self.available:
            return MediaPlayerState.OFF
        return POWER_STATE_MAPPING.get(self._receiver.power)

    @property
    def source_list(self) -> list[str] | None:
        """Return a list of available input sources."""
        if not self.available:
            return None
        return self._receiver.input_func_list or []

    @property
    def source(self) -> str | None:
        """Return the current input source."""
        if not self.available:
            return None
        return self._receiver.input_func

    @property
    def is_volume_muted(self) -> bool:
        """Return boolean if volume is currently muted."""
        if not self.available:
            return False
        return self._receiver.muted

    @property
    def volume_level(self) -> float | None:
        """Volume level of the media player (0..1)."""
        if not self.available:
            return None
        return self._receiver.volume

    @property
    def supported_features(self) -> MediaPlayerEntityFeature:
        """Flag media player features that are supported."""
        if not self.available:
            return MediaPlayerEntityFeature(0)
        return SUPPORT_AUDIOCONTROL

    async def async_turn_on(self) -> None:
        """Turn on media player."""
        await self._receiver.async_power_on()
        await self.async_update()

    async def async_turn_off(self) -> None:
        """Turn off media player."""
        await self._receiver.async_power_off()
        await self.async_update()

    async def async_select_source(self, source: str) -> None:
        """Select input source."""
        await self._receiver.async_set_input(source)
        await self.async_update()

    async def async_volume_up(self) -> None:
        """Volume up the media player."""
        await self._receiver.async_volume_up()
        await self.async_update()

    async def async_volume_down(self) -> None:
        """Volume down the media player."""
        await self._receiver.async_volume_down()
        await self.async_update()

    async def async_set_volume_level(self, volume: float) -> None:
        """Set volume level, range 0..1."""
        await self._receiver.async_set_volume(volume)
        await self.async_update()

    async def async_mute_volume(self, mute: bool) -> None:
        """Send mute command."""
        await self._receiver.async_mute(mute)
        await self.async_update()
