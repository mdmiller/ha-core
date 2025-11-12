"""Config flow to configure AudioControl receivers."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlparse

import httpx
import voluptuous as vol

from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import CONF_HOST, CONF_MODEL
from homeassistant.core import callback
from homeassistant.helpers.httpx_client import get_async_client
from homeassistant.helpers.service_info.ssdp import (
    ATTR_UPNP_FRIENDLY_NAME,
    ATTR_UPNP_MANUFACTURER,
    ATTR_UPNP_MODEL_NAME,
    ATTR_UPNP_SERIAL,
    SsdpServiceInfo,
)

from . import AudioControlConfigEntry
from .const import DEFAULT_TIMEOUT, DOMAIN
from .receiver import AudioControlReceiver

_LOGGER = logging.getLogger(__name__)

SUPPORTED_MANUFACTURERS = ["AudioControl"]


class OptionsFlowHandler(OptionsFlowWithReload):
    """Options for the component."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(step_id="init", data_schema=vol.Schema({}))


class AudioControlFlowHandler(ConfigFlow, domain=DOMAIN):
    """Handle an AudioControl config flow."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the AudioControl flow."""
        self.host: str | None = None
        self.serial_number: str | None = None
        self.model_name: str | None = None

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: AudioControlConfigEntry,
    ) -> OptionsFlowHandler:
        """Get the options flow."""
        return OptionsFlowHandler()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle a flow initialized by the user."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST]
            self.host = host
            return await self.async_step_connect()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_HOST): str}),
            errors=errors,
        )

    async def async_step_connect(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Connect to the receiver."""
        assert self.host
        receiver = AudioControlReceiver(
            self.host,
            DEFAULT_TIMEOUT,
            lambda: get_async_client(self.hass),
        )
        try:
            await receiver.async_setup()
        except (TimeoutError, httpx.RequestError, OSError):
            return self.async_abort(reason="cannot_connect")

        # Try to get device info
        if receiver.serial_number:
            unique_id = receiver.serial_number
        elif receiver.model_name:
            unique_id = f"{receiver.model_name}-{self.host}"
        else:
            unique_id = self.host

        await self.async_set_unique_id(unique_id)
        self._abort_if_unique_id_configured(updates={CONF_HOST: self.host})

        return self.async_create_entry(
            title=receiver.name or receiver.model_name or self.host,
            data={
                CONF_HOST: self.host,
                CONF_MODEL: receiver.model_name,
            },
        )

    async def async_step_ssdp(
        self, discovery_info: SsdpServiceInfo
    ) -> ConfigFlowResult:
        """Handle a discovered AudioControl receiver."""
        # Filter out non-AudioControl devices
        if (
            discovery_info.upnp.get(ATTR_UPNP_MANUFACTURER)
            not in SUPPORTED_MANUFACTURERS
        ):
            return self.async_abort(reason="not_audiocontrol_manufacturer")

        # Check if required information is present
        if ATTR_UPNP_MODEL_NAME not in discovery_info.upnp:
            return self.async_abort(reason="not_audiocontrol_missing")

        self.model_name = discovery_info.upnp[ATTR_UPNP_MODEL_NAME]
        self.serial_number = discovery_info.upnp.get(ATTR_UPNP_SERIAL)

        assert discovery_info.ssdp_location is not None
        self.host = urlparse(discovery_info.ssdp_location).hostname
        if not self.host:
            return self.async_abort(reason="not_audiocontrol_missing")

        # Use serial number or model+host as unique ID
        if self.serial_number:
            unique_id = self.serial_number
        else:
            unique_id = f"{self.model_name}-{self.host}"

        await self.async_set_unique_id(unique_id)
        self._abort_if_unique_id_configured(updates={CONF_HOST: self.host})

        self.context.update(
            {
                "title_placeholders": {
                    "name": discovery_info.upnp.get(ATTR_UPNP_FRIENDLY_NAME, self.host)
                }
            }
        )

        return await self.async_step_confirm()

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow the user to confirm adding the device."""
        if user_input is not None:
            return await self.async_step_connect()

        self._set_confirm_only()
        return self.async_show_form(step_id="confirm")
