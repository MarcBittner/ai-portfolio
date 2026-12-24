"""The dispute as a letter. It is built from the open findings only, so it cannot claim a point already given up."""
from .contract import Contract, Review
from .tickets import span


def letter(out: dict, contract: Contract, review: Review) -> str:
    d, bill = out["decision"], out["invoice"]
    lines = [f"Subject: {out['period']} service review and invoice {review.invoice_number}", "",
             f"To {contract.provider},", ""]
    if d["rate"] is not None:
        lines += [f"We checked your {out['period']} report against the ticket history, using the contract's clock.", ""]
        for key, name in (("response", "First response"), ("resolution", "Resolution")):
            said, ours = out["reported_rates"][key], d["rates"][key]
            m = out["measures"][key]["contract"]
            reported = "no result" if said is None else f"{said:g}%"
            lines.append(f"- {name}: you reported {reported}; we count {ours:g}% ({m['met']} of {m['counted']} tickets)."
                         if ours is not None else f"- {name}: no counted tickets.")
        lines.append("")
    against = [r for r in out["tickets"] if r["changed"]
               and "missed" in (r["resolution"]["result"], r["response"]["result"])]
    if against:
        lines += ["Tickets you did not report as missed, and we do:", ""]
        for r in against:
            part = r["resolution"] if r["resolution"]["result"] == "missed" else r["response"]
            so_far = " so far" if part is r["resolution"] and not part["end"] else ""
            lines.append(f"- {r['ticket']} ({r['summary']}): {span(part['used'])}{so_far} "
                         f"against {span(part['target'])}.")
            for f in r["findings"]:
                if not f["accepted"]:
                    when = f"{f['from']} to {f['to']}: " if f["to"] else ""
                    lines.append(f"  {when}{f['text']} {f['clause']}.")
        lines.append("")
    yours = [r["ticket"] for r in out["tickets"] if any(f["kind"] == "in_favour" for f in r["findings"])]
    if yours:
        lines += [f"Corrected in your favour: {', '.join(yours)}.", ""]
    moved = [r["ticket"] for r in out["tickets"] if any(f["kind"] == "other_month" for f in r["findings"])]
    if moved:
        lines += [(f"Not counted in {out['period']}, because the target ran out or was met in another month: "
                   f"{', '.join(moved)}."), ""]
    given = [f for r in out["tickets"] for f in r["findings"] if f["accepted"]]
    if given:
        lines += [f"We accepted your evidence on {len(given)} ticket point{'s' if len(given) > 1 else ''}.", ""]
    open_lines = [f for f in bill["findings"] if not f["accepted"]]
    if open_lines:
        lines += [f"Invoice {review.invoice_number}, lines we dispute:", ""]
        lines += [f"- Line {f['line']}, {f['item']}: ${f['amount']:,.2f}. {f['text']} {f['clause']}." for f in open_lines]
        lines.append("")
    lines += [f"Invoiced: ${bill['invoiced']:,.2f}", f"Overbilled: ${bill['overbilled']:,.2f}",
              f"Service credit: ${d['credit']:,.2f} ({d['credit_percent']:g}% of ${bill['recurring']:,.2f} recurring fees)"]
    if not d["held"]:
        lines.append(f"We will pay ${d['pay_now']:,.2f} in full.")
    elif d["claim_later"]:
        lines.append(f"The dispute period ended on {d['dispute_by_text']}. We will pay ${d['pay_now']:,.2f} and ask for a credit "
                     f"of ${d['claim_later']:,.2f} on your next invoice.")
    else:
        lines.append(f"We will pay ${d['pay_now']:,.2f} and dispute ${d['held']:,.2f}, "
                     f"within the period that ends on {d['dispute_by_text']}.")
    lines.append("")
    if d["action"] in ("notice", "exit"):
        lines += [(f"{len(d['misses'])} of the last {contract.window_months} months were under {contract.sla_target:g}%. "
                  "Under the contract we may leave without the exit fee, and we reserve that right."), ""]
    elif d["action"] == "improve":
        lines += ["Please send a written improvement plan before our next service review.", ""]
    if d["held"]:
        lines.append("If you have evidence we have not seen, such as a call record or a vendor case number, "
                     "send it with the ticket number and we will run the clock again.")
    return "\n".join(lines).rstrip() + "\n"


