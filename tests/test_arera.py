"""Test del parser dei prospetti ARERA."""

from __future__ import annotations

from datetime import date
from io import BytesIO
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).parents[1]
PACKAGE_PATH = ROOT / "custom_components" / "bolletta_luce_italia"
PACKAGE_NAME = "custom_components.bolletta_luce_italia"

custom_components = types.ModuleType("custom_components")
custom_components.__path__ = [str(ROOT / "custom_components")]
sys.modules.setdefault("custom_components", custom_components)
package = sys.modules.get(PACKAGE_NAME) or types.ModuleType(PACKAGE_NAME)
package.__path__ = [str(PACKAGE_PATH)]
sys.modules[PACKAGE_NAME] = package

spec = importlib.util.spec_from_file_location(
    f"{PACKAGE_NAME}.arera", PACKAGE_PATH / "arera.py"
)
arera = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = arera
assert spec.loader is not None
spec.loader.exec_module(arera)


def workbook() -> bytes:
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        archive.writestr(
            "xl/workbook.xml",
            """<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
 <sheets>
  <sheet name="ottobre 2026" sheetId="1" r:id="rId1"/>
  <sheet name="novembre 2026" sheetId="2" r:id="rId2"/>
 </sheets></workbook>""",
        )
        archive.writestr(
            "xl/_rels/workbook.xml.rels",
            """<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Id="rId1" Target="worksheets/sheet1.xml"/>
 <Relationship Id="rId2" Target="worksheets/sheet2.xml"/>
 </Relationships>""",
        )
        sheet = """<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
 <sheetData>
  <row r="1"><c r="A1" t="inlineStr"><is><t>Quota energia €/kWh</t></is></c><c r="C1"><v>0.014642</v></c><c r="I1"><v>0.01473</v></c><c r="L1"><v>0.033153</v></c></row>
  <row r="2"><c r="A2" t="inlineStr"><is><t>Quota fissa per punto/anno</t></is></c><c r="I2"><v>23.04</v></c></row>
  <row r="3"><c r="A3" t="inlineStr"><is><t>Quota potenza €/kW/anno</t></is></c><c r="I3"><v>23.7188</v></c></row>
 </sheetData></worksheet>"""
        archive.writestr("xl/worksheets/sheet1.xml", sheet)
        archive.writestr("xl/worksheets/sheet2.xml", sheet)
    return output.getvalue()


class AreraTests(unittest.TestCase):
    def test_latest_period_and_values(self):
        result = arera.parse_arera_workbook(
            workbook(),
            date(2026, 11, 12),
            "https://example.test/arera.xlsx",
        )
        self.assertEqual(result["period"], "2026-11")
        self.assertEqual(
            result["values"]["distribution_fixed_year"],
            23.04,
        )
        self.assertEqual(result["values"]["cdispd"], 0.014642)

    def test_cache_never_uses_future_period(self):
        period, values = arera.regulated_values_for_month(
            {
                "periods": {
                    "2026-10": {"values": {"cdispd": 1}},
                    "2026-12": {"values": {"cdispd": 2}},
                }
            },
            "2026-11",
        )
        self.assertEqual(period, "2026-10")
        self.assertEqual(values["cdispd"], 1)


if __name__ == "__main__":
    unittest.main()
