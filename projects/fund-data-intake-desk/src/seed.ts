import type pg from "pg";

export const CLIENTS = { alder: "Alder Ridge Capital", cedar: "Cedar Point Endowment" } as const;

/** For each field, the column names a file may use for it. */
export const STANDARD = { txn_id: ["txn_id"], fund: ["fund"], investor_ref: ["investor_ref"], date: ["date"], kind: ["type"], currency: ["currency"], amount: ["amount"] };

const HEAD = "txn_id,fund,investor_ref,date,type,currency,amount";

export const FILES: Record<string, { name: string; body: string }> = {
  monthly: {
    name: "admin_cashflows_september.csv",
    body: `${HEAD}
T-101,GF2,LP-01,2026-09-04,call,USD,4000000
T-102,GF2,LP-02,2026-09-04,call,USD,2500000
T-103,INF1,LP-01,2026-09-11,call,EUR,1800000
T-104,GF2,LP-01,2026-09-18,distribution,USD,1200000
T-105,INF1,LP-02,2026-09-25,distribution,EUR,350000`,
  },
  renamed: {
    name: "admin_cashflows_october.csv",
    body: `txn_id,fund,investor_ref,date,type,currency,net_amount
T-106,GF2,LP-02,2026-10-06,distribution,USD,900000
T-107,INF1,LP-01,2026-10-09,call,EUR,600000`,
  },
  messy: {
    name: "admin_cashflows_corrections.csv",
    body: `${HEAD}
T-104,GF2,LP-01,2026-09-18,distribution,USD,1250000
T-108,GF2,LP-02,2026-10-14,call,USD,750000
T-109,INF1,LP-02,2026-10-21,distribution,GBP,200000
T-110,GF2,LP-09,2026-10-21,call,USD,100000
T-111,GF2,LP-01,2026-10-22,call,USD,-50000`,
  },
};

export async function seed(c: pg.PoolClient): Promise<void> {
  await c.query(`INSERT INTO funds VALUES ('GF2','alder','Growth Fund II',9800000), ('INF1','alder','Infrastructure Fund I',2900000), ('RE3','cedar','Renewables Fund III',5200000)`);
  await c.query(`INSERT INTO investors (ref, client_id, name) VALUES ('LP-01','alder','Northfield Teachers Pension'), ('LP-02','alder','Harbor Family Office'), ('LP-07','cedar','Cedar Point General Endowment')`);
  await c.query(`INSERT INTO fx_rates SELECT d::date, 'EUR', 1.10 FROM generate_series(date '2026-08-01', date '2026-12-31', interval '1 day') d`);
  for (const client of ["alder", "cedar"]) await c.query("INSERT INTO contracts VALUES ($1, 1, $2)", [client, STANDARD]);
  await c.query(`INSERT INTO cashflows VALUES
    ('alder','T-001','GF2','LP-01','2026-03-02','call','USD',6000000,6000000,1,0),
    ('alder','T-002','INF1','LP-02','2026-04-15','call','EUR',2000000,2200000,1,0),
    ('cedar','C-001','RE3','LP-07','2026-05-20','call','USD',4500000,4500000,1,0),
    ('cedar','C-002','RE3','LP-07','2026-08-03','distribution','USD',600000,600000,1,0)`);
}
