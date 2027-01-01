/** Draws the mesh with WebGL 2: the morph runs on the graphics processor, so a frame sets a few numbers. */
import type { Mesh } from "./mesh";
import { HAIR, PAPER, rgb } from "./mesh";

const VERTEX = `#version 300 es
in vec2 a_map, a_dir, a_pile, a_people, a_middle;
in float a_radius, a_part;
in vec3 a_color;
uniform float u_t1, u_t2, u_dot;
uniform vec2 u_scale, u_shift;
out vec3 v_color;
void main() {
  vec2 center = mix(a_pile, a_people, u_t2);
  vec2 dot = center + mix(u_dot, a_radius, u_t2) * a_dir;
  vec2 place = mix(a_map, a_part > 0.5 ? a_middle : dot, u_t1);
  gl_Position = vec4(place * u_scale + u_shift, 0.0, 1.0);
  v_color = a_color;
}`;

const FRAGMENT = `#version 300 es
precision mediump float;
in vec3 v_color;
uniform vec4 u_flat;
uniform float u_alpha;
out vec4 color;
void main() {
  vec4 c = u_flat.a > 0.0 ? u_flat : vec4(v_color, 1.0);
  color = vec4(c.rgb, 1.0) * (c.a * u_alpha);
}`;

export type View = { scale: number; x: number; y: number };

export type Painter = {
  element: HTMLCanvasElement;
  resize(width: number, height: number, ratio: number): void;
  clear(): void;
  /** `view` places the drawing units on the canvas; `alpha` fades the whole drawing. */
  draw(t1: number, t2: number, view: View, alpha: number): void;
  colors(values: Uint8Array): void;
  dispose(): void;
};

export function glPainter(canvas: HTMLCanvasElement, mesh: Mesh, borders: Float64Array[], dot: number): Painter | null {
  // The last picture is kept only where it is faded into the next one.
  const keep = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const gl = canvas.getContext("webgl2", { antialias: true, preserveDrawingBuffer: keep });
  if (!gl) return null;
  const compile = (type: number, source: string) => {
    const shader = gl.createShader(type)!;
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    return shader;
  };
  const program = gl.createProgram()!;
  gl.attachShader(program, compile(gl.VERTEX_SHADER, VERTEX));
  gl.attachShader(program, compile(gl.FRAGMENT_SHADER, FRAGMENT));
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return null;
  gl.useProgram(program);

  const buffers: WebGLBuffer[] = [];
  const buffer = (target: number, data: ArrayBufferView) => {
    const made = gl.createBuffer()!;
    buffers.push(made);
    gl.bindBuffer(target, made);
    gl.bufferData(target, data, gl.STATIC_DRAW);
    return made;
  };
  const attribute = (name: string, data: ArrayBufferView, size: number, type: number = gl.FLOAT, unit = false) => {
    const at = gl.getAttribLocation(program, name);
    const made = buffer(gl.ARRAY_BUFFER, data);
    gl.enableVertexAttribArray(at);
    gl.vertexAttribPointer(at, size, type, unit, 0, 0);
    return made;
  };

  const marks = gl.createVertexArray()!;
  gl.bindVertexArray(marks);
  attribute("a_map", mesh.map, 2);
  attribute("a_dir", mesh.dir, 2);
  attribute("a_pile", mesh.pile, 2);
  attribute("a_people", mesh.people, 2);
  attribute("a_middle", mesh.middle, 2);
  attribute("a_radius", mesh.radius, 1);
  attribute("a_part", mesh.part, 1);
  const colored = attribute("a_color", new Uint8Array(mesh.owner.length * 3), 3, gl.UNSIGNED_BYTE, true);
  const triangles = buffer(gl.ELEMENT_ARRAY_BUFFER, mesh.triangles);
  const edges = buffer(gl.ELEMENT_ARRAY_BUFFER, mesh.grayEdges);

  const lines: number[] = [];
  for (const line of borders) {
    for (let i = 2; i < line.length; i += 2) lines.push(line[i - 2], line[i - 1], line[i], line[i + 1]);
  }
  const states = gl.createVertexArray()!;
  gl.bindVertexArray(states);
  attribute("a_map", Float32Array.from(lines), 2);

  const uniform = (name: string) => gl.getUniformLocation(program, name);
  const u = {
    t1: uniform("u_t1"), t2: uniform("u_t2"), dot: uniform("u_dot"), scale: uniform("u_scale"),
    shift: uniform("u_shift"), flat: uniform("u_flat"), alpha: uniform("u_alpha"),
  };
  const flat = (hex: string, alpha: number) => {
    const [r, g, b] = rgb(hex);
    gl.uniform4f(u.flat, r / 255, g / 255, b / 255, alpha);
  };
  gl.enable(gl.BLEND);
  gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
  let pixels = { w: 1, h: 1, ratio: 1 };

  return {
    element: canvas,
    resize(width, height, ratio) {
      canvas.width = width * ratio;
      canvas.height = height * ratio;
      pixels = { w: width, h: height, ratio };
      gl.viewport(0, 0, canvas.width, canvas.height);
    },
    clear() {
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
    },
    draw(t1, t2, view, alpha) {
      gl.uniform1f(u.t1, t1);
      gl.uniform1f(u.t2, t2);
      gl.uniform1f(u.dot, dot);
      gl.uniform2f(u.scale, (2 * view.scale) / pixels.w, (-2 * view.scale) / pixels.h);
      gl.uniform2f(u.shift, (2 * view.x) / pixels.w - 1, 1 - (2 * view.y) / pixels.h);
      gl.uniform1f(u.alpha, alpha);
      gl.bindVertexArray(marks);
      gl.uniform4f(u.flat, 0, 0, 0, 0);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, triangles);
      gl.drawElements(gl.TRIANGLES, mesh.triangles.length, gl.UNSIGNED_INT, 0);
      // The hairline that keeps gray counties visible, thinner once they are small dots.
      flat(HAIR, 1 - 0.45 * t1);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, edges);
      gl.drawElements(gl.LINES, mesh.grayEdges.length, gl.UNSIGNED_INT, 0);
      if (t1 < 1) {
        gl.bindVertexArray(states);
        gl.uniform1f(u.t1, 0);
        flat(PAPER, 1 - t1);
        gl.drawArrays(gl.LINES, 0, lines.length / 2);
      }
    },
    colors(values) {
      gl.bindBuffer(gl.ARRAY_BUFFER, colored);
      gl.bufferSubData(gl.ARRAY_BUFFER, 0, values);
    },
    dispose() {
      buffers.forEach((b) => gl.deleteBuffer(b));
      gl.deleteVertexArray(marks);
      gl.deleteVertexArray(states);
      gl.deleteProgram(program);
    },
  };
}
