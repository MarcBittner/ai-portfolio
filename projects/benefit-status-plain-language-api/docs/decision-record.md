# Decision record: generated status messages are checked by rules, not by a second model

**Status:** accepted

## Context
Applicants see internal status codes. Generated explanations read better, but a wrong date or a hinted approval can cost a household its benefits.

## Options
1. Templates only. Safe and predictable, but each program and status needs its own copy, and the wording cannot adapt.
2. Model writes, a second model grades. Flexible, but the grader can be wrong in the same way as the writer, and its verdict changes between versions.
3. Model writes, rules check against the record, template as the fallback.

## Decision
Option 3. Facts that can cause harm (status, dates, amounts, documents, appeal rights) are exact matches against the record.

## Costs
- Rules reject some correct messages, such as a date written another way. The applicant then gets the template, which is the cheaper mistake.
- Each new status needs a template and a rule.

## Rollout for another team
Call the check endpoint on existing copy first and read what it blocks. Turn on generation for one status once its drafts pass. Stop if blocked drafts outnumber sent ones.
