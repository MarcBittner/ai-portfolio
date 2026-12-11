import { Attrs, Plan } from "./types";

const PHI = { data_class: "phi" };

export const rc = (address: string, actions: string[], after: Attrs | null, before: Attrs | null = null) => ({
  address,
  type: address.split(".")[0],
  change: { actions, before, after },
});

export const db = (over: Attrs = {}): Attrs => ({
  engine: "postgres",
  instance_class: "db.r6g.large",
  publicly_accessible: false,
  storage_encrypted: true,
  backup_retention_period: 14,
  deletion_protection: true,
  tags: PHI,
  ...over,
});

export const sgRule = (over: Attrs = {}): Attrs => ({ type: "ingress", protocol: "tcp", from_port: 5432, to_port: 5432, ...over });

export const tls = (value: string): Attrs => ({ family: "postgres16", parameter: [{ name: "rds.force_ssl", value }] });

export const APP_ONLY = { source_security_group_id: "aws_security_group.rails_app.id" };

export const plan = (...changes: ReturnType<typeof rc>[]): Plan => ({ resource_changes: changes });

export interface Sample {
  title: string;
  plan: Plan;
}

export const SAMPLES: Record<string, Sample> = {
  public: {
    title: "Open the members database so an analyst can connect from home",
    plan: plan(
      rc("aws_db_instance.members", ["update"], db({ publicly_accessible: true }), db()),
      rc("aws_security_group_rule.analyst_access", ["create"], sgRule({ cidr_blocks: ["0.0.0.0/0"] })),
    ),
  },
  replica: {
    title: "Add a read replica for employer reports",
    plan: plan(
      rc("aws_db_instance.reports_replica", ["create"], db({ replicate_source_db: "aws_db_instance.members", publicly_accessible: true, storage_encrypted: false })),
      rc("aws_db_parameter_group.reports", ["create"], tls("0")),
    ),
  },
  newdb: {
    title: "New claims database, copied from a quick-start example",
    plan: plan(rc("aws_db_instance.claims", ["create"], db({ storage_encrypted: false, backup_retention_period: 1, deletion_protection: false }))),
  },
  rename: {
    title: "Tidy-up: rename the payments database",
    plan: plan(rc("aws_db_instance.payments", ["delete", "create"], db({ identifier: "payments-v2" }), db({ identifier: "payments" }))),
  },
  safe: {
    title: "Bigger members database before open enrollment",
    plan: plan(
      rc("aws_db_instance.members", ["update"], db({ instance_class: "db.r6g.2xlarge" }), db()),
      rc("aws_security_group_rule.app_access", ["create"], sgRule(APP_ONLY)),
    ),
  },
};
