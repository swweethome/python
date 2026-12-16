import pytest

from bank.models.customer import Customer


def test_customer_creation():
    customer = Customer(
        customer_id="client_01",
        full_name="Анна Петрова",
        email="anna@example.com",
    )

    assert customer.customer_id == "client_01"
    assert customer.full_name == "Анна Петрова"
    assert customer.email == "anna@example.com"
    assert customer.account_ids == []


@pytest.mark.parametrize(
    "email",
    [
        "",
        "example.com",
        "anna@",
        "@example.com",
        "anna@example",
        "anna pet@example.com",
    ],
)
def test_invalid_email(email):
    with pytest.raises(ValueError, match="email"):
        Customer("client_01", "Анна Петрова", email)


def test_customer_accounts_are_independent():
    first = Customer("client_01", "Анна Петрова", "anna@example.com")
    second = Customer("client_02", "Иван Сидоров", "ivan@example.com")

    first.account_ids.append("account_01")

    assert first.account_ids == ["account_01"]
    assert second.account_ids == []