import json
from io import BytesIO

import pytest
from fastapi import HTTPException

import finance_kpis


class FakeResponse:
    status = 202

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps({'accepted': True}).encode()


def test_publish_requires_configured_service_credential(monkeypatch):
    monkeypatch.setattr(finance_kpis, 'NOVA_SERVICE_TOKEN', '')
    monkeypatch.setattr(finance_kpis, 'snapshot', lambda authorization: {
        'observations': [{'kpi_key': 'total_supply_chain_cost', 'value': 10}]
    })
    with pytest.raises(HTTPException) as exc:
        finance_kpis.publish('Bearer human-token')
    assert exc.value.status_code == 503
    assert exc.value.detail == 'nova_service_identity_not_configured'


def test_publish_uses_bearer_service_credential_not_permission_header(monkeypatch):
    monkeypatch.setattr(finance_kpis, 'NOVA_SERVICE_TOKEN', 'service-secret')
    monkeypatch.setattr(finance_kpis, 'snapshot', lambda authorization: {
        'observations': [{'kpi_key': 'total_supply_chain_cost', 'value': 10}]
    })
    captured = {}

    def fake_urlopen(request, timeout):
        captured['authorization'] = request.get_header('Authorization')
        captured['permissions'] = request.get_header('X-ung-permissions')
        captured['timeout'] = timeout
        return FakeResponse()

    monkeypatch.setattr(finance_kpis.urllib.request, 'urlopen', fake_urlopen)
    result = finance_kpis.publish('Bearer human-token')
    assert result['status'] == 'published'
    assert captured == {
        'authorization': 'Bearer service-secret',
        'permissions': None,
        'timeout': 8
    }
