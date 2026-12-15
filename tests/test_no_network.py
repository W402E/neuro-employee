# -*- coding: utf-8 -*-
"""В рантайме не должно быть обращений во внешнюю сеть."""
import socket

import core

LOOPBACK = {"127.0.0.1", "::1", "localhost"}


def test_no_external_network(monkeypatch):
    attempts = []

    def guarded_connect(self, address):
        host = address[0] if isinstance(address, tuple) else str(address)
        attempts.append(host)
        if host not in LOOPBACK:
            raise AssertionError("внешняя сеть запрещена: %r" % (address,))
        # Локальный движок может быть выключен — приложение обязано это пережить.
        raise ConnectionRefusedError("локальный движок недоступен")

    monkeypatch.setattr(socket.socket, "connect", guarded_connect)

    assert core.engine_live() is False
    records = core.load_base()
    result = core.search_base("Как часто проверяют дымовые и вентиляционные каналы?", records)
    assert result
    assert all(host in LOOPBACK for host in attempts)
