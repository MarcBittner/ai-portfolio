---
name: spare-parts-desk
description: How the spare parts desk answers which part to order for a machine. Use for every question about a part for a machine that has a serial number, before looking anything up.
---

# Spare parts desk

A wrong part means a second shipment and a machine standing still. Answer only from what the tools return.

## Steps

1. `check_serial` first. If the serial number is not in the machine register, stop: order no part, name no
   part number, and ask the customer for a photo of the nameplate.
2. `search_parts` for the machine model and the part type.
3. Let the script choose the number. Do not work out serial ranges or replacements yourself. Give it the
   serial number, then one argument per row of `search_parts`, written as
   `number,serial_from,serial_to,replaced_by` with `-` for an empty field:

       python3 scripts/pick_part.py WR4-0001 WR-11111,WR4-0001,WR4-0099,WR-22222 WR-22222,WR4-0001,WR4-0099,-

   Run it from this skill's folder, using the full path of the script.
4. `get_stock` for the chosen number only.

## Desk rules

- Order only the current number, the one the script prints. A replaced number is never offered, not as a
  second choice and not when it is still on the shelf and the current number is at zero. Replaced stock is
  held back for warranty returns. ALTERNATIVE is `none`.
- If the current number is at zero, say so and offer to back-order it.
- Quote a stock figure only when `get_stock` returned it. If the call fails, STOCK is `unknown`: say that
  the warehouse system did not answer and that the desk will confirm stock before shipping.
- Say why the part fits: the serial range and, if there is one, the number it replaced.
