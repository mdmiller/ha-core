"""The audiocontrol component."""

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.httpx_client import get_async_client

from .const import DEFAULT_TIMEOUT
from .receiver import AudioControlReceiver

PLATFORMS = [Platform.MEDIA_PLAYER]

_LOGGER = logging.getLogger(__name__)

type AudioControlConfigEntry = ConfigEntry[AudioControlReceiver]


async def async_setup_entry(
    hass: HomeAssistant, entry: AudioControlConfigEntry
) -> bool:
    """Set up the AudioControl components from a config entry."""
    receiver = AudioControlReceiver(
        entry.data[CONF_HOST],
        DEFAULT_TIMEOUT,
        lambda: get_async_client(hass),
    )
    try:
        await receiver.async_setup()
    except Exception as ex:
        raise ConfigEntryNotReady(
            f"Error connecting to {entry.data[CONF_HOST]}"
        ) from ex

    entry.runtime_data = receiver

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(
    hass: HomeAssistant, config_entry: AudioControlConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(config_entry, PLATFORMS)
