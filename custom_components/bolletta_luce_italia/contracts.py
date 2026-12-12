"""Gestione dei contratti tariffari con decorrenza."""

from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime, timedelta
from typing import Any

from .const import (
    CONF_CONTRACT_OFFER,
    CONF_CONTRACT_PROVIDER,
    CONF_CONTRACT_VALID_FROM,
    CONF_CONTRACT_VALID_UNTIL,
    CONF_EXPIRY_WARNING_DAYS,
    CONF_CONTRACTS,
    CONF_NAME,
    CONTRACT_CONFIG_KEYS,
    DEFAULTS,
)

LEGACY_VALID_FROM = "1970-01-01"


def _iso_date(value: Any, fallback: str = LEGACY_VALID_FROM) -> str:
    """Normalizza una data nel formato ISO."""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str):
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            return fallback
    return fallback


def _contract_id(valid_from: str, provider: str, offer: str) -> str:
    return "|".join((valid_from, provider.strip(), offer.strip()))


def contract_config(values: dict[str, Any]) -> dict[str, Any]:
    """Estrae soltanto i parametri che appartengono al contratto."""
    return {
        key: values.get(key, DEFAULTS.get(key))
        for key in CONTRACT_CONFIG_KEYS
        if key in values or key in DEFAULTS
    }


def build_contract(
    values: dict[str, Any],
    *,
    fallback_valid_from: str = LEGACY_VALID_FROM,
) -> dict[str, Any]:
    """Crea un record contratto serializzabile."""
    valid_from = _iso_date(
        values.get(CONF_CONTRACT_VALID_FROM),
        fallback_valid_from,
    )
    provider = str(
        values.get(CONF_CONTRACT_PROVIDER)
        or values.get(CONF_NAME)
        or "Fornitore"
    ).strip()
    offer = str(values.get(CONF_CONTRACT_OFFER) or "Offerta").strip()
    valid_until = values.get(CONF_CONTRACT_VALID_UNTIL)
    valid_until = _iso_date(valid_until, "") if valid_until else None
    warning_days = int(values.get(CONF_EXPIRY_WARNING_DAYS, 60))
    return {
        "id": _contract_id(valid_from, provider, offer),
        "provider": provider,
        "offer": offer,
        "valid_from": valid_from,
        "valid_until": valid_until,
        "expiry_warning_days": warning_days,
        "config": contract_config(values),
    }


def normalize_contracts(values: dict[str, Any]) -> list[dict[str, Any]]:
    """Valida e ordina i contratti, migrando la configurazione precedente."""
    normalized: list[dict[str, Any]] = []
    raw_contracts = values.get(CONF_CONTRACTS)
    if isinstance(raw_contracts, list):
        for raw in raw_contracts:
            if not isinstance(raw, dict):
                continue
            valid_from = _iso_date(raw.get("valid_from"))
            provider = str(raw.get("provider") or "Fornitore").strip()
            offer = str(raw.get("offer") or "Offerta").strip()
            valid_until = raw.get("valid_until")
            valid_until = _iso_date(valid_until, "") if valid_until else None
            warning_days = int(raw.get("expiry_warning_days", 60))
            raw_config = raw.get("config")
            if not isinstance(raw_config, dict):
                continue
            merged = dict(values)
            merged.update(raw_config)
            normalized.append(
                {
                    "id": _contract_id(valid_from, provider, offer),
                    "provider": provider,
                    "offer": offer,
                    "valid_from": valid_from,
                    "valid_until": valid_until,
                    "expiry_warning_days": warning_days,
                    "config": contract_config(merged),
                }
            )

    if not normalized:
        normalized.append(build_contract(values))

    by_date = {item["valid_from"]: item for item in normalized}
    return sorted(by_date.values(), key=lambda item: item["valid_from"])


def upsert_contract(
    contracts: list[dict[str, Any]],
    contract: dict[str, Any],
) -> list[dict[str, Any]]:
    """Inserisce o sostituisce il contratto con la stessa decorrenza."""
    by_date = {
        item["valid_from"]: item
        for item in contracts
        if isinstance(item, dict) and item.get("valid_from")
    }
    by_date[contract["valid_from"]] = contract
    return sorted(by_date.values(), key=lambda item: item["valid_from"])


def contract_for_date(
    contracts: list[dict[str, Any]],
    when: date,
) -> dict[str, Any] | None:
    """Restituisce il contratto valido in una data."""
    when_iso = when.isoformat()
    eligible = [
        item for item in contracts if item["valid_from"] <= when_iso
    ]
    return eligible[-1] if eligible else None


def next_contract(
    contracts: list[dict[str, Any]],
    when: date,
) -> dict[str, Any] | None:
    """Restituisce il primo contratto futuro."""
    when_iso = when.isoformat()
    return next(
        (item for item in contracts if item["valid_from"] > when_iso),
        None,
    )


def resolve_contract(
    values: dict[str, Any],
    when: date,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Unisce la configurazione globale al contratto valido."""
    contracts = normalize_contracts(values)
    active = contract_for_date(contracts, when) or contracts[0]
    resolved = dict(values)
    resolved.update(active["config"])
    return resolved, active


def describe_contract(contract: dict[str, Any] | None) -> str:
    """Etichetta leggibile per sensori e config flow."""
    if not contract:
        return "Nessuno"
    provider = contract.get("provider") or "Fornitore"
    offer = contract.get("offer") or "Offerta"
    return f"{provider} — {offer}"


def month_segments(
    contracts: list[dict[str, Any]],
    year: int,
    month: int,
) -> list[dict[str, Any]]:
    """Divide un mese nei periodi coperti dai diversi contratti."""
    days_in_month = monthrange(year, month)[1]
    first = date(year, month, 1)
    groups: list[dict[str, Any]] = []

    for offset in range(days_in_month):
        current = first + timedelta(days=offset)
        contract = contract_for_date(contracts, current)
        if contract is None:
            contract = contracts[0]
        if groups and groups[-1]["contract"]["id"] == contract["id"]:
            groups[-1]["end"] = current.isoformat()
            groups[-1]["days"] += 1
        else:
            groups.append(
                {
                    "contract": contract,
                    "start": current.isoformat(),
                    "end": current.isoformat(),
                    "days": 1,
                }
            )

    for group in groups:
        group["fraction"] = group["days"] / days_in_month
    return groups


def days_to_expiry(
    contract: dict[str, Any] | None,
    when: date,
) -> int | None:
    """Giorni mancanti alla scadenza, negativi dopo la scadenza."""
    if not contract or not contract.get("valid_until"):
        return None
    try:
        expiry = date.fromisoformat(str(contract["valid_until"]))
    except ValueError:
        return None
    return (expiry - when).days


def expiry_status(
    contract: dict[str, Any] | None,
    when: date,
) -> str:
    """Stato leggibile della scadenza contrattuale."""
    remaining = days_to_expiry(contract, when)
    if remaining is None:
        return "non_configurata"
    if remaining < 0:
        return "scaduto"
    warning = int((contract or {}).get("expiry_warning_days", 60))
    if remaining <= warning:
        return "in_scadenza"
    return "valido"
