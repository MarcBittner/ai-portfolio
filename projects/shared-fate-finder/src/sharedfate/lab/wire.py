"""A small HTTP/1.1 client and server on asyncio streams, for the processes of the lab.

They sit in the path of every measured request, so they do as little as possible. Bodies need a
Content-Length; that is all the lab uses.
"""

import asyncio
import json
import socket
from collections.abc import Awaitable, Callable

LIMIT = 2**20


async def read_message(reader: asyncio.StreamReader) -> tuple[bytes, bytes]:
    """(head with its blank line, body)."""
    head = await reader.readuntil(b"\r\n\r\n")
    length = 0
    for line in head.split(b"\r\n")[1:]:
        if line[:15].lower() == b"content-length:":
            length = int(line[15:])
    return head, await reader.readexactly(length) if length else b""


def request(method: str, path: str, body: bytes = b"", headers: str = "") -> bytes:
    kind = "content-type: application/json\r\n" if body else ""
    return f"{method} {path} HTTP/1.1\r\nhost: lab\r\n{headers}{kind}content-length: {len(body)}\r\n\r\n".encode() + body


def response(status: int, body: bytes) -> bytes:
    return (f"HTTP/1.1 {status} X\r\ncontent-type: application/json\r\ncontent-length: {len(body)}\r\n\r\n").encode() + body


class NotSent(ConnectionError):
    """The other side took no byte of the request, so it is safe to send it elsewhere."""


class Target:
    """One address with the connections to it that are free."""

    def __init__(self, port: int):
        self.port = port
        self.free: list[tuple[asyncio.StreamReader, asyncio.StreamWriter]] = []
        self.open = 0

    async def send(self, message: bytes) -> tuple[int, bytes, bytes]:
        while True:
            reused = bool(self.free)
            if reused:
                reader, writer = self.free.pop()
                if reader.at_eof() or writer.is_closing():
                    writer.close()
                    continue
            else:
                try:
                    reader, writer = await asyncio.open_connection("127.0.0.1", self.port, limit=LIMIT)
                except OSError as error:
                    raise NotSent(str(error)) from error
            self.open += 1
            done = False
            try:
                writer.write(message)
                head, body = await read_message(reader)
                done = True
            except asyncio.IncompleteReadError as error:
                raise ConnectionError("the connection was closed before an answer came") from error
            finally:
                self.open -= 1
                if done:
                    self.free.append((reader, writer))
                else:
                    writer.close()
            return int(head[9:12]), head, body

    def close(self) -> None:
        for _, writer in self.free:
            writer.close()
        self.free.clear()


Handler = Callable[[str, str, bytes, bytes], Awaitable[bytes]]


async def serve(sock: socket.socket, handler: Handler) -> asyncio.Server:
    """`handler(method, path, whole request, body)` returns a whole response."""

    async def connection(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            while True:
                head, body = await read_message(reader)
                method, path, _ = head[:head.index(b"\r\n")].decode("latin-1").split(" ")
                writer.write(await handler(method, path, head + body, body))
                await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError, ValueError, asyncio.LimitOverrunError):
            pass
        finally:
            writer.close()

    return await asyncio.start_server(connection, sock=sock, limit=LIMIT, backlog=1024)


async def ask(port: int, method: str, path: str, data: object = None, timeout: float = 5.0):
    """One control question to a process of the lab."""
    target = Target(port)
    body = json.dumps(data).encode() if data is not None else b""
    try:
        status, _, answer = await asyncio.wait_for(target.send(request(method, path, body)), timeout)
    finally:
        target.close()
    if status != 200:
        raise ConnectionError(f"{path} answered {status}")
    return json.loads(answer or b"null")
