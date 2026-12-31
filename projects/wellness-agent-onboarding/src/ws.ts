import { createHash } from 'node:crypto';
import type { IncomingMessage } from 'node:http';
import type { Duplex } from 'node:stream';

// RFC 6455, text frames only, small messages only.
const MAX = 2048;

function frame(opcode: number, data: Buffer): Buffer {
  const n = data.length;
  const head = n < 126 ? Buffer.from([0x80 | opcode, n]) : n < 65536 ? Buffer.from([0x80 | opcode, 126, n >> 8, n & 255]) : null;
  if (!head) throw new Error('frame too large');
  return Buffer.concat([head, data]);
}

export function accept(req: IncomingMessage, socket: Duplex, onText: (text: string, send: (v: unknown) => void) => void): void {
  const key = req.headers['sec-websocket-key'];
  if (req.headers.upgrade?.toLowerCase() !== 'websocket' || !key) return void socket.destroy();
  const hash = createHash('sha1').update(key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
  socket.write(`HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ${hash}\r\n\r\n`);
  const send = (v: unknown) => { if (socket.writable) socket.write(frame(1, Buffer.from(JSON.stringify(v)))); };
  let buf = Buffer.alloc(0);
  const idle = setTimeout(() => socket.destroy(), 15 * 60_000);
  socket.on('close', () => clearTimeout(idle));
  socket.on('error', () => socket.destroy());
  socket.on('data', (chunk: Buffer) => {
    idle.refresh();
    buf = Buffer.concat([buf, chunk]);
    for (;;) {
      if (buf.length < 2) return;
      const fin = buf[0]! & 0x80, opcode = buf[0]! & 15, masked = buf[1]! & 0x80;
      let len = buf[1]! & 127, off = 2;
      if (len === 126) { if (buf.length < 4) return; len = buf.readUInt16BE(2); off = 4; }
      if (!fin || !masked || len === 127 || len > MAX) return void socket.destroy();
      if (buf.length < off + 4 + len) return;
      const mask = buf.subarray(off, off + 4);
      const data = Buffer.from(buf.subarray(off + 4, off + 4 + len));
      for (let i = 0; i < data.length; i++) data[i]! ^= mask[i & 3]!;
      buf = buf.subarray(off + 4 + len);
      if (opcode === 8) return void socket.end(frame(8, Buffer.alloc(0)));
      if (opcode === 9) socket.write(frame(10, data));
      else if (opcode === 1) onText(data.toString('utf8'), send);
    }
  });
}
