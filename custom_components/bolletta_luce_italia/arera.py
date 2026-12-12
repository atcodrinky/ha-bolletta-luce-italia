"""Aggiornamento delle componenti regolate pubblicate da ARERA."""

from __future__ import annotations

from datetime import date
from io import BytesIO
from pathlib import PurePosixPath
import re
from typing import Any
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ARERA_URL = (
    "https://www.arera.it/fileadmin/area_operatori/prezzi_e_tariffe/"
    "Corrispettivi_libero_elettrico_domestico_{year}.xlsx"
)
REGULATED_KEYS = (
    "distribution_fixed_year",
    "power_rate_year",
    "distribution_variable",
    "system_charges",
    "cdispd",
)
_MONTHS = {
    "gennaio": 1, "febbraio": 2, "marzo": 3, "aprile": 4,
    "maggio": 5, "giugno": 6, "luglio": 7, "agosto": 8,
    "settembre": 9, "ottobre": 10, "novembre": 11, "dicembre": 12,
}
_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
_REL_NS = {
    "r": "http://schemas.openxmlformats.org/package/2006/relationships"
}


def _sheet_period(name: str, fallback_year: int) -> tuple[int, int] | None:
    text = name.strip().lower()
    for month_name, month in _MONTHS.items():
        if month_name not in text:
            continue
        match = re.search(r"(20\\d{2})", text)
        return (int(match.group(1)) if match else fallback_year, month)
    return None


def _column(reference: str) -> str:
    return "".join(char for char in reference if char.isalpha()).upper()


def _number(value: Any) -> float | None:
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return None


def _cells(
    archive: ZipFile,
    path: str,
    shared: list[str],
) -> list[dict[str, Any]]:
    root = ET.fromstring(archive.read(path))
    rows: list[dict[str, Any]] = []
    for row in root.findall(".//m:sheetData/m:row", _NS):
        values: dict[str, Any] = {}
        for cell in row.findall("m:c", _NS):
            reference = cell.attrib.get("r", "")
            column = _column(reference)
            cell_type = cell.attrib.get("t")
            value_node = cell.find("m:v", _NS)
            inline_node = cell.find("m:is/m:t", _NS)
            value: Any = None
            if inline_node is not None:
                value = inline_node.text or ""
            elif value_node is not None:
                raw = value_node.text or ""
                if cell_type == "s":
                    value = shared[int(raw)]
                else:
                    value = _number(raw)
                    if value is None:
                        value = raw
            values[column] = value
        if values:
            rows.append(values)
    return rows


def _regulated_from_rows(rows: list[dict[str, Any]]) -> dict[str, float]:
    energy: dict[str, Any] | None = None
    fixed: dict[str, Any] | None = None
    power: dict[str, Any] | None = None

    for row in rows:
        text = " ".join(
            str(value).lower() for value in row.values()
            if isinstance(value, str)
        )
        i_value = _number(row.get("I"))
        l_value = _number(row.get("L"))
        c_value = _number(row.get("C"))

        if (
            energy is None
            and i_value is not None
            and l_value is not None
            and c_value is not None
            and ("kwh" in text or "energia" in text or i_value >= 0)
        ):
            energy = row
        if fixed is None and i_value is not None and (
            "punto" in text or "anno" in text and "kw" not in text
        ):
            fixed = row
        if power is None and i_value is not None and (
            "kw/anno" in text or ("potenza" in text and "anno" in text)
        ):
            power = row

    # Nei prospetti ARERA le prime tre righe dati sono rispettivamente
    # quota energia, quota fissa e quota potenza. Il ripiego mantiene
    # compatibilità con i file nei quali le unità sono riportate nei titoli.
    numeric_i = [row for row in rows if _number(row.get("I")) is not None]
    numeric_energy = [
        row for row in numeric_i
        if _number(row.get("C")) is not None
        and _number(row.get("L")) is not None
    ]
    if energy is None and numeric_energy:
        energy = numeric_energy[0]
    if energy is not None:
        position = rows.index(energy)
        following = [
            row for row in rows[position + 1:]
            if _number(row.get("I")) is not None
        ]
        fixed = fixed or (following[0] if following else None)
        power = power or (following[1] if len(following) > 1 else None)

    if not energy or not fixed or not power:
        raise ValueError("Struttura del file ARERA non riconosciuta")

    values = {
        "distribution_variable": _number(energy.get("I")),
        "system_charges": _number(energy.get("L")),
        "cdispd": _number(energy.get("C")),
        "distribution_fixed_year": _number(fixed.get("I")),
        "power_rate_year": _number(power.get("I")),
    }
    if any(value is None for value in values.values()):
        raise ValueError("Il file ARERA non contiene tutti i valori attesi")
    return {key: round(float(value), 6) for key, value in values.items()}


def parse_arera_workbook(
    payload: bytes,
    reference_date: date,
    source_url: str,
) -> dict[str, Any]:
    """Estrae il prospetto più recente non successivo alla data indicata."""
    with ZipFile(BytesIO(payload)) as archive:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            for item in root.findall("m:si", _NS):
                shared.append("".join(
                    node.text or "" for node in item.findall(".//m:t", _NS)
                ))

        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        targets = {
            rel.attrib["Id"]: rel.attrib["Target"]
            for rel in rels.findall("r:Relationship", _REL_NS)
        }
        candidates: list[tuple[tuple[int, int], str]] = []
        for sheet in workbook.findall(".//m:sheets/m:sheet", _NS):
            period = _sheet_period(sheet.attrib.get("name", ""), reference_date.year)
            rel_id = sheet.attrib.get(
                "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
            )
            if period and rel_id in targets:
                target = targets[rel_id].lstrip("/")
                if not target.startswith("xl/"):
                    target = str(PurePosixPath("xl") / target)
                candidates.append((period, target))

        if not candidates:
            raise ValueError("Nessun prospetto mensile trovato nel file ARERA")
        reference = (reference_date.year, reference_date.month)
        eligible = [item for item in candidates if item[0] <= reference]
        period, path = max(eligible or candidates, key=lambda item: item[0])
        values = _regulated_from_rows(_cells(archive, path, shared))

    return {
        "period": f"{period[0]:04d}-{period[1]:02d}",
        "values": values,
        "source_url": source_url,
    }


async def async_fetch_arera(hass: Any, reference_date: date) -> dict[str, Any]:
    """Scarica e analizza il prospetto ARERA dell'anno corrente."""
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    url = ARERA_URL.format(year=reference_date.year)
    session = async_get_clientsession(hass)
    async with session.get(url, timeout=30) as response:
        response.raise_for_status()
        payload = await response.read()
    return await hass.async_add_executor_job(
        parse_arera_workbook,
        payload,
        reference_date,
        url,
    )


def regulated_values_for_month(
    arera_data: dict[str, Any] | None,
    month: str,
) -> tuple[str | None, dict[str, float] | None]:
    """Restituisce il prospetto valido per il mese, senza usare dati futuri."""
    if not isinstance(arera_data, dict):
        return None, None
    periods = arera_data.get("periods", {})
    eligible = [
        key for key in periods
        if isinstance(key, str) and key <= month
    ]
    if not eligible:
        return None, None
    period = max(eligible)
    record = periods.get(period, {})
    values = record.get("values")
    return period, values if isinstance(values, dict) else None
