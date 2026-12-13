import pytest
from pydantic import ValidationError

from kuberai.clients.schema import ClientIn


def test_name_is_required_and_stripped():
    c = ClientIn(name="  Acme Corp  ")
    assert c.name == "Acme Corp"


def test_blank_name_is_rejected():
    with pytest.raises(ValidationError):
        ClientIn(name="   ")


def test_optional_fields_default_to_none():
    c = ClientIn(name="Acme")
    assert c.email is None
    assert c.gstin is None
