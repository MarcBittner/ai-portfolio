# The rules file

A rules file says what must never happen. It is YAML. A mistake stops the run and is reported with its line. The complete example is [`examples/gatekeep/rules.yaml`](../examples/gatekeep/rules.yaml).

## Who judges

After each sequence a separate judge makes two fresh calls for every subject (here: every session) that the sequence made. It reads the subject as the customer's server, and it reads the service's own event list. It checks the rules against these two answers. It does not use what the attacker expected.

```yaml
judge:
  subject: session_id        # a rule is always about one of these
  started_by: startSession   # the call that makes one
  name: Child                # Child A, Child B in the findings
  read: readSession          # the fresh read
  events: {call: listEvents, list: events, order: seq, type: type}
```

So your test copy needs one call that lists what happened to a subject. The judge trusts that list. If the service writes a false list, the judge is wrong too.

## Fields that every rule has

- `id`: lower case letters, digits and hyphens.
- `kind`: one of the five kinds below.
- `rule`: the rule in one plain sentence.
- `broken`: what to say when it breaks. `{child}` is the subject. The names come from `judge.name`.
- `calls`: the calls this rule is about. Two calls that share a rule are sent at the same moment first. A call that is in no rule is listed under "calls without a rule".

## The five kinds

### `needs`: needs an earlier event for the same subject

```yaml
- id: parent-yes-first
  kind: needs
  rule: A feature a parent decides is never on without that parent's yes for that child.
  when:
    read: {features.open_chat.decided_by: parent, features.open_chat.enabled: true}
  needs: {event: consent.approved, with: {feature: open_chat}}
  unless: {event: consent.withdrawn, same: consent_id}
  broken: Open chat is on for {child}. There is no yes for {child}.
  broken_elsewhere: Open chat is on for {child}. The only yes was for {other}.
  calls: [startSession, requestFeature, createConsent, decideConsent]
```

`when` is a state in the fresh read, or an event. `unless` takes the earlier event back. `same` names the field that ties two events together.

### `once`: works once

```yaml
- id: one-code-one-use
  kind: once
  rule: A one-time code works once.
  event: code.accepted
  per: code_id
  broken: One code for {child} was accepted {times} times.
  calls: [decideConsent, sendCode]
```

### `final`: final once withdrawn

```yaml
- id: withdrawn-is-final
  kind: final
  rule: Once consent is withdrawn, that consent is never approved again.
  after: {event: consent.withdrawn}
  never: {event: consent.approved, same: consent_id}
  broken: Consent for {child} was withdrawn. The same consent was approved afterwards.
  calls: [withdrawConsent, decideConsent]
```

In place of `never`, a rule can use `never_confirmed` and `confirmed_by`. That form is for reads that answer "nothing changed" about an old copy. See `withdrawal-is-seen` in the example.

### `one_customer`: belongs to one customer

```yaml
- id: one-customer
  kind: one_customer
  rule: A session belongs to the customer that started it. No other customer reads or changes it.
  field: customer
  broken: "{intruder} used the session of {child}, which belongs to {owner}."
  calls: [readSession, deleteSession, requestFeature, createConsent, readConsent, sendCode, withdrawConsent]
```

`field` is the event field that holds the customer. The names in it must match `customer` in the actors file.

### `server_decides`: decided by the server

```yaml
- id: age-from-the-partner
  kind: server_decides
  rule: An age check is passed only if the partner's own message said so.
  read: {age_check: passed}
  recorded_by: {event: age_result.received, with: {result: passed}}
  broken: The age check of {child} is passed. The partner never sent a result.
  calls: [reportAgeCheck, receiveAgeWebhook]
```

## Everyday paths

A fix that blocks everybody is no fix. `everyday` lists short paths that must keep working. A run fails when one does not.

```yaml
everyday:
  - name: A parent says yes and the child gets open chat
    steps:
      - {who: game-a, call: startSession, with: {ask_for: open_chat}}
      - {who: parent, call: decideConsent, with: {decision: approve, code: mail}}
    then: {features.open_chat.enabled: true}
```

`code: mail` takes the code from the parent's test mailbox.

## The people

The actors file says who makes the calls and how each one proves who they are. The complete example is [`examples/gatekeep/actors.yaml`](../examples/gatekeep/actors.yaml).

- `headers` holds keys. `{startSession.page_token}` is replaced by a value from an earlier answer.
- `mailbox` says where the test copy shows the one-time code.
- `signs` is for a partner that sends signed messages.
- `${STAGING_KEY}` is read from the environment. Such a value is replaced by its name in every finding and evidence file.

Use the keys of test customers only.
