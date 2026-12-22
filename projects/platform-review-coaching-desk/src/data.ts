export interface Change { id: string; author: string; title: string; path: string; code: string }

export const ENGINEERS: Record<string, { level: string; goal: string }> = {
  Rowan: { level: "Mid-level", goal: "Wants to own a production service end to end" },
  Priya: { level: "Senior", goal: "Working toward Staff: wants cross-team design work" },
  Mateo: { level: "Junior", goal: "Wants to be trusted with infrastructure changes" },
};

export const CHANGES: Change[] = [
  { id: "PR-412", author: "Mateo", title: "Let the reporting tool reach the donations database", path: "infra/rds.tf", code:
`resource "aws_security_group_rule" "reporting" {
  type        = "ingress"
  from_port   = 3306
  to_port     = 3306
  cidr_blocks = ["0.0.0.0/0"]
}

resource "aws_db_instance" "donations" {
  engine              = "mysql"
  multi_az            = true
  deletion_protection = false
  skip_final_snapshot = true
}` },
  { id: "PR-418", author: "Rowan", title: "Deploy the receipts service", path: ".github/workflows/deploy.yml", code:
`jobs:
  test:
    runs-on: self-hosted
    steps:
      - run: npm test
  deploy:
    runs-on: self-hosted
    env:
      AWS_ACCESS_KEY_ID: \${{ secrets.KEY_ID }}
      AWS_SECRET_ACCESS_KEY: \${{ secrets.KEY }}
    steps:
      - run: helm upgrade receipts ./chart` },
  { id: "PR-421", author: "Rowan", title: "Receipts deployment manifest", path: "k8s/receipts.yaml", code:
`apiVersion: apps/v1
kind: Deployment
metadata:
  name: receipts
spec:
  replicas: 1
  template:
    spec:
      containers:
        - name: receipts
          image: registry/receipts:latest` },
  { id: "PR-425", author: "Priya", title: "Rename donor_note to memo", path: "database/migrations/2026_rename_note.php", code:
`Schema::table('donations', function (Blueprint $table) {
    $table->renameColumn('donor_note', 'memo');
    $table->string('memo_source');
});` },
  { id: "PR-430", author: "Priya", title: "Campaign totals endpoint", path: "api/totals.ts", code:
`export async function totals(db: Db, org: string, ids: string[]) {
  const rows = await db.query(\`SELECT * FROM campaigns WHERE org = '\${org}'\`);
  for (const id of ids) {
    await db.query("SELECT SUM(amount) FROM donations WHERE campaign = ?", [id]);
  }
  return rows;
}` },
  { id: "PR-433", author: "Mateo", title: "Scale the checkout API for giving day", path: "k8s/checkout.yaml", code:
`apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 6
  template:
    spec:
      containers:
        - name: checkout
          image: registry/checkout:9f2c1ab
          readinessProbe:
            httpGet: { path: /health, port: 8080 }` },
];
