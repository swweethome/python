import pytest

from bank.exceptions import AccountNotFoundError
from bank.models.customer import Customer
from bank.models.account import DebitAccount


def test_add_and_get_customer(repository):
    customer = Customer("c1", "Анна Иванова", "anna@example.com")

    repository.add_customer(customer)

    assert repository.get_customer("c1") is customer


def test_duplicate_customer(repository, customer):
    with pytest.raises(ValueError, match="Клиент с таким ID уже существует"):
        repository.add_customer(customer)


def test_customer_not_found(repository):
    with pytest.raises(KeyError, match="Клиент missing не найден"):
        repository.get_customer("missing")


def test_add_and_get_account(repository, customer):
    account = DebitAccount("a1", customer.customer_id)

    repository.add_account(account)

    assert repository.get_account("a1") is account
    assert "a1" in customer.account_ids


def test_duplicate_account(repository, customer):
    account = DebitAccount("a1", customer.customer_id)

    repository.add_account(account)

    with pytest.raises(ValueError, match="Счёт с таким ID уже существует"):
        repository.add_account(account)


def test_account_without_customer(repository):
    account = DebitAccount("a1", "missing")

    with pytest.raises(KeyError, match="Клиент missing не найден"):
        repository.add_account(account)


def test_account_not_found(repository):
    with pytest.raises(AccountNotFoundError, match="Счёт missing не найден"):
        repository.get_account("missing")

def test_remove_account(repository, customer):
    account = DebitAccount("a1", customer.customer_id)

    repository.add_account(account)
    repository.remove_account("a1")

    assert "a1" not in customer.account_ids

    with pytest.raises(AccountNotFoundError, match="Счёт a1 не найден"):
        repository.get_account("a1")


def test_get_customer_accounts(repository, customer):
    first = DebitAccount("a1", customer.customer_id)
    second = DebitAccount("a2", customer.customer_id)

    repository.add_account(first)
    repository.add_account(second)

    assert repository.get_customer_accounts(
        customer.customer_id
    ) == [first, second]


def test_customer_without_accounts(repository, customer):
    assert repository.get_customer_accounts(
        customer.customer_id
    ) == []