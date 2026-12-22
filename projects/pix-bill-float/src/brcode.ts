export interface PixCharge { key: string; payee: string; city: string; amountCents: number; txid: string }

// BR Code is EMV QRCPS-MPM: id(2) length(2) value, closed by a CRC16/CCITT-FALSE in field 63.
export function crc16(s: string): string {
  let crc = 0xffff;
  for (const byte of Buffer.from(s, "utf8")) {
    crc ^= byte << 8;
    for (let i = 0; i < 8; i++) crc = crc & 0x8000 ? ((crc << 1) ^ 0x1021) & 0xffff : (crc << 1) & 0xffff;
  }
  return crc.toString(16).toUpperCase().padStart(4, "0");
}

function fields(s: string): Map<string, string> {
  const out = new Map<string, string>();
  let i = 0;
  while (i < s.length) {
    const id = s.slice(i, i + 2);
    const len = s.slice(i + 2, i + 4);
    if (!/^\d\d$/.test(id) || !/^\d\d$/.test(len) || i + 4 + Number(len) > s.length) throw new Error("malformed Pix code");
    out.set(id, s.slice(i + 4, i + 4 + Number(len)));
    i += 4 + Number(len);
  }
  return out;
}

export function parseBrCode(raw: string): PixCharge {
  const code = raw.trim();
  if (code.length > 512 || code.slice(-8, -4) !== "6304") throw new Error("not a Pix copia e cola code");
  if (crc16(code.slice(0, -4)) !== code.slice(-4).toUpperCase()) throw new Error("check digits do not match: the code was altered or truncated");
  const top = fields(code);
  const account = fields(top.get("26") ?? "");
  if (account.get("00")?.toLowerCase() !== "br.gov.bcb.pix" || top.get("53") !== "986") throw new Error("not a Pix charge in BRL");
  const amount = top.get("54") ?? "";
  if (!/^\d{1,10}(\.\d{1,2})?$/.test(amount)) throw new Error("this code carries no amount; a bill code is required");
  const [reais, cents = ""] = amount.split(".");
  const amountCents = Number(reais) * 100 + Number(cents.padEnd(2, "0"));
  if (amountCents <= 0) throw new Error("amount must be positive");
  return {
    key: account.get("01") ?? "",
    payee: top.get("59") ?? "",
    city: top.get("60") ?? "",
    amountCents,
    txid: fields(top.get("62") ?? "").get("05") ?? "",
  };
}

const tlv = (id: string, v: string) => id + String(v.length).padStart(2, "0") + v;

export function buildBrCode(c: PixCharge): string {
  const body =
    tlv("00", "01") + tlv("26", tlv("00", "br.gov.bcb.pix") + tlv("01", c.key)) + tlv("52", "0000") + tlv("53", "986") +
    tlv("54", (c.amountCents / 100).toFixed(2)) + tlv("58", "BR") + tlv("59", c.payee) + tlv("60", c.city) + tlv("62", tlv("05", c.txid)) + "6304";
  return body + crc16(body);
}
