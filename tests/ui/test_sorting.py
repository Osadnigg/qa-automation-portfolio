import allure
import pytest

pytestmark = [pytest.mark.ui, allure.epic("UI"), allure.feature("Sorting")]


@pytest.mark.parametrize(
    "option, key, reverse",
    [
        ("az", "name", False),
        ("za", "name", True),
        ("lohi", "price", False),
        ("hilo", "price", True),
    ],
    ids=["name_a_to_z", "name_z_to_a", "price_low_to_high", "price_high_to_low"],
)
def test_sorting(inventory, option, key, reverse):
    inventory.sort_by(option)

    values = inventory.item_names() if key == "name" else inventory.item_prices()
    assert values == sorted(values, reverse=reverse)
