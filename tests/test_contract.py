from fastapi.testclient import TestClient
import app as app_module
from app import app

client = TestClient(app)


def test_health_and_readiness_remain_public():
    assert client.get('/health').status_code == 200
    assert client.get('/ready').status_code == 200


def test_ledger_rejects_missing_bearer_token():
    assert client.get('/v1/ledger').status_code == 401


def test_ledger_rejects_forged_permission_header():
    response = client.get('/v1/ledger', headers={'X-UNG-Permissions': 'midas.ledger.read'})
    assert response.status_code == 401


def test_ledger_uses_janus_verified_principal(monkeypatch):
    calls = []

    def fake_require_permission(permission, authorization):
        calls.append((permission, authorization))
        return {'id': 'test-user', 'permissions': [permission]}

    monkeypatch.setattr(app_module, 'require_permission', fake_require_permission)
    response = client.get('/v1/ledger', headers={'Authorization': 'Bearer test-token'})
    assert response.status_code == 200
    assert calls == [('midas.ledger.read', 'Bearer test-token')]
