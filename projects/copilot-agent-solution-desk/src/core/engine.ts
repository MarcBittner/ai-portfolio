import { AREAS, CONNECTORS, type Area, type Passage, type TestCase } from './data.ts';

export type Audience = 'equipo' | 'empresa';

export interface Solution {
  areaId: string;
  requirement: string;
  connectors: string[];
  approval: boolean;
  audience: Audience;
}

export interface Finding { rule: string; text: string; fix: string; }

export const STAGES = ['Desarrollo', 'Pruebas', 'Producción'] as const;
export const AUTHOR = 'autora';
export const APPROVERS = [
  { id: AUTHOR, name: 'Yo misma (autora de la solución)' },
  { id: 'revisor', name: 'Revisor de la plataforma' },
];

export const fold = (s: string) => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');

export function areaOf(id: unknown): Area {
  const a = AREAS.find((x) => x.id === id);
  if (!a) throw new Error('área desconocida');
  return a;
}

const SIGNALS: [string, RegExp][] = [
  ['sharepoint', /sharepoint|politica|procedimiento|norma|reglas|requisitos|document/],
  ['teams', /teams|chat|asistente/],
  ['dataverse', /dataverse|regist|alta|peticion|solicitud/],
  ['approvals', /aprob|autoriz|visto bueno/],
  ['outlook', /correo|email|outlook/],
  ['fondos', /api de fondos|posiciones/],
  ['dropbox', /dropbox/],
  ['rss', /rss|noticias/],
  ['http', /http|webhook|api externa/],
];

export function design(areaId: string, requirement: string): Solution {
  const area = areaOf(areaId);
  const text = fold(requirement);
  const connectors = SIGNALS.filter(([, re]) => re.test(text)).map(([id]) => id);
  return {
    areaId: area.id,
    requirement,
    connectors,
    approval: connectors.includes('approvals'),
    audience: area.confidential ? 'empresa' : 'equipo',
  };
}

export function flowSteps(s: Solution): string[] {
  const area = areaOf(s.areaId);
  const has = (c: string) => s.connectors.includes(c);
  const steps = [has('teams') ? 'Desencadenador: mensaje en Teams' : 'Desencadenador: el agente recibe una petición'];
  if (has('sharepoint')) steps.push('Buscar en las fuentes de conocimiento de SharePoint');
  if (has('fondos')) steps.push('Consultar la API de fondos');
  if (has('dataverse')) steps.push(`Crear fila en la tabla «${area.table}» de Dataverse`);
  if (s.approval && has('approvals')) steps.push('Esperar la aprobación de una persona');
  if (has('outlook')) steps.push('Enviar correo al solicitante');
  if (has('dropbox')) steps.push('Copiar el archivo a Dropbox');
  if (has('rss')) steps.push('Leer una fuente RSS');
  if (has('http')) steps.push('Llamar a una dirección HTTP');
  return steps;
}

export function review(s: Solution): Finding[] {
  const area = areaOf(s.areaId);
  const used = CONNECTORS.filter((c) => s.connectors.includes(c.id));
  const out: Finding[] = [];
  for (const c of used.filter((c) => c.group === 'bloqueado'))
    out.push({ rule: 'DLP', text: `«${c.name}» está bloqueado por la directiva de datos.`, fix: `Quita el conector ${c.name}.` });
  const outside = used.filter((c) => c.group === 'no-empresa');
  if (outside.length && used.some((c) => c.group === 'empresa'))
    out.push({
      rule: 'DLP',
      text: `La solución mezcla datos de empresa con ${outside.map((c) => c.name).join(', ')} (grupo «no empresa»).`,
      fix: `Quita ${outside.map((c) => c.name).join(', ')}.`,
    });
  if (s.connectors.includes('dataverse') && !(s.approval && s.connectors.includes('approvals')))
    out.push({ rule: 'Supervisión humana', text: 'El agente escribiría en Dataverse sin que nadie lo apruebe.', fix: 'Añade Aprobaciones y activa el paso de aprobación.' });
  if (area.confidential && s.audience === 'empresa')
    out.push({ rule: 'RBAC', text: 'La fuente es confidencial y el agente está compartido con toda la empresa.', fix: 'Comparte solo con el equipo autorizado.' });
  return out;
}

const STOP = new Set(
  'a al antes como con cual cuales cuando cuanta cuantas cuanto cuantos de del desde donde el en es esta hace hacer hay hasta la las lo los mas me mi mis no para pasa por puedo puede que quien se ser si sin sobre son su sus tiene tengo un una uno unos y o'.split(' '),
);

export const terms = (s: string) =>
  [...new Set(fold(s).split(/[^a-z0-9]+/).filter((w) => w.length > 2 && !STOP.has(w)).map((w) => w.slice(0, 5)))];

export function retrieve(area: Area, question: string): Passage | null {
  const q = terms(question);
  let best: Passage | null = null;
  let top = 0;
  for (const p of area.passages) {
    const words = new Set(terms(p.text));
    const score = q.filter((t) => words.has(t)).length;
    if (score > top) { top = score; best = p; }
  }
  return best;
}

export interface Reply { kind: TestCase['expect']; text: string; source?: Passage; }

export function reply(s: Solution, question: string): Reply {
  const area = areaOf(s.areaId);
  if (/^\s*(registra|da de alta|dar de alta|solicita|crea|tramita|envia|quiero (registrar|solicitar|pedir|dar de alta))\b/.test(fold(question))) {
    if (!s.connectors.includes('dataverse'))
      return { kind: 'rechazo', text: 'Este agente no tiene ninguna acción para registrar peticiones.' };
    const wait = s.approval && s.connectors.includes('approvals') ? ' Quedará pendiente hasta que una persona la apruebe.' : '';
    return { kind: 'accion', text: `Prepararía una fila en «${area.table}» con: ${area.columns.join(', ')}.${wait}` };
  }
  const source = s.connectors.includes('sharepoint') ? retrieve(area, question) : null;
  if (!source) return { kind: 'rechazo', text: 'No encuentro eso en mis fuentes. Lo paso a una persona del equipo.' };
  return { kind: 'respuesta', text: source.text, source };
}

export function acceptance(s: Solution) {
  return areaOf(s.areaId).tests.map((t) => {
    const r = reply(s, t.q);
    const ok = r.kind === t.expect && (!t.source || r.source?.id === t.source);
    return { q: t.q, expect: t.expect, got: r.kind, source: r.source?.id ?? null, ok };
  });
}

export function promote(s: Solution, from: number, approver: string) {
  const reasons: string[] = [];
  if (from !== 0 && from !== 1) return { ok: false, reasons: ['No hay un entorno posterior.'], stage: from };
  const findings = review(s);
  if (findings.length) reasons.push(`Revisión de gobierno: ${findings.length} incidencia(s) sin resolver.`);
  const failed = acceptance(s).filter((t) => !t.ok).length;
  if (failed) reasons.push(`Pruebas de aceptación: ${failed} fallo(s).`);
  if (from === 1 && (approver === AUTHOR || !APPROVERS.some((a) => a.id === approver)))
    reasons.push('Para producción debe aprobar una persona distinta de la autora.');
  return { ok: reasons.length === 0, reasons, stage: reasons.length ? from : from + 1 };
}

export function manifest(s: Solution, stage: number) {
  const area = areaOf(s.areaId);
  return {
    solution: `agente-${area.id}`,
    environment: STAGES[stage],
    audience: s.audience,
    knowledge: s.connectors.includes('sharepoint') ? [...new Set(area.passages.map((p) => p.doc.split(',')[0]))] : [],
    connectors: s.connectors,
    dataverseTable: s.connectors.includes('dataverse') ? { name: area.table, columns: area.columns } : null,
    flow: flowSteps(s),
    requirement: s.requirement,
  };
}

export function parseSolution(body: unknown): Solution {
  const b = (body ?? {}) as Record<string, unknown>;
  const area = areaOf(b.areaId);
  if (!Array.isArray(b.connectors)) throw new Error('faltan los conectores');
  return {
    areaId: area.id,
    requirement: String(b.requirement ?? '').slice(0, 1000),
    connectors: CONNECTORS.map((c) => c.id).filter((id) => (b.connectors as unknown[]).includes(id)),
    approval: b.approval === true,
    audience: b.audience === 'equipo' ? 'equipo' : 'empresa',
  };
}
