package apigate

data class SourceFile(val path: String, val text: String) {
    val name get() = path.substringAfterLast('/')
    val dir get() = path.substringBeforeLast('/', "")
}

data class Ref(val path: String, val line: Int)

/** When a phone would show the fault to the people working on it. */
enum class Stage { BUILD, BOOT, CALL, NEVER, NOT_READ }

data class Finding(
    val id: String,
    val stage: Stage,
    /** Blocking findings stop the change; the others are open points. */
    val blocking: Boolean,
    val title: String,
    val why: String,
    val action: String,
    val refs: List<Ref>,
    val methods: List<String> = emptyList(),
)

data class Step(val layer: String, val ok: Boolean, val text: String, val ref: Ref?)

data class Cell(
    val method: String,
    val caller: String,
    /** null when no contract covers the method. */
    val expected: Boolean?,
    val reaches: Boolean,
    val steps: List<Step>,
) {
    val wrong get() = expected != null && expected != reaches
}

data class Caller(val id: String, val label: String, val detail: String)

data class Report(
    val verdict: String,
    val headline: String,
    val buildOk: Boolean,
    val bootOk: Boolean,
    val service: String,
    val methods: List<String>,
    val holds: Map<String, List<String>>,
    val callers: List<Caller>,
    val cells: List<Cell>,
    val findings: List<Finding>,
)

class UnreadableInput(message: String) : Exception(message)
