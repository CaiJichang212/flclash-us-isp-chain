"""Pure-stdlib SOCKS5 (RFC 1928/1929) and HTTP CONNECT auth probe for US ISP endpoints."""

import base64
import json
import socket
import struct
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from .env import parse_js_config


def _open_channel(
    target_host: str,
    target_port: int,
    via_proxy: Optional[str],
    timeout: float,
) -> socket.socket:
    if not via_proxy:
        return socket.create_connection((target_host, target_port), timeout=timeout)

    parsed = urlparse(via_proxy)
    phost = parsed.hostname or "127.0.0.1"
    pport = parsed.port or 7890
    s = socket.create_connection((phost, pport), timeout=timeout)
    req = (
        f"CONNECT {target_host}:{target_port} HTTP/1.1\r\n"
        f"Host: {target_host}:{target_port}\r\n\r\n"
    ).encode("ascii")
    s.sendall(req)
    resp = s.recv(4096)
    first_line = resp.splitlines()[0].decode("utf-8", errors="replace") if resp else ""
    if " 200 " not in first_line:
        s.close()
        raise ConnectionError(f"Transit CONNECT failed: {first_line or 'empty response'}")
    return s


def _probe_socks5(
    host: str,
    port: int,
    username: str,
    password: str,
    via_proxy: Optional[str],
    timeout: float = 8.0,
) -> Dict[str, Any]:
    s: Optional[socket.socket] = None
    try:
        s = _open_channel(host, port, via_proxy, timeout)
        s.settimeout(timeout)
        # Offer no-auth (0x00) and user/pass (0x02)
        s.sendall(b"\x05\x02\x00\x02")
        greeting = s.recv(2)
        if len(greeting) < 2 or greeting[0] != 5:
            return {
                "status": "PROTOCOL_MISMATCH",
                "error_code": "FLC-E06",
                "detail": f"Invalid SOCKS5 greeting: {list(greeting)}",
            }
        method = greeting[1]
        if method == 0xFF:
            return {
                "status": "PROTOCOL_MISMATCH",
                "error_code": "FLC-E06",
                "detail": "SOCKS5 server rejected all auth methods ([5, 255])",
            }
        if method == 0x02:
            u = username.encode("utf-8")
            p = password.encode("utf-8")
            s.sendall(b"\x01" + bytes([len(u)]) + u + bytes([len(p)]) + p)
            auth = s.recv(2)
            if len(auth) < 2 or auth[1] != 0:
                return {
                    "status": "AUTH_FAILED",
                    "error_code": "FLC-E04",
                    "detail": f"SOCKS5 auth reply {list(auth)} (expected [1, 0])",
                }
        # Verify actual egress via api.ipify.org:80
        dst = b"api.ipify.org"
        s.sendall(b"\x05\x01\x00\x03" + bytes([len(dst)]) + dst + struct.pack("!H", 80))
        conn_rep = s.recv(10)
        if len(conn_rep) < 2 or conn_rep[1] != 0:
            return {
                "status": "UNREACHABLE",
                "error_code": "FLC-E05",
                "detail": f"SOCKS5 CONNECT failed: {list(conn_rep[:4])}",
            }
        s.sendall(
            b"GET /?format=json HTTP/1.1\r\nHost: api.ipify.org\r\nConnection: close\r\n\r\n"
        )
        chunks = []
        while True:
            c = s.recv(4096)
            if not c:
                break
            chunks.append(c)
        body = b"".join(chunks).decode("utf-8", errors="ignore")
        egress_ip = ""
        for line in reversed(body.splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    egress_ip = json.loads(line).get("ip", "")
                    break
                except Exception:
                    pass
        return {
            "status": "OK",
            "error_code": None,
            "egress_ip": egress_ip,
            "detail": f"SOCKS5 auth OK (method={method}), egress={egress_ip or 'unknown'}",
        }
    except Exception as e:
        return {
            "status": "UNREACHABLE",
            "error_code": "FLC-E05",
            "detail": f"{type(e).__name__}: {e}",
        }
    finally:
        if s is not None:
            try:
                s.close()
            except Exception:
                pass


def _probe_http(
    host: str,
    port: int,
    username: str,
    password: str,
    via_proxy: Optional[str],
    timeout: float = 8.0,
) -> Dict[str, Any]:
    s: Optional[socket.socket] = None
    try:
        s = _open_channel(host, port, via_proxy, timeout)
        s.settimeout(timeout)
        token = base64.b64encode(f"{username}:{password}".encode("utf-8")).decode("ascii")
        req = (
            "CONNECT api.ipify.org:80 HTTP/1.1\r\n"
            "Host: api.ipify.org:80\r\n"
            f"Proxy-Authorization: Basic {token}\r\n\r\n"
        ).encode("ascii")
        s.sendall(req)
        resp = s.recv(4096)
        first = resp.splitlines()[0].decode("utf-8", errors="replace") if resp else ""
        if not first:
            return {
                "status": "PROTOCOL_MISMATCH",
                "error_code": "FLC-E06",
                "detail": "Empty HTTP proxy response (port may be SOCKS5-only)",
            }
        if " 200 " in first:
            return {"status": "OK", "error_code": None, "detail": first}
        if " 407 " in first or " 414 " in first or " 403 " in first:
            return {"status": "AUTH_FAILED", "error_code": "FLC-E04", "detail": first}
        return {"status": "PROTOCOL_MISMATCH", "error_code": "FLC-E06", "detail": first}
    except Exception as e:
        return {
            "status": "UNREACHABLE",
            "error_code": "FLC-E05",
            "detail": f"{type(e).__name__}: {e}",
        }
    finally:
        if s is not None:
            try:
                s.close()
            except Exception:
                pass


def probe_isp_from_script(
    script_path: str,
    via_proxy: Optional[str] = "http://127.0.0.1:7890",
    timeout: float = 8.0,
) -> Dict[str, Any]:
    """Probe US ISP endpoint directly and via transit proxy using credentials read from local JS file."""
    cfg = parse_js_config(script_path)
    host = cfg["server"]
    port = int(cfg["port"] or 0)
    proto = (cfg["type"] or "socks5").lower()
    user = cfg["username"]
    pwd = cfg["password"]

    if not host or not port:
        return {
            "verdict": "INVALID_CONFIG",
            "error_code": "FLC-E08",
            "detail": "Missing server or port in US_ISP_CONFIG",
        }

    fn = _probe_socks5 if proto == "socks5" else _probe_http
    direct_res = fn(host, port, user, pwd, via_proxy=None, timeout=timeout)
    chained_res = (
        fn(host, port, user, pwd, via_proxy=via_proxy, timeout=timeout)
        if via_proxy
        else None
    )

    # Classify overall verdict
    if chained_res and chained_res["status"] == "OK":
        verdict = "OK" if direct_res["status"] == "OK" else "OK_VIA_CHAIN_ONLY"
        code = None
    elif not chained_res and direct_res["status"] == "OK":
        verdict = "OK"
        code = None
    elif chained_res and chained_res["status"] == "AUTH_FAILED":
        verdict = "AUTH_FAILED"
        code = "FLC-E04"
    elif chained_res and chained_res["status"] == "PROTOCOL_MISMATCH":
        verdict = "PROTOCOL_MISMATCH"
        code = "FLC-E06"
    elif direct_res["status"] == "AUTH_FAILED" and not chained_res:
        verdict = "CN_DIRECT_BLOCKED_OR_AUTH_FAILED"
        code = "FLC-E04"
    else:
        verdict = "UNREACHABLE"
        code = "FLC-E05"

    return {
        "server": host,
        "port": port,
        "protocol": proto,
        "verdict": verdict,
        "error_code": code,
        "direct": direct_res,
        "chained": chained_res,
    }
