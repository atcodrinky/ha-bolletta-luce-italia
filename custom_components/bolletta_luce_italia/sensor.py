"""Sensori di Bolletta Luce Italia."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CURRENCY_EURO, UnitOfEnergy
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_NAME, DOMAIN
from .coordinator import BillCoordinator


@dataclass(frozen=True, kw_only=True)
class BillSensorDescription(SensorEntityDescription):
    attribute_keys: tuple[str, ...] = ()


ENERGY = {
    "native_unit_of_measurement": UnitOfEnergy.KILO_WATT_HOUR,
    "device_class": SensorDeviceClass.ENERGY,
    "state_class": SensorStateClass.MEASUREMENT,
}
MONEY = {
    "native_unit_of_measurement": CURRENCY_EURO,
    "device_class": SensorDeviceClass.MONETARY,
    "state_class": SensorStateClass.MEASUREMENT,
}
PRICE = {
    "native_unit_of_measurement": "€/kWh",
    "state_class": SensorStateClass.MEASUREMENT,
}

SUMMARY_ATTRIBUTES = (
    "month",
    "energy_f1",
    "energy_f2",
    "energy_f3",
    "energy_total",
    "unit_price_f1",
    "unit_price_f2",
    "unit_price_f3",
    "cost_f1",
    "cost_f2",
    "cost_f3",
    "matter",
    "cdispd_cost",
    "network_cost",
    "fixed_cost",
    "excise",
    "vat",
    "rai",
    "effective_price",
    "ev_grid_energy",
    "ev_pv_energy",
    "ev_cost",
    "active_contract",
    "contract_provider",
    "contract_offer",
    "contract_valid_from",
    "contract_valid_until",
    "contract_days_to_expiry",
    "contract_expiry_status",
    "arera_period",
    "arera_last_success",
    "next_contract",
    "next_contract_valid_from",
    "latest_invoice_month",
    "latest_real_total",
    "latest_amount_due",
    "deviation",
    "invoice_archive",
    "estimate_archive",
)

SENSORS: tuple[BillSensorDescription, ...] = (
    BillSensorDescription(
        key="summary",
        name="Riepilogo bolletta",
        attribute_keys=SUMMARY_ATTRIBUTES,
        **MONEY,
    ),
    BillSensorDescription(
        key="active_contract",
        name="Contratto attivo",
        attribute_keys=(
            "contract_provider",
            "contract_offer",
            "contract_valid_from",
            "contract_valid_until",
            "contract_days_to_expiry",
            "contract_expiry_status",
            "contract_expiry_warning_days",
            "contract_count",
            "contracts_summary",
        ),
    ),
    BillSensorDescription(
        key="contract_expiry_status",
        name="Stato scadenza contratto",
        attribute_keys=(
            "contract_valid_until",
            "contract_days_to_expiry",
            "contract_expiry_warning_days",
            "contract_provider",
            "contract_offer",
        ),
    ),
    BillSensorDescription(
        key="contract_days_to_expiry",
        name="Giorni alla scadenza del contratto",
        native_unit_of_measurement="d",
        state_class=SensorStateClass.MEASUREMENT,
        attribute_keys=("contract_valid_until", "contract_expiry_status"),
    ),
    BillSensorDescription(
        key="arera_period",
        name="Periodo componenti ARERA",
        attribute_keys=(
            "arera_auto_update",
            "arera_source",
            "arera_last_check",
            "arera_last_success",
            "arera_last_error",
            "arera_values",
        ),
    ),
    BillSensorDescription(
        key="next_contract",
        name="Prossimo contratto",
        attribute_keys=(
            "next_contract_provider",
            "next_contract_offer",
            "next_contract_valid_from",
        ),
    ),
    BillSensorDescription(
        key="contract_count",
        name="Contratti configurati",
        state_class=SensorStateClass.MEASUREMENT,
    ),
    BillSensorDescription(
        key="energy_f1",
        name="Energia fatturabile F1",
        **ENERGY,
    ),
    BillSensorDescription(
        key="energy_f2",
        name="Energia fatturabile F2",
        **ENERGY,
    ),
    BillSensorDescription(
        key="energy_f3",
        name="Energia fatturabile F3",
        **ENERGY,
    ),
    BillSensorDescription(
        key="energy_total",
        name="Energia fatturabile totale",
        **ENERGY,
    ),
    BillSensorDescription(
        key="unit_price_f1",
        name="Prezzo energia F1",
        **PRICE,
    ),
    BillSensorDescription(
        key="unit_price_f2",
        name="Prezzo energia F2",
        **PRICE,
    ),
    BillSensorDescription(
        key="unit_price_f3",
        name="Prezzo energia F3",
        **PRICE,
    ),
    BillSensorDescription(key="cost_f1", name="Costo fascia F1", **MONEY),
    BillSensorDescription(key="cost_f2", name="Costo fascia F2", **MONEY),
    BillSensorDescription(key="cost_f3", name="Costo fascia F3", **MONEY),
    BillSensorDescription(
        key="matter",
        name="Costo materia energia",
        **MONEY,
    ),
    BillSensorDescription(
        key="cdispd_cost",
        name="Costo CdispD",
        **MONEY,
    ),
    BillSensorDescription(
        key="network_cost",
        name="Servizi di rete e oneri",
        **MONEY,
    ),
    BillSensorDescription(key="fixed_cost", name="Quote fisse", **MONEY),
    BillSensorDescription(key="excise", name="Accise", **MONEY),
    BillSensorDescription(key="vat", name="IVA", **MONEY),
    BillSensorDescription(key="rai", name="Canone RAI", **MONEY),
    BillSensorDescription(
        key="estimate",
        name="Stima bolletta del mese",
        attribute_keys=(
            "month",
            "energy_total",
            "matter",
            "network_cost",
            "fixed_cost",
            "excise",
            "vat",
            "rai",
            "active_contract",
            "contract_valid_from",
        ),
        **MONEY,
    ),
    BillSensorDescription(
        key="effective_price",
        name="Costo medio effettivo",
        **PRICE,
    ),
    BillSensorDescription(
        key="ev_grid_energy",
        name="Auto: energia da rete",
        **ENERGY,
    ),
    BillSensorDescription(
        key="ev_pv_energy",
        name="Auto: energia da fotovoltaico",
        **ENERGY,
    ),
    BillSensorDescription(
        key="ev_cost",
        name="Auto: quota bolletta",
        attribute_keys=("ev_share",),
        **MONEY,
    ),
    BillSensorDescription(
        key="latest_real_energy",
        name="Ultima bolletta: consumi fatturati",
        attribute_keys=("latest_invoice_month", "latest_invoice"),
        **ENERGY,
    ),
    BillSensorDescription(
        key="latest_real_total",
        name="Ultima bolletta: totale confrontabile",
        attribute_keys=("latest_invoice_month", "latest_invoice"),
        **MONEY,
    ),
    BillSensorDescription(
        key="latest_energy_bill_total",
        name="Ultima bolletta: totale energia senza RAI",
        **MONEY,
    ),
    BillSensorDescription(
        key="latest_invoice_rai",
        name="Ultima bolletta: canone RAI",
        **MONEY,
    ),
    BillSensorDescription(
        key="latest_bonus",
        name="Ultima bolletta: bonus e sconti",
        **MONEY,
    ),
    BillSensorDescription(
        key="latest_amount_due",
        name="Ultima bolletta: totale da pagare",
        **MONEY,
    ),
    BillSensorDescription(
        key="deviation",
        name="Scostamento ultima bolletta",
        **MONEY,
    ),
    BillSensorDescription(
        key="invoice_count",
        name="Bollette archiviate",
        attribute_keys=(
            "invoice_archive",
            "estimate_archive",
            "last_recalculation",
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: BillCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        BillSensor(coordinator, entry, description)
        for description in SENSORS
    )


class BillSensor(CoordinatorEntity[BillCoordinator], SensorEntity):
    """Espone un risultato del calcolo coordinato."""

    entity_description: BillSensorDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: BillCoordinator,
        entry: ConfigEntry,
        description: BillSensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=coordinator.base_config.get(
                CONF_NAME,
                "Bolletta luce",
            ),
            manufacturer="Bolletta Luce Italia",
            model="Calcolatore bolletta elettrica",
            sw_version="0.6.1",
        )

    @property
    def native_value(self) -> Any:
        return self.coordinator.data.get(self.entity_description.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        attrs = {
            key: self.coordinator.data.get(key)
            for key in self.entity_description.attribute_keys
            if key in self.coordinator.data
        }
        return attrs or None
