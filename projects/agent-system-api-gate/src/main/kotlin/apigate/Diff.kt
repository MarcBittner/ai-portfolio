package apigate

/** A unified diff that `git apply` takes. */
object Diff {
    private data class Edit(val kind: Char, val text: String)

    fun patch(before: List<SourceFile>, after: List<SourceFile>): String {
        val old = before.associateBy { it.path }; val new = after.associateBy { it.path }
        return (old.keys + new.keys).distinct().filter { old[it]?.text != new[it]?.text }
            .joinToString("") { file(it, old[it]?.text, new[it]?.text) }
    }

    private fun lines(s: String?) = when {
        s.isNullOrEmpty() -> emptyList()
        s.endsWith("\n") -> s.dropLast(1).split("\n").map { it + "\n" }
        else -> s.split("\n").let { l -> l.dropLast(1).map { it + "\n" } + l.last() }
    }

    fun file(path: String, before: String?, after: String?): String {
        val edits = edits(lines(before), lines(after))
        val head = "diff --git a/$path b/$path\n" +
            (if (before == null) "new file mode 100644\n" else if (after == null) "deleted file mode 100644\n" else "") +
            (if (edits.isEmpty()) "" else "--- ${if (before == null) "/dev/null" else "a/$path"}\n+++ ${if (after == null) "/dev/null" else "b/$path"}\n")
        val out = StringBuilder(head)
        var i = 0
        while (i < edits.size) {
            if (edits[i].kind == ' ') { i++; continue }
            var start = maxOf(0, i - 3)
            var end = i
            // Two changes with six or fewer equal lines between them share one hunk.
            while (end < edits.size) {
                val next = (end until minOf(edits.size, end + 7)).lastOrNull { edits[it].kind != ' ' } ?: break
                end = next + 1
            }
            end = minOf(edits.size, end + 3)
            val hunk = edits.subList(start, end)
            fun from(kind: Char) = edits.subList(0, start).count { it.kind != kind }
            val oldCount = hunk.count { it.kind != '+' }; val newCount = hunk.count { it.kind != '-' }
            out.append("@@ -${from('+') + if (oldCount > 0) 1 else 0},$oldCount +${from('-') + if (newCount > 0) 1 else 0},$newCount @@\n")
            hunk.forEach { out.append(it.kind).append(it.text); if (!it.text.endsWith("\n")) out.append("\n\\ No newline at end of file\n") }
            i = end
        }
        return out.toString()
    }

    private fun edits(a: List<String>, b: List<String>): List<Edit> {
        var head = 0
        while (head < a.size && head < b.size && a[head] == b[head]) head++
        var tail = 0
        while (tail < a.size - head && tail < b.size - head && a[a.size - 1 - tail] == b[b.size - 1 - tail]) tail++
        val x = a.subList(head, a.size - tail); val y = b.subList(head, b.size - tail)
        val middle = if (x.size.toLong() * y.size > 4_000_000) x.map { Edit('-', it) } + y.map { Edit('+', it) } else longestCommon(x, y)
        return a.take(head).map { Edit(' ', it) } + middle + a.takeLast(tail).map { Edit(' ', it) }
    }

    private fun longestCommon(x: List<String>, y: List<String>): List<Edit> {
        val best = Array(x.size + 1) { IntArray(y.size + 1) }
        for (i in x.indices.reversed()) for (j in y.indices.reversed()) best[i][j] = if (x[i] == y[j]) best[i + 1][j + 1] + 1 else maxOf(best[i + 1][j], best[i][j + 1])
        val out = mutableListOf<Edit>()
        var i = 0; var j = 0
        while (i < x.size || j < y.size) when {
            i < x.size && j < y.size && x[i] == y[j] -> { out += Edit(' ', x[i]); i++; j++ }
            i < x.size && (j == y.size || best[i + 1][j] >= best[i][j + 1]) -> out += Edit('-', x[i++])
            else -> out += Edit('+', y[j++])
        }
        return out
    }
}
