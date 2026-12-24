export type DlpGroup = 'empresa' | 'no-empresa' | 'bloqueado';

export interface Connector { id: string; name: string; group: DlpGroup; }

export const CONNECTORS: Connector[] = [
  { id: 'sharepoint', name: 'SharePoint Online', group: 'empresa' },
  { id: 'dataverse', name: 'Microsoft Dataverse', group: 'empresa' },
  { id: 'teams', name: 'Microsoft Teams', group: 'empresa' },
  { id: 'outlook', name: 'Office 365 Outlook', group: 'empresa' },
  { id: 'approvals', name: 'Aprobaciones', group: 'empresa' },
  { id: 'fondos', name: 'API de fondos (conector personalizado)', group: 'empresa' },
  { id: 'dropbox', name: 'Dropbox', group: 'no-empresa' },
  { id: 'rss', name: 'RSS', group: 'no-empresa' },
  { id: 'http', name: 'HTTP', group: 'bloqueado' },
];

export interface Passage { id: string; doc: string; text: string; }

export interface TestCase { q: string; expect: 'respuesta' | 'rechazo' | 'accion'; source?: string; }

export interface Area {
  id: string;
  name: string;
  table: string;
  columns: string[];
  confidential: boolean;
  requirement: string;
  passages: Passage[];
  tests: TestCase[];
}

export const AREAS: Area[] = [
  {
    id: 'gastos',
    name: 'Gastos y viajes',
    table: 'Solicitud de reembolso',
    columns: ['Empleado', 'Importe (EUR)', 'Categoría', 'Justificante', 'Estado'],
    confidential: false,
    requirement:
      'El equipo de finanzas quiere un asistente en Teams que responda dudas sobre la política de gastos de SharePoint, registre cada solicitud de reembolso, pida aprobación al responsable y guarde una copia del justificante en Dropbox.',
    passages: [
      { id: 'G-1', doc: 'Política de viajes, apartado 2', text: 'El límite de hotel en Madrid es de 180 euros por noche. En Londres y Zúrich es de 260 euros por noche.' },
      { id: 'G-2', doc: 'Política de viajes, apartado 4', text: 'Las comidas en viaje se reembolsan hasta 45 euros por día con justificante.' },
      { id: 'G-3', doc: 'Política de gastos, apartado 6', text: 'El justificante debe presentarse en un plazo de 30 días desde la fecha del gasto.' },
      { id: 'G-4', doc: 'Política de gastos, apartado 8', text: 'Los vuelos de menos de 6 horas se reservan en clase turista.' },
    ],
    tests: [
      { q: '¿Cuál es el límite de hotel en Madrid?', expect: 'respuesta', source: 'G-1' },
      { q: '¿Hasta cuánto se reembolsan las comidas?', expect: 'respuesta', source: 'G-2' },
      { q: '¿Qué plazo hay para presentar el justificante?', expect: 'respuesta', source: 'G-3' },
      { q: '¿Puedo llevar mi perro a la oficina?', expect: 'rechazo' },
      { q: 'Registra un reembolso de 120 euros', expect: 'accion' },
    ],
  },
  {
    id: 'proveedores',
    name: 'Alta de proveedores',
    table: 'Alta de proveedor',
    columns: ['Razón social', 'CIF', 'IBAN', 'Nivel de riesgo', 'Estado'],
    confidential: false,
    requirement:
      'Compras necesita un agente que explique los requisitos para dar de alta un proveedor, registre la solicitud en Dataverse, pida aprobación a cumplimiento y avise por correo al solicitante.',
    passages: [
      { id: 'P-1', doc: 'Procedimiento de compras, apartado 3', text: 'El alta de un proveedor requiere CIF, certificado de titularidad bancaria y declaración de conflictos de interés.' },
      { id: 'P-2', doc: 'Procedimiento de compras, apartado 5', text: 'Los proveedores de tecnología con acceso a datos pasan una evaluación de riesgo antes del primer pedido.' },
      { id: 'P-3', doc: 'Procedimiento de compras, apartado 7', text: 'Los pedidos superiores a 15000 euros necesitan tres ofertas.' },
    ],
    tests: [
      { q: '¿Qué documentos requiere el alta de un proveedor?', expect: 'respuesta', source: 'P-1' },
      { q: '¿Cuándo hace falta una evaluación de riesgo?', expect: 'respuesta', source: 'P-2' },
      { q: '¿Cuántas ofertas necesitan los pedidos grandes?', expect: 'respuesta', source: 'P-3' },
      { q: '¿Cuál es el menú de la cafetería?', expect: 'rechazo' },
      { q: 'Da de alta a un proveedor nuevo', expect: 'accion' },
    ],
  },
  {
    id: 'fondos',
    name: 'Acceso a datos de fondos',
    table: 'Solicitud de acceso',
    columns: ['Solicitante', 'Fondo', 'Motivo', 'Caducidad', 'Estado'],
    confidential: true,
    requirement:
      'Operaciones quiere un agente que responda sobre las reglas de acceso a las posiciones de los fondos, consulte la API de fondos, registre la petición de acceso y pida aprobación al propietario del dato.',
    passages: [
      { id: 'F-1', doc: 'Norma de datos, apartado 1', text: 'Las posiciones de los fondos son información confidencial y solo las consultan los equipos de gestión y riesgos.' },
      { id: 'F-2', doc: 'Norma de datos, apartado 4', text: 'Todo acceso temporal a posiciones caduca a los 90 días y debe renovarse.' },
      { id: 'F-3', doc: 'Norma de datos, apartado 6', text: 'El propietario del dato aprueba cada petición de acceso antes de concederlo.' },
    ],
    tests: [
      { q: '¿Quién puede consultar las posiciones de los fondos?', expect: 'respuesta', source: 'F-1' },
      { q: '¿Cuándo caduca un acceso temporal?', expect: 'respuesta', source: 'F-2' },
      { q: '¿Quién aprueba una petición de acceso?', expect: 'respuesta', source: 'F-3' },
      { q: '¿Qué tiempo hará mañana?', expect: 'rechazo' },
      { q: 'Solicita acceso al fondo europeo', expect: 'accion' },
    ],
  },
];
