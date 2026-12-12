"""Registrazione della card Lovelace inclusa nell'integrazione."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.core import HomeAssistant

from .const import DOMAIN

CARD_VERSION = "0.6.1"
CARD_PATH = f"/{DOMAIN}/bolletta-luce-italia-card.js"
CARD_URL = f"{CARD_PATH}?v={CARD_VERSION}"
LOGO_PATH = f"/{DOMAIN}/icon.png"
_REGISTERED = f"{DOMAIN}_frontend_registered"


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Serve la card e registra la risorsa Lovelace una sola volta."""
    if hass.data.get(_REGISTERED):
        return

    component_dir = Path(__file__).parent
    card_file = component_dir / "frontend" / "bolletta-luce-italia-card.js"
    logo_file = component_dir / "brand" / "icon@2x.png"
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(CARD_PATH, str(card_file), True),
            StaticPathConfig(LOGO_PATH, str(logo_file), True),
        ]
    )

    lovelace = hass.data.get(LOVELACE_DATA)
    resources = getattr(lovelace, "resources", None) if lovelace else None
    if isinstance(resources, ResourceStorageCollection):
        await resources.async_get_info()
        existing = list(resources.async_items())
        match = next(
            (
                item
                for item in existing
                if item.get("url", "").split("?", 1)[0] == CARD_PATH
            ),
            None,
        )
        if match:
            if (
                match.get("url") != CARD_URL
                or match.get("res_type") != "module"
            ):
                await resources.async_update_item(
                    match["id"],
                    {"res_type": "module", "url": CARD_URL},
                )
        else:
            await resources.async_create_item(
                {"res_type": "module", "url": CARD_URL}
            )
    else:
        add_extra_js_url(hass, CARD_URL)

    hass.data[_REGISTERED] = True
