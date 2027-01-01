/** The local time at which the camera took a JPEG, from EXIF DateTimeOriginal. The file's own or "modified" date proves nothing. */
export function cameraTime(buf: ArrayBuffer): string | null {
  const v = new DataView(buf);
  try {
    if (v.getUint16(0) !== 0xffd8) return null;
    for (let at = 2; at + 4 < v.byteLength; ) {
      const mark = v.getUint16(at), size = v.getUint16(at + 2);
      if (mark >> 8 !== 0xff || mark === 0xffda || size < 2) return null;
      if (mark === 0xffe1 && v.getUint32(at + 4) === 0x45786966) return fromTiff(new DataView(buf, at + 10, size - 8));
      at += 2 + size;
    }
  } catch (e) {
    if (!(e instanceof RangeError)) throw e;
  }
  return null;
}

function fromTiff(v: DataView): string | null {
  const le = v.getUint16(0) === 0x4949;
  const find = (dir: number, tag: number): number | null => {
    const n = v.getUint16(dir, le);
    for (let i = 0; i < n; i++) if (v.getUint16(dir + 2 + i * 12, le) === tag) return dir + 2 + i * 12;
    return null;
  };
  const exif = find(v.getUint32(4, le), 0x8769);
  const entry = exif === null ? null : find(v.getUint32(exif + 8, le), 0x9003);
  if (entry === null) return null;
  const from = v.getUint32(entry + 8, le);
  let s = "";
  for (let i = 0; i < 19; i++) s += String.fromCharCode(v.getUint8(from + i));
  const m = /^(\d{4}):(\d\d):(\d\d) (\d\d):(\d\d):(\d\d)$/.exec(s);
  if (!m) return null;
  const t = `${m[1]}-${m[2]}-${m[3]}T${m[4]}:${m[5]}:${m[6]}`;
  const d = new Date(t + "Z");
  return Number.isNaN(d.getTime()) || d.toISOString().slice(0, 19) !== t ? null : t;
}
