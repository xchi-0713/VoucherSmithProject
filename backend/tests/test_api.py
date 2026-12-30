"""接口测试：登录、X-User-Id 权限、会话与凭证归属（httpx ASGI，内存 SQLite）。"""
import asyncio
from collections.abc import AsyncIterator

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.core.password import hash_password
from app.db.base import Base
from app.db.init_db import seed
from app.db.models import User
from app.db.session import init_engine
from app.main import app


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    eng = init_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSession(eng) as s:
        await seed(s)
        s.add_all([
            User(username="alice", password_hash=hash_password("pw"), full_name="A", role="user"),
            User(username="bob", password_hash=hash_password("pw"), full_name="B", role="user"),
        ])
        await s.commit()
    yield eng
    await eng.dispose()


@pytest.fixture
async def client(engine: AsyncEngine) -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        yield c


async def _login(client: httpx.AsyncClient, username: str) -> dict:
    r = await client.post("/api/auth/login", json={"username": username, "password": "pw"})
    assert r.status_code == 200, r.text
    return r.json()


async def test_login_and_reject_wrong_password(client):
    r = await client.post("/api/auth/login", json={"username": "alice", "password": "pw"})
    assert r.status_code == 200
    body = r.json()
    assert body["username"] == "alice"

    r = await client.post("/api/auth/login", json={"username": "alice", "password": "bad"})
    assert r.status_code == 401


async def test_missing_user_id_header(client):
    r = await client.get("/api/sessions")
    assert r.status_code == 401


async def test_session_isolation(client):
    alice = await _login(client, "alice")
    bob = await _login(client, "bob")
    ha = {"X-User-Id": str(alice["id"])}
    hb = {"X-User-Id": str(bob["id"])}

    # alice 建会话
    r = await client.post("/api/sessions", json={}, headers=ha)
    assert r.status_code == 200
    sid = r.json()["id"]

    # bob 看不到也访问不了 alice 的会话
    r = await client.get("/api/sessions", headers=hb)
    assert all(s["id"] != sid for s in r.json())
    r = await client.get(f"/api/sessions/{sid}/messages", headers=hb)
    assert r.status_code == 403
    r = await client.post(f"/api/chat/sessions/{sid}/messages", json={"content": "hi"}, headers=hb)
    assert r.status_code in (403, 404)


async def test_voucher_crud_and_isolation(client):
    alice = await _login(client, "alice")
    bob = await _login(client, "bob")
    ha = {"X-User-Id": str(alice["id"])}
    hb = {"X-User-Id": str(bob["id"])}

    # alice 手工建凭证
    payload = {
        "voucher_date": "2026-12-01",
        "summary": "测试凭证",
        "lines": [
            {"summary": "报销", "account_code": "660201", "debit": "100.00", "credit": "0"},
            {"summary": "报销", "account_code": "224101", "debit": "0", "credit": "100.00"},
        ],
    }
    r = await client.post("/api/vouchers", json=payload, headers=ha)
    assert r.status_code == 201, r.text
    v = r.json()
    assert v["voucher_no"] == "记-2026-0001"
    assert v["total"] == "100.00"

    # 借贷不平 → 422
    bad = {**payload, "lines": [
        {"summary": "a", "account_code": "660201", "debit": "100.00", "credit": "0"},
        {"summary": "b", "account_code": "224101", "debit": "0", "credit": "90.00"},
    ]}
    r = await client.post("/api/vouchers", json=bad, headers=ha)
    assert r.status_code == 422

    # bob 访问 alice 的凭证 → 403
    r = await client.get(f"/api/vouchers/{v['id']}", headers=hb)
    assert r.status_code == 403

    # alice 作废（软删除）
    r = await client.post(f"/api/vouchers/{v['id']}/void", json={"reason": "测试作废"}, headers=ha)
    assert r.status_code == 200
    assert r.json()["status"] == "void"

    # 再访问仍存在
    r = await client.get(f"/api/vouchers/{v['id']}", headers=ha)
    assert r.status_code == 200


async def test_accounts_listing(client):
    alice = await _login(client, "alice")
    r = await client.get("/api/accounts", headers={"X-User-Id": str(alice["id"])})
    assert r.status_code == 200
    codes = {a["code"] for a in r.json()}
    assert "660201" in codes and "1001" in codes
