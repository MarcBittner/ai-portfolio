import type { Channel } from "./signal";

export class ExprError extends Error {
  constructor(message: string, public at: number) {
    super(`${message} (character ${at + 1})`);
  }
}

type Value = Float32Array | number;
const MAX_LENGTH = 200, MAX_DEPTH = 30;

function zip(a: Value, b: Value, n: number, f: (x: number, y: number) => number): Value {
  if (typeof a === "number" && typeof b === "number") return f(a, b);
  const out = new Float32Array(n);
  for (let i = 0; i < n; i++) out[i] = f(typeof a === "number" ? a : a[i], typeof b === "number" ? b : b[i]);
  return out;
}

function deriv(v: Float32Array, dt: number): Float32Array {
  const out = new Float32Array(v.length);
  for (let i = 1; i < v.length; i++) out[i] = (v[i] - v[i - 1]) / dt;
  out[0] = out[1] ?? 0;
  return out;
}

function mavg(v: Float32Array, window: number): Float32Array {
  const w = Math.max(1, Math.round(window)), out = new Float32Array(v.length);
  let sum = 0;
  for (let i = 0; i < v.length; i++) {
    sum += v[i];
    if (i >= w) sum -= v[i - w];
    out[i] = sum / Math.min(i + 1, w);
  }
  return out;
}

/** Parses and evaluates a formula over channels. No code from the visitor is ever executed. */
export function derive(source: string, channels: Channel[]): { values: Float32Array; dt: number; unit: string } {
  if (source.length > MAX_LENGTH) throw new ExprError("Formula is too long", MAX_LENGTH);
  let pos = 0, depth = 0, dt = 0, n = 0;
  const units = new Set<string>();
  const skip = () => {
    while (source[pos] === " ") pos++;
  };
  const eat = (ch: string) => {
    skip();
    if (source[pos] !== ch) return false;
    pos++;
    return true;
  };
  const need = (ch: string) => {
    if (!eat(ch)) throw new ExprError(`Expected "${ch}"`, pos);
  };

  function sum(): Value {
    if (++depth > MAX_DEPTH) throw new ExprError("Formula is nested too deeply", pos);
    let v = product();
    for (;;) {
      if (eat("+")) v = zip(v, product(), n, (x, y) => x + y);
      else if (eat("-")) v = zip(v, product(), n, (x, y) => x - y);
      else break;
    }
    depth--;
    return v;
  }
  function product(): Value {
    let v = factor();
    for (;;) {
      if (eat("*")) v = zip(v, factor(), n, (x, y) => x * y);
      else if (eat("/")) v = zip(v, factor(), n, (x, y) => (y === 0 ? NaN : x / y));
      else return v;
    }
  }
  function factor(): Value {
    skip();
    if (eat("-")) return zip(0, factor(), n, (x, y) => x - y);
    if (eat("(")) {
      const v = sum();
      need(")");
      return v;
    }
    const start = pos;
    const num = /^\d+(\.\d+)?/.exec(source.slice(pos));
    if (num) {
      pos += num[0].length;
      return Number(num[0]);
    }
    const word = /^[a-z_][a-z0-9_]*/i.exec(source.slice(pos));
    if (!word) throw new ExprError("Expected a channel, a number or a function", pos);
    pos += word[0].length;
    const name = word[0];
    if (eat("(")) return call(name, start);
    const c = channels.find((x) => x.id === name);
    if (!c) throw new ExprError(`No channel called "${name}"`, start);
    if (dt && (c.dt !== dt || c.values.length !== n)) throw new ExprError(`"${name}" has another sample rate`, start);
    dt = c.dt;
    n = c.values.length;
    units.add(c.unit);
    return c.values;
  }
  function call(name: string, start: number): Value {
    if (name !== "abs" && name !== "deriv" && name !== "mavg") throw new ExprError(`No function called "${name}"`, start);
    const v = sum();
    if (typeof v === "number") throw new ExprError(`${name}() needs a channel`, start);
    let out: Float32Array;
    if (name === "mavg") {
      need(",");
      const w = sum();
      if (typeof w !== "number" || !(w > 0)) throw new ExprError("mavg() needs a window in seconds, above 0", start);
      out = mavg(v, w / dt);
    } else if (name === "deriv") {
      out = deriv(v, dt);
      units.add("/s");
    } else out = v.map(Math.abs);
    need(")");
    return out;
  }

  const v = sum();
  skip();
  if (pos < source.length) throw new ExprError("Unexpected text", pos);
  if (typeof v === "number") throw new ExprError("Name at least one channel", 0);
  const unit = units.has("/s") ? "per s" : units.size === 1 ? [...units][0] : "mixed";
  return { values: v.slice(), dt, unit };
}
