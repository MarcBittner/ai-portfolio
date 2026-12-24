package triage

data class Measured(val plan: Plan, val result: Result, val load: LoadResult?) {
    fun within(budget: Budget) = plan.pages <= budget.maxPages && result.rowsFromDb <= budget.maxRows
}

private fun loadLine(label: String, load: LoadResult?) =
    if (load == null) "- $label: load test not run yet"
    else "- $label: p95 ${load.p95.toInt()} ms against a ${load.targetMs} ms target (${if (load.met) "met" else "missed"})"

fun teamNote(case: Case, before: Measured, after: Measured): String = buildString {
    appendLine("# ${case.title}")
    appendLine()
    appendLine("Use case: ${case.useCase}")
    appendLine("Cause: ${case.cause}")
    appendLine("Fix: ${case.fix}")
    appendLine()
    appendLine("## Evidence (before -> after)")
    appendLine("- Database pages read: ${before.plan.pages} -> ${after.plan.pages}")
    appendLine("- Rows removed by filter: ${before.plan.rowsRemovedByFilter} -> ${after.plan.rowsRemovedByFilter}")
    appendLine("- Rows sent to the service: ${before.result.rowsFromDb} -> ${after.result.rowsFromDb}")
    appendLine("- Memory allocated per request: ${before.result.allocatedKb} KB -> ${after.result.allocatedKb} KB")
    appendLine(loadLine("Before", before.load))
    appendLine(loadLine("After", after.load))
    appendLine()
    appendLine("## Guard it")
    appendLine("CI fails if this use case reads more than ${case.budget.maxPages} pages or sends more than ${case.budget.maxRows} rows to the service.")
    appendLine()
    appendLine("## What to take to the next one")
    appendLine(case.lesson)
}
