# File formats

## Map of one build (JSON)

```json
{
  "app": "Example", "build": "2.0", "start": "home",
  "facts": {"plan": {"label": "plan", "question": "Which plan is this customer on?", "values": ["prepaid", "monthly"]}},
  "state": {"auto_pay": {"label": "Auto pay", "values": ["off", "on"], "start": "off"}},
  "screens": {
    "home": {"title": "Example", "controls": [{"label": "Bills", "kind": "row", "leads_to": "bills"}]},
    "bills": {"title": "Bills", "controls": [
      {"label": "Auto pay", "kind": "switch", "toggles": "auto_pay", "when": {"plan": "monthly"}},
      {"label": "Remove card", "kind": "button", "sets": {"auto_pay": "off"}, "notice": "Card removed"}]}
  }
}
```

- `facts`: what is true about the customer and never changes during an answer.
- `state`: what the app can change. `start` is its value before the first step.
- `kind` of a control: `row`, `button`, `switch`, or `text` for words that cannot be tapped.
- `leads_to`: the screen that opens. Without it the screen stays.
- `sets`: state values after a tap. `toggles`: a state value with two settings that flips.
- `when`: the control is shown only if these facts or state values hold.
- `notice`: the message the app shows afterwards.
- Keep the ids of screens and state values the same from build to build. Goals refer to them. Labels may change.
- There is no Back button in a map. Add a control where the app has one that answers use.

## One answer (Markdown)

```
---
id: H-1
title: Pay every bill automatically
customers_say:
- I keep forgetting to pay
verified_on: 1.9
goal: auto_pay = on
may_change: nothing else
---
1. Open **Bills**.
2. Turn on **Auto pay**.
```

- `goal`: a state value (`auto_pay = on`) or a screen (`screen bills`).
- `may_change`: other state values this answer may touch, separated by commas.
- Each control name is in bold. A step without a bold name is not carried out, and the report lists it.
- Many answers can be pasted one after the other.
