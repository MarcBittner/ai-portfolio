---
name: consent-change
description: Change a consent banner setting safely. Use for any edit to banner text, region modes or GPC handling.
---
1. Call `get_banner_config` and read the current version.
2. Call `draft_banner_change` for one setting at a time.
3. Call `preview_visitor` for EU, US-CA and US-other with GPC on. Advertising must be off wherever `honor_gpc` is true.
4. Call `publish_config`. If the policy gate blocks it, stop and report the gate's reasons; do not work around it.
5. If a published change misbehaves, call `rollback_config` first and investigate second.
