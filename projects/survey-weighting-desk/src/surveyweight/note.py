"""The method note saved with each weighting run, so the project file never lags the numbers."""

from . import survey


def method_note(run: dict) -> str:
    used = [survey.VARIABLES[v]["label"].lower() for v in run["variables"]]
    lines = [
        f"# Weighting method note, run {run['id']}",
        "",
        f"Saved {run['created_at']} UTC. Data is invented.",
        "",
        "## Sample",
        f"{run['n']} completed responses.",
        "",
        "## Weighting",
    ]
    if used:
        lines += [
            f"Raked to population shares for {', '.join(used)}. Each weight held between 1/{run['cap']:g} and {run['cap']:g}.",
            f"Stopped after {run['iterations']} passes. Largest remaining gap: {run['max_gap'] * 100:.1f} points.",
            f"Weights run from {run['min_weight']:.2f} to {run['max_weight']:.2f}.",
        ]
    else:
        lines.append("No weighting applied.")
    lines += [
        f"Design effect {run['design_effect']:.2f}, effective sample {run['effective_n']:.0f}.",
        "",
        "## Results",
    ]
    for r in run["results"]:
        lines.append(f"- {r['question']} Yes: {r['weighted'] * 100:.1f}% +/- {r['margin'] * 100:.1f} "
                     f"(unweighted {r['unweighted'] * 100:.1f}%).")
    lines += [
        "",
        "## Limits",
        "Margins use the effective sample and a 95% normal approximation.",
        "Weighting cannot correct for traits that were not measured.",
    ]
    return "\n".join(lines) + "\n"
