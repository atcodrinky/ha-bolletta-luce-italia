"""Archivio persistente mensile e bollette reali."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .calculator import calculate, combine_results
from .const import (
    CONF_TARIFF_MODEL,
    STORAGE_KEY,
    STORAGE_VERSION,
    TARIFF_FIXED,
)
from .contracts import month_segments, normalize_contracts
from .arera import regulated_values_for_month

_ENERGY_KEYS = {"energy", "energy_f1", "energy_f2", "energy_f3"}
_MONEY_KEYS = {
    "total",
    "energy_bill_total",
    "rai",
    "bonus",
    "amount_due",
    "matter",
    "transport",
    "system_charges",
    "excise",
    "vat",
}


class BillArchive:
    """Conserva stime chiuse e consuntivi reali nello storage di HA."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(
            hass,
            STORAGE_VERSION,
            STORAGE_KEY.format(entry_id=entry_id),
        )
        self.data: dict[str, Any] = {
            "months": {},
            "invoices": {},
            "backups": [],
            "arera": {"periods": {}},
        }

    async def async_load(self) -> None:
        loaded = await self._store.async_load()
        if loaded:
            self.data.update(loaded)
        self.data.setdefault("months", {})
        self.data.setdefault("invoices", {})
        self.data.setdefault("backups", [])
        self.data.setdefault("arera", {"periods": {}})
        self.data["arera"].setdefault("periods", {})

    async def async_save(self) -> None:
        await self._store.async_save(self.data)

    async def async_archive(
        self,
        month: str,
        snapshot: dict[str, Any],
    ) -> None:
        self.data.setdefault("months", {})[month] = snapshot
        await self.async_save()

    async def async_backup(self, reason: str) -> None:
        """Conserva le ultime tre copie delle sole stime mensili."""
        backups = self.data.setdefault("backups", [])
        backups.append(
            {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "reason": reason,
                "months": deepcopy(self.data.get("months", {})),
            }
        )
        self.data["backups"] = backups[-3:]
        await self.async_save()

    async def async_recalculate_estimates(
        self,
        config: dict[str, Any],
    ) -> dict[str, Any]:
        """Ricalcola le stime archiviate senza toccare le bollette reali."""
        months = self.data.get("months", {})
        invoices = self.data.get("invoices", {})
        if not months:
            return {"updated": 0, "protected": len(invoices), "skipped": 0}

        await self.async_backup("Prima del ricalcolo contratti")
        contracts = normalize_contracts(config)
        updated = 0
        skipped = 0

        for month_key, snapshot in list(months.items()):
            if month_key in invoices:
                continue
            try:
                year, month = (int(value) for value in month_key.split("-"))
                energies = [
                    float(snapshot.get(f"energy_f{index}", 0))
                    for index in range(1, 4)
                ]
            except (TypeError, ValueError):
                skipped += 1
                continue
            if not any(energies):
                skipped += 1
                continue

            archived_prices = [
                float(snapshot.get(f"unit_price_f{index}", 0))
                for index in range(1, 4)
            ]
            raw_pun = [
                snapshot.get(f"raw_pun_f{index}")
                for index in range(1, 4)
            ]
            has_raw_pun = all(value is not None for value in raw_pun)
            parts: list[dict[str, Any]] = []
            used_contracts: list[dict[str, Any]] = []

            for segment in month_segments(contracts, year, month):
                contract = segment["contract"]
                segment_config = dict(config)
                segment_config.update(contract["config"])
                arera_period, regulated = regulated_values_for_month(
                    self.data.get("arera"), month_key
                )
                if regulated:
                    segment_config.update(regulated)
                fraction = float(segment["fraction"])
                segment_energies = [value * fraction for value in energies]
                is_fixed = (
                    segment_config.get(CONF_TARIFF_MODEL) == TARIFF_FIXED
                )
                price_override = (
                    None
                    if is_fixed or has_raw_pun
                    else archived_prices
                )
                source_values = (
                    {
                        "pun_f1": raw_pun[0],
                        "pun_f2": raw_pun[1],
                        "pun_f3": raw_pun[2],
                    }
                    if has_raw_pun and not is_fixed
                    else {}
                )
                part = calculate(
                    source_values,
                    segment_config,
                    month,
                    period_fraction=fraction,
                    billable_energies=segment_energies,
                    price_override=price_override,
                )
                parts.append(part)
                used_contracts.append(
                    {
                        "id": contract["id"],
                        "provider": contract["provider"],
                        "offer": contract["offer"],
                        "valid_from": contract["valid_from"],
                        "period_start": segment["start"],
                        "period_end": segment["end"],
                        "days": segment["days"],
                    }
                )

            recalculated = combine_results(parts)
            recalculated.update(
                {
                    "month": month_key,
                    "contract_segments": used_contracts,
                    "contract_provider": used_contracts[-1]["provider"],
                    "contract_offer": used_contracts[-1]["offer"],
                    "contract_valid_from": used_contracts[-1]["valid_from"],
                    "arera_period": arera_period,
                    "recalculated_at": datetime.now(
                        timezone.utc
                    ).isoformat(),
                    "recalculation_method": (
                        "single_contract"
                        if len(used_contracts) == 1
                        else "daily_pro_rata"
                    ),
                }
            )
            months[month_key] = recalculated
            updated += 1

        self.data["last_recalculation"] = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated": updated,
            "protected_real_invoices": len(invoices),
            "skipped": skipped,
        }
        await self.async_save()
        return {
            "updated": updated,
            "protected": len(invoices),
            "skipped": skipped,
        }

    async def async_store_arera(
        self,
        result: dict[str, Any] | None,
        *,
        checked_at: str,
        error: str | None = None,
    ) -> None:
        """Salva il controllo ARERA e conserva l'ultimo dato valido."""
        arera = self.data.setdefault("arera", {"periods": {}})
        arera["last_check"] = checked_at
        if result:
            period = result["period"]
            arera.setdefault("periods", {})[period] = {
                "values": result["values"],
                "source_url": result["source_url"],
                "fetched_at": checked_at,
            }
            arera["last_success"] = checked_at
            arera["last_error"] = None
            arera["periods"] = dict(
                sorted(arera["periods"].items())[-36:]
            )
        elif error:
            arera["last_error"] = error
        await self.async_save()

    def _set_invoice(
        self,
        month: str,
        energy: float,
        total: float,
        details: dict[str, Any],
    ) -> None:
        record: dict[str, Any] = {
            "energy": round(float(energy), 3),
            "total": round(float(total), 2),
        }
        for key, value in details.items():
            if value is None:
                continue
            if key in _ENERGY_KEYS:
                record[key] = round(float(value), 3)
            elif key in _MONEY_KEYS:
                record[key] = round(float(value), 2)
            else:
                record[key] = value
        self.data.setdefault("invoices", {})[month] = record

    async def async_record_invoice(
        self,
        month: str,
        energy: float,
        total: float,
        **details: Any,
    ) -> None:
        self._set_invoice(month, energy, total, details)
        await self.async_save()

    async def async_import_invoices(
        self,
        invoices: list[dict[str, Any]],
    ) -> None:
        for invoice in invoices:
            values = dict(invoice)
            month = values.pop("month")
            energy = values.pop("energy")
            total = values.pop("total")
            self._set_invoice(month, energy, total, values)
        await self.async_save()

    def latest_invoice(self) -> tuple[str | None, dict[str, Any] | None]:
        invoices = self.data.get("invoices", {})
        if not invoices:
            return None, None
        key = max(invoices)
        return key, invoices[key]
