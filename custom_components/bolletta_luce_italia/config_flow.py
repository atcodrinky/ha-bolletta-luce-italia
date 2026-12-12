"""Configurazione grafica di Bolletta Luce Italia."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.util import dt as dt_util

from .const import *  # noqa: F403
from .contracts import (
    build_contract,
    contract_for_date,
    describe_contract,
    normalize_contracts,
    upsert_contract,
)

CONF_GO_BACK = "_go_back"
NEW_CONTRACT = "__new__"


def _value(values: dict[str, Any], key: str) -> Any:
    return values.get(key, DEFAULTS.get(key))  # noqa: F405


def _entity() -> selector.EntitySelector:
    return selector.EntitySelector(
        selector.EntitySelectorConfig(domain="sensor")
    )


def _number(
    minimum: float = 0,
    maximum: float = 10000,
    step: float | Literal["any"] = "any",
) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=step,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def _required_entity(
    values: dict[str, Any],
    key: str,
) -> vol.Required:
    current = values.get(key)
    if current:
        return vol.Required(
            key,
            description={"suggested_value": current},
        )
    return vol.Required(key)


def _optional_entity(
    values: dict[str, Any],
    key: str,
) -> vol.Optional:
    current = values.get(key)
    if current:
        return vol.Optional(
            key,
            description={"suggested_value": current},
        )
    return vol.Optional(key)


def _back_field() -> dict[Any, Any]:
    return {
        vol.Optional(
            CONF_GO_BACK,
            default=False,
        ): selector.BooleanSelector()
    }


def _contract_schema(
    values: dict[str, Any],
    *,
    include_back: bool,
) -> vol.Schema:
    fields: dict[Any, Any] = {
        vol.Required(
            CONF_CONTRACT_PROVIDER,
            default=values.get(CONF_CONTRACT_PROVIDER, "Fornitore"),
        ): selector.TextSelector(),
        vol.Required(
            CONF_CONTRACT_OFFER,
            default=values.get(CONF_CONTRACT_OFFER, "Offerta"),
        ): selector.TextSelector(),
        vol.Required(
            CONF_CONTRACT_VALID_FROM,
            default=values.get(
                CONF_CONTRACT_VALID_FROM,
                date.today().isoformat(),
            ),
        ): selector.DateSelector(),
        vol.Optional(
            CONF_CONTRACT_VALID_UNTIL,
            description={
                "suggested_value": values.get(CONF_CONTRACT_VALID_UNTIL)
            },
        ): selector.DateSelector(),
        vol.Required(
            CONF_EXPIRY_WARNING_DAYS,
            default=_value(values, CONF_EXPIRY_WARNING_DAYS),
        ): _number(1, 365, 1),
        vol.Required(
            CONF_RECALCULATE_HISTORY,
            default=values.get(CONF_RECALCULATE_HISTORY, True),
        ): selector.BooleanSelector(),
    }
    if include_back:
        fields.update(_back_field())
    return vol.Schema(fields)


def _sources_schema(values: dict[str, Any]) -> vol.Schema:
    fields: dict[Any, Any] = {
        vol.Required(
            CONF_NAME,
            default=_value(values, CONF_NAME),
        ): selector.TextSelector(),
        _required_entity(values, CONF_ENERGY_F1): _entity(),
        _required_entity(values, CONF_ENERGY_F2): _entity(),
        _required_entity(values, CONF_ENERGY_F3): _entity(),
    }
    fields.update(_back_field())
    return vol.Schema(fields)


def _tariff_schema(values: dict[str, Any]) -> vol.Schema:
    fields: dict[Any, Any] = {
        vol.Required(
            CONF_TARIFF_MODEL,
            default=_value(values, CONF_TARIFF_MODEL),
        ): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=[
                    selector.SelectOptionDict(
                        value=TARIFF_INDEXED,
                        label="Indicizzata al PUN",
                    ),
                    selector.SelectOptionDict(
                        value=TARIFF_FIXED,
                        label="Prezzo fisso",
                    ),
                ],
                mode=selector.SelectSelectorMode.DROPDOWN,
            )
        ),
        _optional_entity(values, CONF_PUN_F1): _entity(),
        _optional_entity(values, CONF_PUN_F2): _entity(),
        _optional_entity(values, CONF_PUN_F3): _entity(),
        vol.Required(
            CONF_FIXED_F1,
            default=_value(values, CONF_FIXED_F1),
        ): _number(0, 5, "any"),
        vol.Required(
            CONF_FIXED_F2,
            default=_value(values, CONF_FIXED_F2),
        ): _number(0, 5, "any"),
        vol.Required(
            CONF_FIXED_F3,
            default=_value(values, CONF_FIXED_F3),
        ): _number(0, 5, "any"),
        vol.Required(
            CONF_LOSS_FACTOR,
            default=_value(values, CONF_LOSS_FACTOR),
        ): _number(0.5, 2),
        vol.Required(
            CONF_SPREAD_F1,
            default=_value(values, CONF_SPREAD_F1),
        ): _number(0, 5, "any"),
        vol.Required(
            CONF_SPREAD_F2,
            default=_value(values, CONF_SPREAD_F2),
        ): _number(0, 5, "any"),
        vol.Required(
            CONF_SPREAD_F3,
            default=_value(values, CONF_SPREAD_F3),
        ): _number(0, 5, "any"),
    }
    fields.update(_back_field())
    return vol.Schema(fields)


def _network_schema(values: dict[str, Any]) -> vol.Schema:
    fields: dict[Any, Any] = {
        vol.Required(
            CONF_ARERA_AUTO_UPDATE,
            default=_value(values, CONF_ARERA_AUTO_UPDATE),
        ): selector.BooleanSelector(),
        vol.Required(
            CONF_SALES_FIXED_YEAR,
            default=_value(values, CONF_SALES_FIXED_YEAR),
        ): _number(),
        vol.Required(
            CONF_DISTRIBUTION_FIXED_YEAR,
            default=_value(values, CONF_DISTRIBUTION_FIXED_YEAR),
        ): _number(),
        vol.Required(
            CONF_POWER_RATE_YEAR,
            default=_value(values, CONF_POWER_RATE_YEAR),
        ): _number(),
        vol.Required(
            CONF_COMMITTED_POWER,
            default=_value(values, CONF_COMMITTED_POWER),
        ): _number(0, 100, "any"),
        vol.Required(
            CONF_DISTRIBUTION_VARIABLE,
            default=_value(values, CONF_DISTRIBUTION_VARIABLE),
        ): _number(0, 5, "any"),
        vol.Required(
            CONF_SYSTEM_CHARGES,
            default=_value(values, CONF_SYSTEM_CHARGES),
        ): _number(0, 5, "any"),
        vol.Required(
            CONF_CDISPD,
            default=_value(values, CONF_CDISPD),
        ): _number(0, 5, "any"),
    }
    fields.update(_back_field())
    return vol.Schema(fields)


def _taxes_schema(values: dict[str, Any]) -> vol.Schema:
    fields: dict[Any, Any] = {
        vol.Required(
            CONF_CORRECTION_FACTOR,
            default=_value(values, CONF_CORRECTION_FACTOR),
        ): _number(0.1, 10),
        vol.Required(
            CONF_EXCISE,
            default=_value(values, CONF_EXCISE),
        ): _number(0, 5, "any"),
        vol.Required(
            CONF_VAT,
            default=_value(values, CONF_VAT),
        ): _number(0, 100, "any"),
        vol.Required(
            CONF_RAI_YEAR,
            default=_value(values, CONF_RAI_YEAR),
        ): _number(),
        vol.Required(
            CONF_RAI_INSTALLMENTS,
            default=_value(values, CONF_RAI_INSTALLMENTS),
        ): _number(1, 12, 1),
    }
    fields.update(_back_field())
    return vol.Schema(fields)


def _ev_schema(values: dict[str, Any]) -> vol.Schema:
    fields: dict[Any, Any] = {
        vol.Required(
            CONF_EV_ENABLED,
            default=_value(values, CONF_EV_ENABLED),
        ): selector.BooleanSelector(),
        _optional_entity(values, CONF_EV_GRID): _entity(),
        _optional_entity(values, CONF_EV_PV): _entity(),
        vol.Required(
            CONF_EV_INCLUDE_FIXED,
            default=_value(values, CONF_EV_INCLUDE_FIXED),
        ): selector.BooleanSelector(),
    }
    fields.update(_back_field())
    return vol.Schema(fields)


def _contract_select_schema(
    contracts: list[dict[str, Any]],
    active_valid_from: str,
) -> vol.Schema:
    options = [
        selector.SelectOptionDict(
            value=item["valid_from"],
            label=(
                f'{item["valid_from"]} · '
                f'{item["provider"]} — {item["offer"]}'
            ),
        )
        for item in contracts
    ]
    options.append(
        selector.SelectOptionDict(
            value=NEW_CONTRACT,
            label="Aggiungi un nuovo contratto",
        )
    )
    return vol.Schema(
        {
            vol.Required(
                CONF_CONTRACT_TARGET,
                default=active_valid_from,
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=options,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            )
        }
    )


class _WizardMixin:
    """Passaggi condivisi dalla configurazione e dalle opzioni."""

    _data: dict[str, Any]
    _is_options = False

    def _ensure_data(self) -> None:
        if not hasattr(self, "_data"):
            self._data = {}

    def _store(
        self,
        user_input: dict[str, Any],
        optional_keys: tuple[str, ...] = (),
    ) -> bool:
        values = dict(user_input)
        go_back = bool(values.pop(CONF_GO_BACK, False))
        for date_key in (
            CONF_CONTRACT_VALID_FROM,
            CONF_CONTRACT_VALID_UNTIL,
        ):
            date_value = values.get(date_key)
            if isinstance(date_value, date):
                values[date_key] = date_value.isoformat()
        for key in optional_keys:
            if key not in values:
                self._data.pop(key, None)
        self._data.update(values)
        return go_back

    async def async_step_contract(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        self._ensure_data()
        errors: dict[str, str] = {}
        if user_input is not None:
            if self._store(
                user_input,
                (CONF_CONTRACT_VALID_UNTIL,),
            ) and self._is_options:
                return await self.async_step_contract_select()
            valid_from = self._data.get(CONF_CONTRACT_VALID_FROM)
            valid_until = self._data.get(CONF_CONTRACT_VALID_UNTIL)
            if valid_until and valid_until < valid_from:
                errors["base"] = "expiry_before_start"
            else:
                return await self.async_step_sources()
        return self.async_show_form(
            step_id="contract",
            data_schema=_contract_schema(
                self._data,
                include_back=self._is_options,
            ),
            errors=errors,
        )

    async def async_step_sources(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        self._ensure_data()
        if user_input is not None:
            if self._store(user_input):
                return await self.async_step_contract()
            return await self.async_step_tariff()
        return self.async_show_form(
            step_id="sources",
            data_schema=_sources_schema(self._data),
        )

    async def async_step_tariff(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            go_back = self._store(
                user_input,
                (CONF_PUN_F1, CONF_PUN_F2, CONF_PUN_F3),
            )
            if go_back:
                return await self.async_step_sources()
            if (
                self._data.get(CONF_TARIFF_MODEL) == TARIFF_INDEXED
                and not all(
                    self._data.get(key)
                    for key in (
                        CONF_PUN_F1,
                        CONF_PUN_F2,
                        CONF_PUN_F3,
                    )
                )
            ):
                errors["base"] = "pun_required"
            else:
                return await self.async_step_network()
        return self.async_show_form(
            step_id="tariff",
            data_schema=_tariff_schema(self._data),
            errors=errors,
        )

    async def async_step_network(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        if user_input is not None:
            if self._store(user_input):
                return await self.async_step_tariff()
            return await self.async_step_taxes()
        return self.async_show_form(
            step_id="network",
            data_schema=_network_schema(self._data),
        )

    async def async_step_taxes(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        if user_input is not None:
            if self._store(user_input):
                return await self.async_step_network()
            return await self.async_step_ev()
        return self.async_show_form(
            step_id="taxes",
            data_schema=_taxes_schema(self._data),
        )

    async def async_step_ev(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            go_back = self._store(
                user_input,
                (CONF_EV_GRID, CONF_EV_PV),
            )
            if go_back:
                return await self.async_step_taxes()
            if (
                self._data.get(CONF_EV_ENABLED)
                and not self._data.get(CONF_EV_GRID)
            ):
                errors["base"] = "ev_grid_required"
            else:
                return await self._async_finish_wizard()
        return self.async_show_form(
            step_id="ev",
            data_schema=_ev_schema(self._data),
            errors=errors,
            last_step=True,
        )

    async def _async_finish_wizard(self) -> FlowResult:
        raise NotImplementedError


class BollettaLuceItaliaConfigFlow(
    _WizardMixin,
    config_entries.ConfigFlow,
    domain=DOMAIN,  # noqa: F405
):
    """Crea una nuova configurazione."""

    VERSION = 3

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        self._ensure_data()
        return await self.async_step_contract(user_input)

    async def _async_finish_wizard(self) -> FlowResult:
        data = dict(self._data)
        data.pop(CONF_RECALCULATE_HISTORY, None)
        data[CONF_CONTRACTS] = [build_contract(data)]
        return self.async_create_entry(
            title=data[CONF_NAME],  # noqa: F405
            data=data,
        )

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return BollettaLuceItaliaOptionsFlow()


class BollettaLuceItaliaOptionsFlow(
    _WizardMixin,
    config_entries.OptionsFlow,
):
    """Gestisce contratti e opzioni senza riavviare Home Assistant."""

    _is_options = True

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        self._base = {
            **self.config_entry.data,
            **self.config_entry.options,
        }
        self._contracts = normalize_contracts(self._base)
        active = contract_for_date(
            self._contracts,
            dt_util.now().date(),
        ) or self._contracts[0]
        self._active_valid_from = active["valid_from"]
        return await self.async_step_contract_select(user_input)

    async def async_step_contract_select(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> FlowResult:
        if user_input is not None:
            self._target = user_input[CONF_CONTRACT_TARGET]
            if self._target == NEW_CONTRACT:
                active = contract_for_date(
                    self._contracts,
                    dt_util.now().date(),
                ) or self._contracts[-1]
                self._data = {
                    **self._base,
                    **active["config"],
                    CONF_CONTRACT_PROVIDER: active["provider"],
                    CONF_CONTRACT_OFFER: active["offer"],
                    CONF_CONTRACT_VALID_FROM: date.today().isoformat(),
                    CONF_CONTRACT_VALID_UNTIL: None,
                    CONF_EXPIRY_WARNING_DAYS: 60,
                    CONF_RECALCULATE_HISTORY: True,
                }
            else:
                selected = next(
                    item
                    for item in self._contracts
                    if item["valid_from"] == self._target
                )
                self._data = {
                    **self._base,
                    **selected["config"],
                    CONF_CONTRACT_PROVIDER: selected["provider"],
                    CONF_CONTRACT_OFFER: selected["offer"],
                    CONF_CONTRACT_VALID_FROM: selected["valid_from"],
                    CONF_CONTRACT_VALID_UNTIL: selected.get("valid_until"),
                    CONF_EXPIRY_WARNING_DAYS: selected.get(
                        "expiry_warning_days", 60
                    ),
                    CONF_RECALCULATE_HISTORY: True,
                }
            return await self.async_step_contract()

        active = contract_for_date(
            self._contracts,
            dt_util.now().date(),
        ) or self._contracts[0]
        following = next(
            (
                item
                for item in self._contracts
                if item["valid_from"] > date.today().isoformat()
            ),
            None,
        )
        return self.async_show_form(
            step_id="contract_select",
            data_schema=_contract_select_schema(
                self._contracts,
                self._active_valid_from,
            ),
            description_placeholders={
                "active_contract": describe_contract(active),
                "next_contract": describe_contract(following),
            },
        )

    async def _async_finish_wizard(self) -> FlowResult:
        recalculate = bool(
            self._data.get(CONF_RECALCULATE_HISTORY, True)
        )
        contracts = list(self._contracts)
        if self._target != NEW_CONTRACT:
            contracts = [
                item
                for item in contracts
                if item["valid_from"] != self._target
            ]
        contract = build_contract(self._data)
        contracts = upsert_contract(contracts, contract)

        options = {
            **self.config_entry.options,
            **self._data,
            CONF_CONTRACTS: contracts,
        }
        options.pop(CONF_CONTRACT_TARGET, None)
        options.pop(CONF_RECALCULATE_HISTORY, None)

        if recalculate:
            coordinator = self.hass.data.get(DOMAIN, {}).get(  # noqa: F405
                self.config_entry.entry_id
            )
            if coordinator is not None:
                await coordinator.async_recalculate_estimates(options)

        return self.async_create_entry(title="", data=options)
