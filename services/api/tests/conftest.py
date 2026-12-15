"""Test harness.

Tests run against a real mongod started on a free port with a replica set, not
a mock: transactions arrive in Phase 3 and the harness should not need rewriting
then. If mongod is not on PATH the suite skips instead of pretending to pass.
"""

from __future__ import annotations

import os
import secrets
import shutil
import socket
import subprocess
import time
import uuid
from collections.abc import AsyncIterator, Iterator

import httpx
import pymongo
import pytest
from asgi_lifespan import LifespanManager


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _wait_for(predicate, *, timeout: float, what: str) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if predicate():
                return
        except pymongo.errors.PyMongoError:
            pass
        time.sleep(0.2)
    raise RuntimeError(f"Timed out waiting for {what}")


@pytest.fixture(scope="session")
def mongo_uri() -> Iterator[str]:
    external = os.environ.get("MONGO_TEST_URI")
    if external:
        yield external
        return

    binary = shutil.which("mongod")
    if binary is None:
        pytest.skip("mongod is not installed; set MONGO_TEST_URI or run docker compose up -d")

    port = _free_port()
    dbpath = os.path.join(os.getcwd(), ".pytest-mongo", f"run-{uuid.uuid4().hex[:8]}")
    os.makedirs(dbpath, exist_ok=True)

    process = subprocess.Popen(  # noqa: S603
        [
            binary,
            "--dbpath",
            dbpath,
            "--port",
            str(port),
            "--replSet",
            "rs0",
            "--bind_ip",
            "127.0.0.1",
            "--nounixsocket",
            "--quiet",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )

    direct = (f"mongodb://127.0.0.1:{port}/?directConnection=true",)
    client = pymongo.MongoClient(direct[0], serverSelectionTimeoutMS=300)

    try:
        _wait_for(
            lambda: client.admin.command("ping"), timeout=30, what="mongod to accept connections"
        )

        try:
            client.admin.command(
                "replSetInitiate",
                {"_id": "rs0", "members": [{"_id": 0, "host": f"127.0.0.1:{port}"}]},
            )
        except pymongo.errors.OperationFailure as exc:
            if "already initialized" not in str(exc):
                raise

        _wait_for(
            lambda: client.admin.command("hello").get("isWritablePrimary") is True,
            timeout=30,
            what="replica set primary",
        )
        yield f"mongodb://127.0.0.1:{port}/?replicaSet=rs0"
    finally:
        client.close()
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
        shutil.rmtree(dbpath, ignore_errors=True)


@pytest.fixture
async def app(mongo_uri: str) -> AsyncIterator[httpx.ASGITransport]:
    signing_key = secrets.token_urlsafe(32)
    otp_key = secrets.token_urlsafe(32)
    os.environ.update(
        {
            "APP_ENV": "test",
            "MONGO_URI": mongo_uri,
            "MONGO_DB": f"fooddelivery_test_{uuid.uuid4().hex[:8]}",
            "DEV_OTP_ECHO": "true",
            "RATE_LIMIT_ENABLED": "true",
            "LOG_LEVEL": "WARNING",
        }
    )
    os.environ["JWT_SECRET"] = signing_key
    os.environ["OTP_SECRET"] = otp_key
    os.environ.pop("REDIS_URL", None)

    from app.core.config import get_settings

    get_settings.cache_clear()
    from app.main import create_app

    application = create_app(get_settings())
    async with LifespanManager(application):
        yield application


@pytest.fixture
async def client(app) -> AsyncIterator[httpx.AsyncClient]:
    from app.db.client import get_database

    database = get_database()
    for collection_name in await database.list_collection_names():
        await database[collection_name].delete_many({})

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
