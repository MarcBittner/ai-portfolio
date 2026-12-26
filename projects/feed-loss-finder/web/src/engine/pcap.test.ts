import { expect, test } from "vitest";
import { capture, ether, fragments, ipPacket, pcapNg, pcapOf, rtp } from "./packets.testkit";
import { readCapture } from "./pcap";

const one = rtp({ t: 1000.25, seq: 5, stamp: 9, size: 300 });
const frame = { t: 1000.25, data: ether(ipPacket(one)) };

test("reads both byte orders, nanoseconds and pcapng alike", () => {
  for (const file of [pcapOf([frame]), pcapOf([frame], { little: false }), pcapOf([frame], { nano: true }), pcapNg([frame])]) {
    const [p] = readCapture(file).udp;
    expect(p).toMatchObject({ src: "192.168.50.20", dst: "172.20.8.40", sport: 40000, dport: 5004, size: 300, payloadLen: 272, fragments: 1, partial: false });
    expect(p.t).toBeCloseTo(1000.25, 5);
  }
});

test("reads VLAN tags, tunnel interfaces, Linux cooked captures and IPv6", () => {
  const ip = ipPacket(one);
  const vlan = [...frame.data.slice(0, 12), 0x81, 0, 0, 5, 8, 0, ...ip];
  expect(readCapture(pcapOf([{ t: 1, data: vlan }])).udp[0].size).toBe(300);
  expect(readCapture(pcapOf([{ t: 1, data: ip }], { link: 101 })).udp[0].size).toBe(300);
  expect(readCapture(pcapOf([{ t: 1, data: [...Array(14).fill(0), 8, 0, ...ip] }], { link: 113 })).udp[0].size).toBe(300);
  const six = readCapture(capture([{ ...one, v6: true }])).udp[0];
  expect([six.src, six.size]).toEqual(["2001:0:0:0:0:0:0:1", 320]);
});

test("a short snap length keeps the true size", () => {
  const [p] = readCapture(capture([one], 0, {}, 96)).udp;
  expect([p.size, p.payloadLen, p.data.length]).toEqual([300, 272, 96 - 14 - 28]);
});

test("puts fragments back together, in any order, and marks a packet whose tail is missing", () => {
  const big = rtp({ t: 1, seq: 1, stamp: 1, size: 1500 });
  const parts = fragments(big, 800, 9).map((data) => ({ t: 1, data: ether(data) }));
  expect(readCapture(pcapOf(parts)).udp[0]).toMatchObject({ size: 1500, fragments: 2, partial: false });
  expect(readCapture(pcapOf([...parts].reverse())).udp[0]).toMatchObject({ size: 1500, fragments: 2, partial: false });
  expect(readCapture(pcapOf([parts[0]])).udp[0]).toMatchObject({ size: 1500, partial: true });
});

test("reads the path MTU out of an ICMP message", () => {
  const icmp = [0x45, 0, 0, 28, 0, 0, 0, 0, 64, 1, 0, 0, 10, 0, 0, 1, 10, 0, 0, 2, 3, 4, 0, 0, 0, 0, 0x05, 0x64];
  expect(readCapture(pcapOf([{ t: 1, data: ether(icmp) }])).icmpMtu).toBe(1380);
});

test("keeps what is whole when the file is cut, and says so", () => {
  const file = pcapOf([frame, frame]);
  const cut = readCapture(file.slice(0, file.length - 40));
  expect([cut.udp.length, cut.cutShort]).toEqual([1, true]);
});

test("explains files it cannot read", () => {
  expect(() => readCapture(new Uint8Array())).toThrow("This file is empty.");
  expect(() => readCapture(new TextEncoder().encode("this is a text file, not a capture"))).toThrow("not a pcap or pcapng");
  expect(() => readCapture(pcapOf([]))).toThrow("holds no packets");
  expect(() => readCapture(pcapOf([frame], { link: 127 }))).toThrow("Link type 127");
  let seed = 1;
  for (let k = 0; k < 300; k++) {
    const junk = pcapOf([frame, frame]).map((b, i) => (i > 40 && (seed = (seed * 48271) % 2147483647) % 9 === 0 ? seed & 255 : b));
    expect(() => readCapture(junk)).not.toThrow();
  }
});
