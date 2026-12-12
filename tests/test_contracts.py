"""Test del motore contratti senza dipendenze Home Assistant."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).parents[1]
PACKAGE_PATH = ROOT / "custom_components" / "bolletta_luce_italia"
PACKAGE_NAME = "custom_components.bolletta_luce_italia"

custom_components = types.ModuleType("custom_components")
custom_components.__path__ = [str(ROOT / "custom_components")]
sys.modules.setdefault("custom_components", custom_components)

package = types.ModuleType(PACKAGE_NAME)
package.__path__ = [str(PACKAGE_PATH)]
sys.modules[PACKAGE_NAME] = package


def load_module(name: str):
    spec = importlib.util.spec_from_file_location(
        f"{PACKAGE_NAME}.{name}",
        PACKAGE_PATH / f"{name}.py",
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


const = load_module("const")
calculator = load_module("calculator")
contracts = load_module("contracts")


class ContractTests(unittest.TestCase):
    def base(self) -> dict:
        return {
            const.CONF_NAME: "Bolletta luce",
            const.CONF_TARIFF_MODEL: const.TARIFF_FIXED,
            const.CONF_FIXED_F1: 0.20,
            const.CONF_FIXED_F2: 0.20,
            const.CONF_FIXED_F3: 0.20,
            const.CONF_CORRECTION_FACTOR: 1.0,
            const.CONF_VAT: 10,
            const.CONF_RAI_YEAR: 90,
            const.CONF_RAI_INSTALLMENTS: 10,
        }

    def test_legacy_config_becomes_initial_contract(self):
        items = contracts.normalize_contracts(self.base())
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["valid_from"], "1970-01-01")

    def test_future_contract_activates_on_its_date(self):
        values = self.base()
        current = contracts.build_contract(values)
        future_values = {
            **values,
            const.CONF_CONTRACT_PROVIDER: "Nuovo fornitore",
            const.CONF_CONTRACT_OFFER: "Prezzo fisso",
            const.CONF_CONTRACT_VALID_FROM: "2027-01-15",
            const.CONF_FIXED_F1: 0.15,
        }
        items = contracts.upsert_contract(
            [current],
            contracts.build_contract(future_values),
        )
        before = contracts.contract_for_date(
            items,
            contracts.date(2027, 1, 14),
        )
        after = contracts.contract_for_date(
            items,
            contracts.date(2027, 1, 15),
        )
        self.assertNotEqual(before["id"], after["id"])
        self.assertEqual(after["provider"], "Nuovo fornitore")

    def test_month_is_split_on_mid_month_start(self):
        values = self.base()
        current = contracts.build_contract(values)
        future_values = {
            **values,
            const.CONF_CONTRACT_PROVIDER: "Nuovo fornitore",
            const.CONF_CONTRACT_VALID_FROM: "2027-01-16",
        }
        items = contracts.upsert_contract(
            [current],
            contracts.build_contract(future_values),
        )
        segments = contracts.month_segments(items, 2027, 1)
        self.assertEqual([item["days"] for item in segments], [15, 16])
        self.assertAlmostEqual(
            sum(item["fraction"] for item in segments),
            1.0,
        )

    def test_contract_expiry_status(self):
        item = contracts.build_contract(
            {
                **self.base(),
                const.CONF_CONTRACT_VALID_FROM: "2026-01-01",
                const.CONF_CONTRACT_VALID_UNTIL: "2026-12-31",
                const.CONF_EXPIRY_WARNING_DAYS: 60,
            }
        )
        self.assertEqual(
            contracts.expiry_status(item, contracts.date(2026, 11, 15)),
            "in_scadenza",
        )
        self.assertEqual(
            contracts.days_to_expiry(item, contracts.date(2026, 12, 31)),
            0,
        )
        self.assertEqual(
            contracts.expiry_status(item, contracts.date(2027, 1, 1)),
            "scaduto",
        )

    def test_prorated_parts_keep_total_energy(self):
        config = self.base()
        first = calculator.calculate(
            {},
            config,
            1,
            period_fraction=15 / 31,
            billable_energies=[15, 30, 45],
        )
        second = calculator.calculate(
            {},
            config,
            1,
            period_fraction=16 / 31,
            billable_energies=[16, 32, 48],
        )
        combined = calculator.combine_results([first, second])
        self.assertEqual(combined["energy_total"], 186.0)
        self.assertAlmostEqual(combined["period_fraction"], 1.0)

    def test_prorated_calculation_uses_each_contract_price(self):
        values = self.base()
        current = contracts.build_contract(values)
        future = contracts.build_contract(
            {
                **values,
                const.CONF_CONTRACT_PROVIDER: "Nuovo fornitore",
                const.CONF_CONTRACT_VALID_FROM: "2027-01-16",
                const.CONF_FIXED_F1: 0.10,
            }
        )
        segments = contracts.month_segments(
            [current, future],
            2027,
            1,
        )
        result = calculator.calculate_prorated(
            {
                "raw_energy_f1": 100,
                "raw_energy_f2": 0,
                "raw_energy_f3": 0,
            },
            values,
            segments,
            1,
        )
        self.assertEqual(result["energy_total"], 100.0)
        self.assertEqual(result["cost_f1"], 14.84)
        self.assertAlmostEqual(result["period_fraction"], 1.0)


if __name__ == "__main__":
    unittest.main()
