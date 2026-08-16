"""
test_auth.py – Quick smoke test for the authentication system.

Run with:  python tests/test_auth.py
(Make sure the server is NOT running, this tests directly via TestClient)
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure backend root is importable
_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

import asyncio
from database import init_db


async def _init():
    await init_db()

asyncio.run(_init())

from fastapi.testclient import TestClient
from api.server import app

client = TestClient(app)

PASS = "[PASS]"
FAIL = "[FAIL]"


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["version"] == "2.0.0"
    print(f"{PASS} Health check")


def test_register():
    r = client.post("/api/auth/register", json={
        "email": "test@example.com",
        "full_name": "Test User",
        "password": "TestPass123!",
    })
    assert r.status_code == 200, f"Register failed: {r.json()}"
    data = r.json()
    assert data["success"] is True
    assert data["user"]["email"] == "test@example.com"
    print(f"{PASS} Register new user")


def test_register_duplicate():
    r = client.post("/api/auth/register", json={
        "email": "test@example.com",
        "full_name": "Test User 2",
        "password": "TestPass123!",
    })
    assert r.status_code == 409, "Should reject duplicate email"
    print(f"{PASS} Reject duplicate registration")


def test_login():
    r = client.post("/api/auth/login", json={
        "email": "test@example.com",
        "password": "TestPass123!",
    })
    assert r.status_code == 200, f"Login failed: {r.json()}"
    data = r.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["user"]["email"] == "test@example.com"
    print(f"{PASS} Login returns JWT tokens")
    return data["access_token"], data["refresh_token"]


def test_login_wrong_password():
    r = client.post("/api/auth/login", json={
        "email": "test@example.com",
        "password": "WrongPassword!",
    })
    assert r.status_code == 401
    print(f"{PASS} Reject wrong password")


def test_me(access_token: str):
    r = client.get("/api/auth/me", headers={
        "Authorization": f"Bearer {access_token}",
    })
    assert r.status_code == 200, f"Me failed: {r.json()}"
    data = r.json()
    assert data["email"] == "test@example.com"
    print(f"{PASS} Get current user profile")


def test_update_profile(access_token: str):
    r = client.put("/api/auth/me", 
        headers={"Authorization": f"Bearer {access_token}"},
        json={"full_name": "Updated Name"},
    )
    assert r.status_code == 200
    assert r.json()["full_name"] == "Updated Name"
    print(f"{PASS} Update profile")


def test_protected_without_token():
    r = client.post("/api/query/text", json={"query": "How to file FIR?"})
    assert r.status_code == 401, "Query endpoint should require auth"
    print(f"{PASS} Query endpoint requires authentication")


def test_refresh(refresh_token: str):
    r = client.post("/api/auth/refresh", json={
        "refresh_token": refresh_token,
    })
    assert r.status_code == 200, f"Refresh failed: {r.json()}"
    data = r.json()
    assert "access_token" in data
    print(f"{PASS} Refresh token works")


def test_admin_login():
    r = client.post("/api/auth/login", json={
        "email": "admin@qanoonagahi.pk",
        "password": "admin123",
    })
    assert r.status_code == 200
    data = r.json()
    assert data["user"]["role"] == "admin"
    print(f"{PASS} Admin login works")


def test_logout(access_token: str):
    r = client.post("/api/auth/logout", headers={
        "Authorization": f"Bearer {access_token}",
    })
    assert r.status_code == 200
    assert r.json()["success"] is True
    print(f"{PASS} Logout endpoint works")


if __name__ == "__main__":
    print("=" * 50)
    print("Qanoon Agahi Auth System - Smoke Tests")
    print("=" * 50)
    
    try:
        test_health()
        test_register()
        test_register_duplicate()
        access_token, refresh_token = test_login()
        test_login_wrong_password()
        test_me(access_token)
        test_update_profile(access_token)
        test_protected_without_token()
        test_refresh(refresh_token)
        test_admin_login()
        test_logout(access_token)
        
        print("=" * 50)
        print(f"All 11 tests passed!")
        print("=" * 50)
    except AssertionError as e:
        print(f"\n{FAIL} Test failed: {e}")
    except Exception as e:
        print(f"\n{FAIL} Unexpected error: {e}")
        import traceback
        traceback.print_exc()
