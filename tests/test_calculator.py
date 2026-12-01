"""Construction calculator: formulas, validation and displayed values."""

from dataclasses import replace
from decimal import Decimal

import pytest

from xaydungso.domain import calculator as calc
from xaydungso.domain.calculator_form import (
    FloorText,
    FormText,
    Results,
    clipboard_text,
    display,
    evaluate,
    floor_names,
    format_area,
    format_percent,
    format_ratio,
)

ACCEPTANCE = FormText(
    "124",
    "0.8",
    "0.45",
    (FloorText("98.57", "1", "3.7"), FloorText("45", "1", "3.5")),
)
EXPECTED = {
    "max_density": "85.20%",
    "max_building_area": "105.648 m²",
    "building_area": "98.57 m²",
    "total_floor_area": "143.57 m²",
    "floor_count": "2",
    "floor_area_ratio": "1.1578",
    "building_density": "79.49%",
    "total_height": "8.45 m",
}


def problem(form, name, floor=None):
    found = [p for p in evaluate(form).problems if (p.field, p.floor) == (name, floor)]
    return found[0] if found else None


def test_acceptance_case():
    result = evaluate(ACCEPTANCE)
    assert display(result.results) == EXPECTED
    assert result.results.complete
    assert not result.problems and not result.warnings and not result.exceeded
    # Unrounded worksheet value 1.157822581 (cell C19).
    assert round(result.results.floor_area_ratio, 9) == Decimal("1.157822581")


@pytest.mark.parametrize(
    ("land", "density"),
    [
        # Table 2.8 of the worksheet, and the constant ends.
        ("0.5", "100"),
        ("89.99", "100"),
        ("90", "100"),
        ("100", "90"),
        ("200", "70"),
        ("300", "60"),
        ("500", "50"),
        ("1000", "40"),
        ("1000.01", "40"),
        ("25000", "40"),
        # Halfway inside every segment.
        ("95", "95"),
        ("150", "80"),
        ("250", "65"),
        ("400", "55"),
        ("750", "45"),
        ("124", "85.2"),
    ],
)
def test_max_density(land, density):
    assert calc.max_density(Decimal(land)) == Decimal(density)


def test_max_building_area_uses_the_unrounded_density():
    land = Decimal("123.333")  # Density 85.3334, shown as 85.33.
    assert calc.max_building_area(land) == land * Decimal("85.3334") / 100


def test_quantity_multiplies_area_and_height():
    form = replace(
        ACCEPTANCE, floors=(FloorText("50", "1", "4"), FloorText("40.5", "3", "3.3"))
    )
    results = evaluate(form).results
    assert results.building_area == 50
    assert results.total_floor_area == Decimal("171.5")
    assert results.floor_count == 4
    assert results.total_height == Decimal("15.15")


def test_first_group_of_several_floors_keeps_one_floor_as_building_area():
    form = replace(ACCEPTANCE, floors=(FloorText("50", "3", "3"),))
    results = evaluate(form).results
    assert (results.building_area, results.total_floor_area) == (50, 150)


def test_limits_are_inclusive_and_compared_unrounded():
    def with_area(text):
        return evaluate(replace(ACCEPTANCE, floors=(FloorText(text, "1", "3"),)))

    assert not with_area("105.6480").exceeded
    over = with_area("105.64801")  # Shown as the same 105.648 m².
    assert over.exceeded == {"building_area", "building_density"}
    assert len(over.warnings) == 1

    seven = replace(ACCEPTANCE, floors=(FloorText("86.8", "10", "3"),))
    assert not evaluate(seven).warnings
    above = replace(ACCEPTANCE, floors=(FloorText("86.8001", "10", "3"),))
    result = evaluate(above)
    assert result.exceeded == {"floor_area_ratio"}
    assert "7 lần" in result.warnings[0]
    assert clipboard_text(result).splitlines()[-1].startswith("Lưu ý: Hệ số")


def test_empty_form_is_missing_not_wrong_and_shows_only_the_count():
    result = evaluate(FormText())
    assert result.results == Results(floor_count=1)
    assert all(p.missing for p in result.problems)
    assert {(p.field, p.floor) for p in result.problems} == {
        ("land", None),
        ("area", 0),
        ("height", 0),
        ("roof", None),
        ("base", None),
    }
    assert evaluate(FormText(floors=())).results == Results()


@pytest.mark.parametrize(
    ("change", "hidden"),
    [
        (
            {"land": ""},
            {
                "max_density",
                "max_building_area",
                "floor_area_ratio",
                "building_density",
            },
        ),
        ({"roof": ""}, {"total_height"}),
        ({"base": "x"}, {"total_height"}),
        ({"floors": (FloorText("98.57"),)}, {"total_height"}),
        (
            {"floors": (FloorText("98.57", "1", "3"), FloorText("", "1", "3"))},
            {"total_floor_area", "floor_area_ratio"},
        ),
        (
            {"floors": (FloorText("98.57", "0", "3"),)},
            {"total_floor_area", "floor_area_ratio", "floor_count", "total_height"},
        ),
    ],
)
def test_each_result_needs_only_its_own_inputs(change, hidden):
    result = evaluate(replace(ACCEPTANCE, **change))
    shown = display(result.results)
    assert {name for name, text in shown.items() if text == "—"} == hidden
    assert not result.results.complete


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("124", "124"),
        (" 124,5 ", "124.5"),
        ("98.5750", "98.575"),
        ("0.450", "0.45"),
        ("0,450", "0.45"),
        ("1.234,5", "1234.5"),
    ],
)
def test_accepted_numbers(text, value):
    form = replace(ACCEPTANCE, floors=(FloorText(text, "1", "3"),))
    assert evaluate(form).results.building_area == Decimal(value)


@pytest.mark.parametrize(
    "text",
    ["98.575", "1.000", "abc", "-5", "+5", "1e3", "NaN", "12 5", "0", "0.00", "٣"]
    + ["1" * 16],
)
def test_refused_numbers(text):
    found = problem(replace(ACCEPTANCE, land=text), "land")
    assert found and found.message and not found.missing


@pytest.mark.parametrize("text", ["0", "-1", "1.5", "2.0", "1000", "x", "٣"])
def test_refused_quantities(text):
    form = replace(ACCEPTANCE, floors=(FloorText("50", text, "3"),))
    found = problem(form, "quantity", 0)
    assert found and not found.missing


def test_roof_and_base_may_be_zero_but_not_blank():
    form = replace(ACCEPTANCE, roof="0", base="0")
    assert evaluate(form).results.total_height == Decimal("7.2")
    assert problem(replace(ACCEPTANCE, roof=" "), "roof").missing


def test_extreme_accepted_values_are_displayed():
    form = FormText(
        "0.0000000000001", "0", "0", (FloorText("9" * 15, "999", "9" * 15),)
    )
    assert "—" not in display(evaluate(form).results).values()


def test_rounding_is_half_up_and_trims_areas():
    assert format_percent(Decimal("79.485")) == "79.49%"
    assert format_ratio(Decimal("1.00005")) == "1.0001"
    assert format_area(Decimal("100")) == "100 m²"
    assert format_area(Decimal("1.0005")) == "1.001 m²"


def test_floor_names_follow_the_quantities():
    assert floor_names(["1", "1"]) == ["Tầng 1", "Tầng 2"]
    assert floor_names(["1", "3", "1"]) == ["Tầng 1", "Tầng 2–4", "Tầng 5"]
    assert floor_names(["1", "", "1"]) == ["Tầng 1", "Nhóm 2", "Nhóm 3"]


def test_clipboard_text():
    text = clipboard_text(evaluate(ACCEPTANCE))
    assert text.splitlines() == [
        "Mật độ xây dựng tối đa: 85.20%",
        "Diện tích xây dựng tối đa: 105.648 m²",
        "Diện tích xây dựng: 98.57 m²",
        "Tổng diện tích sàn: 143.57 m²",
        "Số tầng: 2",
        "Hệ số sử dụng đất: 1.1578",
        "Mật độ xây dựng: 79.49%",
        "Tổng chiều cao công trình: 8.45 m",
    ]
