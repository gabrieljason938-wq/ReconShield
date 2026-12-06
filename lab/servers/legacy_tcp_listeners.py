"""
ReconShield Test Lab: Legacy TCP Service Listeners
Provides lightweight, non-exploitative TCP socket listeners that emit service banners:
- Mock SSH on port 2222: "SSH-2.0-OpenSSH_7.4p1 Debian-10+deb9u7"
- Mock FTP on port 2121: "220 (vsFTPd 2.3.4)"
- Mock SMTP on port 2525: "220 mail.reconshield.local ESMTP Postfix (Ubuntu)"
"""

import asyncio
import sys

SERVICES = [
    {
        "name": "Mock SSH",
        "port": 2222,
        "banner": b"SSH-2.0-OpenSSH_7.4p1 Debian-10+deb9u7\r\n",
    },
    {
        "name": "Mock FTP",
        "port": 2121,
        "banner": b"220 (vsFTPd 2.3.4)\r\n",
    },
    {
        "name": "Mock SMTP",
        "port": 2525,
        "banner": b"220 mail.reconshield.local ESMTP Postfix (Ubuntu)\r\n",
    },
]


async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, banner: bytes):
    try:
        writer.write(banner)
        await writer.drain()
        await asyncio.sleep(0.5)
    except Exception:
        pass
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass


async def start_service(name: str, port: int, banner: bytes):
    async def _handler(r, w):
        await handle_client(r, w, banner)

    server = await asyncio.start_server(_handler, "0.0.0.0", port)
    print(f"[*] {name} listener running on port {port}")
    return server


async def main():
    servers = []
    for svc in SERVICES:
        srv = await start_service(svc["name"], svc["port"], svc["banner"])
        servers.append(srv)

    print("[*] All Legacy TCP listeners active.")
    try:
        await asyncio.gather(*(s.serve_forever() for s in servers))
    except (asyncio.CancelledError, KeyboardInterrupt):
        for s in servers:
            s.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nTCP Listeners terminated.")
