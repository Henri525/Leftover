from app.services.units import to_base


def test_kg_to_g():
    assert to_base(1.5, "kg") == (1500.0, "g")


def test_l_to_ml():
    assert to_base(0.25, "l") == (250.0, "ml")
