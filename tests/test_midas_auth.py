import json
import urllib.error
from io import BytesIO

import pytest
from fastapi import HTTPException

import midas_auth


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps(self.payload).encode()


def test_specific_permission_allows_access():
    assert midas_auth.permission_allowed({'permissions': ['midas.ap.read']}, 'midas.ap.read') is True


def test_admin_override_allows_access():
    assert midas_auth.permission_allowed({'permissions': ['ung.admin']}, 'midas.payments.write') is True


def test_missing_permission_denies_access():
    assert midas_auth.permission_allowed({'permissions': ['midas.ap.read']}, 'midas.payments.write') is False


def test_missing_bearer_token_returns_401():
    with pytest.raises(HTTPException) as exc:
        midas_auth.require_permission('midas.ledger.read', None)
    assert exc.value.status_code == 401


def test_successful_janus_introspection_returns_principal(monkeypatch):
    monkeypatch.setattr(midas_auth, 'JANUS_BASE_URL', 'https://janus.example')
    monkeypatch.setattr(midas_auth.urllib.request, 'urlopen', lambda req, timeout: FakeResponse({
        'principal': {'id': 'user-1', 'permissions': ['midas.ledger.read']}
    }))
    principal = midas_auth.require_permission('midas.ledger.read', 'Bearer valid-token')
    assert principal['id'] == 'user-1'


def test_insufficient_permission_returns_403(monkeypatch):
    monkeypatch.setattr(midas_auth, 'JANUS_BASE_URL', 'https://janus.example')
    monkeypatch.setattr(midas_auth.urllib.request, 'urlopen', lambda req, timeout: FakeResponse({
        'principal': {'id': 'user-1', 'permissions': ['midas.ap.read']}
    }))
    with pytest.raises(HTTPException) as exc:
        midas_auth.require_permission('midas.ledger.post', 'Bearer valid-token')
    assert exc.value.status_code == 403


def test_invalid_janus_token_returns_401(monkeypatch):
    monkeypatch.setattr(midas_auth, 'JANUS_BASE_URL', 'https://janus.example')

    def reject(req, timeout):
        raise urllib.error.HTTPError(req.full_url, 401, 'invalid token', {}, BytesIO(b''))

    monkeypatch.setattr(midas_auth.urllib.request, 'urlopen', reject)
    with pytest.raises(HTTPException) as exc:
        midas_auth.require_permission('midas.ledger.read', 'Bearer invalid-token')
    assert exc.value.status_code == 401


def test_janus_unavailable_fails_closed_with_503(monkeypatch):
    monkeypatch.setattr(midas_auth, 'JANUS_BASE_URL', 'https://janus.example')

    def unavailable(req, timeout):
        raise OSError('connection refused')

    monkeypatch.setattr(midas_auth.urllib.request, 'urlopen', unavailable)
    with pytest.raises(HTTPException) as exc:
        midas_auth.require_permission('midas.ledger.read', 'Bearer valid-token')
    assert exc.value.status_code == 503
