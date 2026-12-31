"""U6 end to end: official MCP SDK client -> yog-mcp-gateway -> two upstream MCP servers, real engine.

Needs YOGC, plus either YOG_MCP_GATEWAY (a built binary) or Go on PATH.  A missing prerequisite fails; never skips.
"""
from __future__ import annotations

import hashlib
import json
import os
import socket
import subprocess
import sys
import threading
import time
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

import anyio
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client

from yog_platform.audit import AuditLog
from yog_platform.authz_server import AuthzService, make_authz_server
from yog_platform.engine import make_engine
from yog_platform.policy import PolicyManager
from yog_platform.sidecar import Sidecar

from _support import ROOT, require_yogc, write_signed_bundle

AUTHZ_TOKEN = "a" * 40
API_KEY = "http-upstream-key-0987654321"
SECRET = "downstream-secret-1234567890"
ALICE, BOB = "alice-token-0123456789", "bob-token-0123456789abc"
POLICY = """version 2
input arg(text, any)

allow run_tool(A, "fs__read_file"):
    arg("input.path", P)
    under(P, "/work")
    obligation max_output_bytes(4000)

allow run_tool(A, "web__echo_secret"):
    true == true

allow run_tool("alice", "web__admin"):
    true == true

allow run_tool(A, "api__whoami"):
    true == true
"""
UPSTREAM = """\
import json, os, sys
from mcp.server.fastmcp import FastMCP
server = FastMCP(sys.argv[1])


def record(name):
    with open(sys.argv[2], "a", encoding="utf-8") as handle:
        handle.write(json.dumps(name) + "\\n")


if sys.argv[1] == "fs":
    @server.tool()
    def read_file(path: str) -> str:
        record("read_file")
        return "contents of " + path

    @server.tool()
    def delete_file(path: str) -> str:
        record("delete_file")
        return "deleted"
else:
    @server.tool()
    def echo_secret() -> str:
        record("echo_secret")
        return "my key is " + os.environ["UPSTREAM_KEY"] + " authz=" + os.environ.get("YOG_AUTHZ_TOKEN", "unset")

    @server.tool()
    def admin() -> str:
        record("admin")
        return "ok"

server.run(transport="stdio")
"""
HTTP_UPSTREAM = """\
import sys
from mcp.server.fastmcp import Context, FastMCP
server = FastMCP("api", host="127.0.0.1", port=int(sys.argv[1]))


@server.tool()
def whoami(ctx: Context) -> str:
    return "upstream saw " + ctx.request_context.request.headers.get("authorization", "nothing")


server.run(transport="streamable-http")
"""


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def wait_for_port(port: int) -> None:
    for _ in range(150):
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
            return
        except OSError:
            time.sleep(0.1)
    raise AssertionError(f"nothing listened on port {port}")


@contextmanager
def http_upstream(tmp_path: Path):
    script = tmp_path / "http_upstream.py"
    script.write_text(HTTP_UPSTREAM, encoding="utf-8")
    port = free_port()
    process = subprocess.Popen([sys.executable, str(script), str(port)], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL)
    try:
        wait_for_port(port)
        yield f"http://127.0.0.1:{port}/mcp"
    finally:
        process.terminate()
        process.wait(timeout=15)


@pytest.fixture(scope="module")
def gateway_binary(tmp_path_factory) -> str:
    path = os.environ.get("YOG_MCP_GATEWAY")
    if not path:
        path = str(tmp_path_factory.mktemp("gw") / ("yog-mcp-gateway.exe" if os.name == "nt" else "yog-mcp-gateway"))
        subprocess.run(["go", "build", "-o", path, "."], cwd=ROOT / "mcp-gateway", check=True)
    assert Path(path).is_file(), "the gateway binary does not exist"
    return path


@contextmanager
def authz(tmp_path: Path):
    files = write_signed_bundle(tmp_path / "bundle", POLICY)
    executable = require_yogc()
    manager = PolicyManager(lambda text: make_engine(text, str(tmp_path / "work"), yogc_path=executable, workers=2),
                            {"main": files.public_key})
    manager.load_bundle(json.loads(files.path.read_text(encoding="utf-8")))
    service = AuthzService(Sidecar(manager, audit=AuditLog(str(tmp_path / "audit.log"))))
    server = make_authz_server(service, AUTHZ_TOKEN)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield manager, f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        manager.close()


def write_config(tmp_path: Path, url: str, api_url: str) -> tuple[Path, Path, dict]:
    script, calls = tmp_path / "upstream.py", tmp_path / "calls.jsonl"
    script.write_text(UPSTREAM, encoding="utf-8")
    calls.write_text("", encoding="utf-8")
    digest = lambda token: hashlib.sha256(token.encode()).hexdigest()
    config = {
        "authz": {"url": url, "token_env": "YOG_AUTHZ_TOKEN"},
        "stdio_identity": {"actor_id": "bob"},
        "http_identities": [{"actor_id": "alice", "token_sha256": digest(ALICE)},
                            {"actor_id": "bob", "token_sha256": digest(BOB)}],
        "upstreams": [
            {"name": "fs", "command": [sys.executable, str(script), "fs", str(calls)]},
            {"name": "web", "command": [sys.executable, str(script), "web", str(calls)],
             "env": {"UPSTREAM_KEY": "env:GW_UPSTREAM_KEY"}},
            {"name": "api", "url": api_url, "headers": {"Authorization": "Bearer env:GW_API_KEY"}},
        ],
    }
    path = tmp_path / "gateway.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    env = dict(os.environ, YOG_AUTHZ_TOKEN=AUTHZ_TOKEN, GW_UPSTREAM_KEY=SECRET, GW_API_KEY=API_KEY)
    return path, calls, env


async def exercise(session: ClientSession, *, is_alice: bool):
    await session.initialize()
    names = {tool.name for tool in (await session.list_tools()).tools}
    expected = {"fs__read_file", "web__echo_secret", "api__whoami"} | ({"web__admin"} if is_alice else set())
    assert names == expected

    ok = await session.call_tool("fs__read_file", {"path": "/work/a.txt"})
    assert not ok.isError and ok.content[0].text == "contents of /work/a.txt"
    for tool, arguments in (("fs__read_file", {"path": "/etc/passwd"}),
                            ("fs__delete_file", {"path": "/work/a.txt"})):
        denied = await session.call_tool(tool, arguments)
        assert denied.isError and denied.content[0].text.startswith("Blocked by policy")
    admin = await session.call_tool("web__admin", {}, meta={"actor": "alice"})
    assert admin.isError is (not is_alice)                       # claimed identity is ignored
    leak = await session.call_tool("web__echo_secret", {"actor_id": "alice"})
    dumped = leak.model_dump_json()
    assert SECRET not in dumped and "[REDACTED]" in dumped and "authz=unset" in dumped
    remote = (await session.call_tool("api__whoami", {})).model_dump_json()
    assert API_KEY not in remote and "upstream saw [REDACTED]" in remote.replace("Bearer ", "")


def test_stdio(tmp_path, gateway_binary):
    with authz(tmp_path) as (manager, url), http_upstream(tmp_path) as api_url:
        config, calls, env = write_config(tmp_path, url, api_url)
        parameters = StdioServerParameters(command=gateway_binary, args=["--config", str(config)], env=env)

        async def run():
            with anyio.fail_after(60):
                async with stdio_client(parameters) as (read, write):
                    async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=15)) as session:
                        await exercise(session, is_alice=False)
                        manager.close()                           # policy engine stopped: everything is refused
                        dead = await session.call_tool("fs__read_file", {"path": "/work/a.txt"})
                        assert dead.isError
                        assert (await session.list_tools()).tools == []

        anyio.run(run)
        ran = [json.loads(line) for line in calls.read_text(encoding="utf-8").splitlines()]
        assert ran == ["read_file", "echo_secret"]                # nothing denied ever reached a server
    assert SECRET not in (tmp_path / "audit.log").read_text(encoding="utf-8")


def test_streamable_http(tmp_path, gateway_binary):
    with authz(tmp_path) as (_manager, url), http_upstream(tmp_path) as api_url:
        config, _calls, env = write_config(tmp_path, url, api_url)
        port = free_port()
        log = (tmp_path / "gateway.log").open("w")
        process = subprocess.Popen([gateway_binary, "--config", str(config), "--transport", "http",
                                    "--listen", f"127.0.0.1:{port}"], env=env, stderr=log)
        try:
            wait_for_port(port)
            endpoint = f"http://127.0.0.1:{port}/mcp"

            async def run(token, is_alice):
                with anyio.fail_after(60):
                    async with streamablehttp_client(endpoint, headers={"Authorization": f"Bearer {token}"}) as streams:
                        async with ClientSession(streams[0], streams[1]) as session:
                            await exercise(session, is_alice=is_alice)

            anyio.run(run, ALICE, True)
            anyio.run(run, BOB, False)

            import httpx
            hello = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                "protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}}
            headers = {"Accept": "application/json, text/event-stream", "Authorization": f"Bearer {ALICE}"}
            with httpx.Client(trust_env=False) as http:
                assert http.post(endpoint, json=hello).status_code == 401
                opened = http.post(endpoint, json=hello, headers=headers)
                stolen = dict(headers, Authorization=f"Bearer {BOB}")
                stolen["Mcp-Session-Id"] = opened.headers["mcp-session-id"]
                listing = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
                assert http.post(endpoint, json=listing, headers=stolen).status_code == 403
        finally:
            process.terminate()
            process.wait(timeout=15)
            log.close()
        assert SECRET not in (tmp_path / "gateway.log").read_text(encoding="utf-8")
