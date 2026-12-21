export type Phase = 'EXPAND' | 'BACKFILL' | 'CONTRACT';
export const PHASES: Phase[] = ['EXPAND', 'BACKFILL', 'CONTRACT'];
export type Lane = 'PLATFORM' | 'TENANT';

export interface Tenant {
  id: string;
  name: string;
  wave: number;
  errorRatePct: number;
  roles: string[];
}
export interface Migration {
  id: string;
  title: string;
  sql: string[];
  applied: Record<string, number>; // tenantId -> phases completed (0..3)
  log: string[];
}
export interface Doc {
  id: string;
  kind: 'RFC' | 'RUNBOOK' | 'SKILL';
  title: string;
  summary: string;
  rules: Rule[];
}
export interface Rule {
  id: string;
  severity: 'BLOCK' | 'WARN';
  when: Record<string, string | boolean>;
  require: string[];
  message: string;
}
export interface Module {
  id: string;
  name: string;
  ownerLane: Lane;
  skillId: string;
}
export interface State {
  tenants: Tenant[];
  migrations: Migration[];
  docs: Doc[];
  modules: Module[];
}

export const HEALTHY_PCT = 1.0;
export const WAVE_NAMES = ['canary', 'cohort', 'everyone'];

export function seed(): State {
  const tenants: Tenant[] = [
    { id: 'harbor', name: 'Harbor Behavioral Group', wave: 0, errorRatePct: 0.2, roles: ['clinician', 'billing', 'admin'] },
    { id: 'lakeside', name: 'Lakeside Community Clinic', wave: 1, errorRatePct: 0.4, roles: ['clinician', 'admin'] },
    { id: 'pinecrest', name: 'Pinecrest Recovery', wave: 1, errorRatePct: 3.2, roles: ['clinician', 'billing'] },
    { id: 'riverton', name: 'Riverton County Health', wave: 2, errorRatePct: 0.3, roles: ['clinician', 'admin', 'auditor'] },
    { id: 'summit', name: 'Summit Telehealth', wave: 2, errorRatePct: 0.1, roles: ['clinician'] },
    { id: 'delta', name: 'Delta Peer Support', wave: 2, errorRatePct: 0.5, roles: ['clinician', 'admin'] },
  ];
  const migrations: Migration[] = [
    {
      id: 'M-014',
      title: 'Split contact_phone into contact_methods',
      sql: [
        'EXPAND: CREATE TABLE contact_methods (tenant_id, person_id, kind, value); readers accept both shapes',
        'BACKFILL: INSERT INTO contact_methods SELECT tenant_id, id, \'phone\', contact_phone FROM persons',
        'CONTRACT: ALTER TABLE persons DROP COLUMN contact_phone  -- irreversible',
      ],
      applied: Object.fromEntries(tenants.map((t) => [t.id, 0])),
      log: [],
    },
    {
      id: 'M-015',
      title: 'Add tenant_id to audit_log',
      sql: [
        'EXPAND: ALTER TABLE audit_log ADD COLUMN tenant_id uuid NULL',
        'BACKFILL: UPDATE audit_log SET tenant_id = actor_tenant WHERE tenant_id IS NULL',
        'CONTRACT: ALTER TABLE audit_log ALTER COLUMN tenant_id SET NOT NULL',
      ],
      applied: Object.fromEntries(tenants.map((t, i) => [t.id, i === 0 ? 3 : 2])),
      log: ['seed: all tenants backfilled, canary already contracted'],
    },
  ];
  const modules: Module[] = [
    { id: 'tenant-context', name: 'tenant-context (request scoping SDK)', ownerLane: 'PLATFORM', skillId: 'SKILL-03' },
    { id: 'permissions-core', name: 'permissions-core (roles and grants)', ownerLane: 'PLATFORM', skillId: 'SKILL-03' },
    { id: 'ui-kit-forms', name: 'ui-kit-forms (shared form components)', ownerLane: 'PLATFORM', skillId: 'SKILL-04' },
    { id: 'intake-form-config', name: 'intake-form-config (per-tenant forms)', ownerLane: 'TENANT', skillId: 'SKILL-04' },
  ];
  const docs: Doc[] = [
    {
      id: 'RFC-009',
      kind: 'RFC',
      title: 'Permission model changes need a design first',
      summary: 'Any change to roles, grants or auth boundaries is designed in an RFC before code, by a human or an agent.',
      rules: [
        { id: 'PERMISSIONS_NEED_RFC', severity: 'BLOCK', when: { touchesPermissions: true }, require: ['rfcId'], message: 'Permission changes need an approved RFC id.' },
      ],
    },
    {
      id: 'RFC-012',
      kind: 'RFC',
      title: 'Tenant lane vs platform lane',
      summary: 'Tenant squads configure; they do not change shared modules. A tenant-lane change to a platform-owned module escalates to an RFC.',
      rules: [
        { id: 'TENANT_LANE_PLATFORM_MODULE', severity: 'BLOCK', when: { lane: 'TENANT', moduleOwner: 'PLATFORM' }, require: ['rfcId'], message: 'Tenant-lane change to a platform-owned module needs an RFC.' },
      ],
    },
    {
      id: 'RB-07',
      kind: 'RUNBOOK',
      title: 'Contract phase and rollback',
      summary: 'Contract (drop/not-null) is irreversible. Run it only with a named runbook and after every tenant has backfilled.',
      rules: [
        { id: 'CONTRACT_NEEDS_RUNBOOK', severity: 'BLOCK', when: { migrationKind: 'CONTRACT' }, require: ['runbookId'], message: 'Contract migrations need a runbook id.' },
      ],
    },
    {
      id: 'RB-08',
      kind: 'RUNBOOK',
      title: 'Pause a wave and drain errors',
      summary: 'When a tenant error rate is over 1%, hold the next wave, drain the retry queue, then re-check health.',
      rules: [],
    },
    {
      id: 'SKILL-03',
      kind: 'SKILL',
      title: 'extend-platform-module-safely (agent skill)',
      summary: 'Steps an engineer or coding agent follows to change a platform module: read the contract, keep tenant scoping, update this skill when behaviour changes.',
      rules: [
        { id: 'MODULE_SKILL_STALE', severity: 'WARN', when: { moduleOwner: 'PLATFORM' }, require: ['skillUpdated'], message: 'Platform module changed but its Skill was not updated; agents will follow stale rules.' },
      ],
    },
    {
      id: 'SKILL-04',
      kind: 'SKILL',
      title: 'reuse-ui-kit-and-forms (agent skill)',
      summary: 'How implementation teams reuse shared UI kit components and tenant form config without forking them.',
      rules: [],
    },
  ];
  return { tenants, migrations, docs, modules };
}
