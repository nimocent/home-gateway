#!/usr/bin/env python3
"""Front door: / -> ok, /sub?token= -> base64 subscription, /ws -> mihomo VLESS-WS."""
import asyncio, base64, json, os, urllib.parse

PORT = int(os.environ.get("PORT", "8080"))
UUID = os.environ.get("UUID", "")
SUB_TOKEN = os.environ.get("SUB_TOKEN", "")
HOST = os.environ.get("PUBLIC_HOST", "")

async def pipe(reader, writer):
    try:
        while True:
            data = await reader.read(65536)
            if not data:
                break
            writer.write(data)
            await writer.drain()
    except Exception:
        pass
    finally:
        try: writer.close()
        except Exception: pass

async def handle(reader, writer):
    try:
        head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=15)
    except Exception:
        writer.close(); return
    line = head.split(b"\r\n", 1)[0].decode("latin1")
    parts = line.split(" ")
    path = parts[1] if len(parts) > 1 else "/"
    parsed = urllib.parse.urlparse(path)
    if parsed.path == "/ws":
        try:
            up_r, up_w = await asyncio.open_connection("127.0.0.1", 18080)
        except Exception:
            writer.write(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n")
            await writer.drain(); writer.close(); return
        up_w.write(head); await up_w.drain()
        await asyncio.gather(pipe(reader, up_w), pipe(up_r, writer))
        return
    if parsed.path == "/sub":
        qs = urllib.parse.parse_qs(parsed.query)
        if not SUB_TOKEN or qs.get("token", [""])[0] != SUB_TOKEN:
            body, code = b"not found", 404
        else:
            host = HOST
            if not host:
                for h in head.split(b"\r\n"):
                    if h.lower().startswith(b"host:"):
                        host = h.split(b":", 1)[1].strip().decode().split(":")[0]
            link = (f"vless://{UUID}@{host}:443?encryption=none&security=tls"
                    f"&type=ws&host={host}&path=%2Fws#"
                    + urllib.parse.quote("家宽出口(日韩泰越)"))
            body, code = base64.b64encode(link.encode()), 200
    elif parsed.path in ("/", "/healthz"):
        body, code = b"ok", 200
    else:
        body, code = b"not found", 404
    writer.write(f"HTTP/1.1 {code} OK\r\nContent-Type: text/plain\r\n"
                 f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
    await writer.drain(); writer.close()

async def main():
    srv = await asyncio.start_server(handle, "0.0.0.0", PORT)
    print(f"front door on {PORT}", flush=True)
    async with srv:
        await srv.serve_forever()

if __name__ == "__main__":
    asyncio.run(main())
