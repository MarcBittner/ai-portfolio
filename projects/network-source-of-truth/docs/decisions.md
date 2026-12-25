# Design decisions

Each entry: the choice, why, and what it costs.

## 1. Device and address writes go through a service layer
The API places devices and allocates addresses through `dcim/services.py`. The seed writes directly, so it skips these checks.
Cost: model `save()` alone does not validate, so new write paths must call a service.

## 2. Explicit change records, not signals
A service records the change and queues the webhook with `transaction.on_commit`. Signals miss bulk writes silently and hide the order of effects.
Cost: each new write has one more line to remember.

## 3. Rack placement locks the rack row
`SELECT ... FOR UPDATE` serialises placements in one rack only. An exclusion constraint would also work but needs the unit range stored on the device.

## 4. Address allocation takes an advisory lock per prefix
The free address does not exist as a row yet, so there is no row to lock.

## 5. PostgreSQL `inet` and `cidr`, with a GiST index
Containment (`<<=`) stays in the database and is indexable. The index is built `CONCURRENTLY` in its own non-atomic migration.

## 6. RQ on Redis for background work
Small surface and retries with a scheduler. Cost: jobs are not transactional with the database, hence enqueue on commit and idempotent jobs.

## 7. Plugins are Django apps listed in `PLUGINS`
Each gets its own URL prefix. The custom-objects plugin builds models in a private app registry, so runtime types never leak into Django's global state.
Cost: runtime types have no migrations; changing fields would need its own schema-change path.
