create index ledger_member_recent on ledger_entry (member_id, posted_at desc) include (amount_cents, kind);
