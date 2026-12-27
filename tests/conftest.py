"""Shared test setup."""

import socket

import pytest


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail any test that tries to reach the network."""

    def refuse(*args, **kwargs):
        pytest.fail("Tests must not use the network", pytrace=False)

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
