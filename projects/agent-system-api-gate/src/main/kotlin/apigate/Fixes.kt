package apigate

import com.github.javaparser.ast.Node
import com.github.javaparser.ast.body.ClassOrInterfaceDeclaration
import com.github.javaparser.ast.expr.MethodCallExpr
import com.github.javaparser.ast.stmt.ExpressionStmt
import com.github.javaparser.ast.stmt.Statement

/** Fixes written by rule, one per known cause. Each is judged again by [refusal] before it is shown. */
class Fixes(private val files: List<SourceFile>, private val userdebug: Boolean) {
    fun forFinding(id: String): List<SourceFile>? {
        var now = files
        // One fault can have two causes in a row, for example a list that is neither installed nor on the right partition.
        repeat(4) {
            val change = Change(now, userdebug)
            if (Gate(change).report().findings.none { it.id == id }) return now.takeIf { it != files }
            now = step(change, id) ?: return null
        }
        return null
    }

    private fun step(change: Change, id: String): List<SourceFile>? {
        val subject = id.substringAfter(':')
        return when (id.substringBefore(':')) {
            "allowlist" -> allowlist(change, subject)
            "find" -> find(change, subject)
            "check" -> checkFirst(change, subject)
            "confirm" -> confirm(change, subject)
            "wide-label" -> narrow(change)
            "enforce-off" -> change.packages.enforceSetting?.second?.let { ref -> change.editLine(ref) { l -> l.replace(Regex("""(ro\.control_privapp_permissions\s*\??=\s*)\w*"""), "$1enforce") } }
            else -> null
        }
    }

    private fun Change.text(path: String) = files.first { it.path == path }.text
    private fun Change.with(path: String, text: String) = files.map { if (it.path == path) it.copy(text = text) else it }.takeIf { it != files }
    private fun Change.editLine(ref: Ref, f: (String) -> String): List<SourceFile>? =
        with(ref.path, text(ref.path).split("\n").mapIndexed { i, l -> if (i == ref.line - 1) f(l) else l }.joinToString("\n"))

    /** Rewrites one Blueprint module, from its opening line to the closing brace in the first column. */
    private fun Change.editModule(m: BpModule, f: (MutableList<String>) -> Unit): List<SourceFile>? {
        val lines = text(m.ref.path).split("\n")
        val end = (m.ref.line - 1 until lines.size).firstOrNull { lines[it].startsWith("}") } ?: return null
        val body = lines.subList(m.ref.line - 1, end + 1).toMutableList()
        f(body)
        return with(m.ref.path, (lines.subList(0, m.ref.line - 1) + body + lines.subList(end + 1, lines.size)).joinToString("\n"))
    }

    private fun allowlist(change: Change, pkg: String): List<SourceFile>? {
        val p = change.packages
        val app = p.apps.firstOrNull { it.packageName == pkg } ?: return null
        val missing = app.requests.keys.filter { p.needsAllowlist(app, it) && p.allowlisted(app, it) == null }
        val list = p.allowlists.firstOrNull { it.packageName == pkg && missing.all { m -> m in it.granted } } ?: p.allowlists.firstOrNull { it.packageName == pkg } ?: return null
        val module = list.module ?: return null
        return when {
            list.partition != app.partition -> change.editModule(module) { b ->
                b.removeAll { Regex("""^\s*(system_ext_specific|product_specific|soc_specific|vendor|proprietary|device_specific):""").containsMatchIn(it) }
                if (app.partition != "system") b.add(b.size - 1, "    ${if (app.partition == "vendor") "soc" else app.partition}_specific: true,")
            }
            !list.readFromEtc -> change.editModule(module) { b ->
                b.removeAll { Regex("""^\s*(sub_dir|relative_install_path):""").containsMatchIn(it) }
                b.add(b.size - 1, "    sub_dir: \"permissions\",")
            }
            !list.installed -> change.editModule(app.module) { b ->
                val at = b.indexOfFirst { Regex("""^\s*required:\s*\[""").containsMatchIn(it) }
                if (at < 0) b.add(b.size - 1, "    required: [\"${module.name}\"],") else b[at] = b[at].replaceFirst("[", "[\"${module.name}\", ").replace(", ]", "]")
            }
            else -> {
                val text = change.text(list.ref.path).split("\n").toMutableList()
                val close = (list.ref.line until text.size).firstOrNull { "</privapp-permissions>" in text[it] } ?: return null
                text.addAll(close, missing.filter { it !in list.granted }.map { "        <permission name=\"$it\"/>" })
                change.with(list.ref.path, text.joinToString("\n"))
            }
        }
    }

    private fun find(change: Change, caller: String): List<SourceFile>? {
        val app = change.packages.apps.firstOrNull { it.packageName == caller } ?: return null
        val domain = change.seapp.domain(app.identity)?.first ?: return null
        val type = change.contexts.label(change.service).first
        val rule = "allow $domain $type:service_manager find;"
        val loose = Policy(Base.policy + change.te, Base.policy.map { it.path }.toSet(), true)
        val debug = loose.allowing(domain, type, "service_manager", "find")?.takeIf { !it.fromBase }
        if (debug == null) {
            val path = (change.policy.typeRef(domain) ?: change.policy.typeRef(type))?.path?.takeIf { p -> files.any { it.path == p } } ?: return null
            return change.with(path, change.text(path).trimEnd('\n') + "\n\n" + rule + "\n")
        }
        val text = change.text(debug.ref.path)
        val lines = text.split("\n")
        val at = lines.take(debug.ref.line - 1).sumOf { it.length + 1 }
        val open = text.lastIndexOf("userdebug_or_eng(", at + lines[debug.ref.line - 1].length)
        val close = text.indexOf("')", maxOf(open, 0))
        val from = text.indexOf("allow", at); val to = text.indexOf(';', maxOf(from, 0)) + 1
        if (open < 0 || from < 0 || to <= 0 || close < to) return null
        val statement = text.substring(from, to)
        val left = text.substring(open, from).trimEnd(' ') + text.substring(to, close)
        val empty = left.substringAfter("`").lines().all { it.isBlank() || it.trim().startsWith("#") }
        return change.with(debug.ref.path, text.substring(0, open) + (if (empty) "" else "$left')\n") + statement + text.substring(close + 2))
    }

    private fun narrow(change: Change): List<SourceFile>? {
        val type = change.contexts.label(change.service).first
        val f = change.te.firstOrNull { Regex("""(?m)^\s*type\s+${Regex.escape(type)}\b""").containsMatchIn(it.text) } ?: return null
        val text = Regex("""(?m)^(\s*type(?:attribute)?\s+${Regex.escape(type)}\b)([^;]*);""").replace(f.text) { m ->
            val kept = m.groupValues[2].split(',').filter { it.trim() !in setOf("app_api_service", "ephemeral_app_api_service") }
            m.groupValues[1] + kept.joinToString(",") + ";"
        }
        return change.with(f.path, text)
    }

    private class Body(val change: Change, val code: MethodCode, val stub: ClassOrInterfaceDeclaration) {
        val path = code.ref.path
        val lines = change.files.first { it.path == path }.text.split("\n")
        val statements: List<Statement> = code.node.body.get().statements
        fun first(n: Node) = n.begin.get().line - 1
        fun last(n: Node) = n.end.get().line - 1
        /** The statement has its lines to itself, so the lines can be moved as they are. */
        fun alone(n: Node) = lines.subList(first(n), last(n) + 1).joinToString("\n").trim() == lines.joinToString("\n").substring(offset(n, true), offset(n, false)).trim()
        private fun offset(n: Node, start: Boolean): Int {
            val p = if (start) n.begin.get() else n.end.get()
            return lines.take(p.line - 1).sumOf { it.length + 1 } + p.column - (if (start) 1 else 0)
        }
        fun indent(n: Node) = lines[first(n)].takeWhile { it == ' ' || it == '\t' }
    }

    private fun body(change: Change, method: String): Body? =
        change.code[method]?.let { Body(change, it, change.implementation!!.third) }?.takeIf { it.statements.isNotEmpty() && it.first(it.statements[0]) > it.first(it.code.node.body.get()) }

    private fun isEnforce(n: Node) = n is ExpressionStmt && (n.expression as? MethodCallExpr)?.nameAsString.let { it != null && (it.startsWith("enforceCalling") || it.endsWith("_enforcePermission")) }

    private fun checkFirst(change: Change, method: String): List<SourceFile>? {
        val b = body(change, method) ?: return null
        val indent = b.indent(b.statements[0])
        val top = b.first(b.statements[0])
        val out = b.lines.toMutableList()
        val inBody = b.code.node.findAll(ExpressionStmt::class.java)
        val check = inBody.firstOrNull { isEnforce(it) }
        val unused = inBody.firstOrNull { s -> (s.expression as? MethodCallExpr)?.nameAsString?.startsWith("checkCalling") == true }
        val wanted = change.contract.methods[method]?.permission
        when {
            check != null -> {
                if (!b.alone(check) || check == b.statements[0]) return null
                val from = b.first(check); val to = b.last(check) + 1
                val old = b.indent(check)
                val moved = b.lines.subList(from, to).map { (indent + it.removePrefix(old)).replace("enforceCallingPermission(", "enforceCallingOrSelfPermission(") }
                out.subList(from, to).clear()
                out.addAll(top, moved)
            }
            unused != null && b.first(unused) == b.last(unused) -> {
                val at = b.first(unused)
                out[at] = Regex("""checkCalling(?:OrSelf)?Permission\(([^()]*)\)""").replace(out[at]) { "enforceCallingOrSelfPermission(${it.groupValues[1]}, \"$method\")" }
            }
            b.code.node.annotations.any { it.nameAsString.endsWith("EnforcePermission") } -> out.add(top, "${indent}super.${method}_enforcePermission();")
            wanted != null -> {
                val context = generateSequence(b.stub as Node) { it.parentNode.orElse(null) }.filterIsInstance<ClassOrInterfaceDeclaration>()
                    .flatMap { it.fields }.firstOrNull { it.elementType.toString() == "Context" }?.variables?.firstOrNull()?.nameAsString ?: return null
                val name = if (wanted.startsWith("android.permission.")) "android.Manifest.permission." + wanted.substringAfterLast('.') else "\"$wanted\""
                out.add(top, "$indent$context.enforceCallingOrSelfPermission($name, \"$method\");")
            }
            else -> return null
        }
        return change.with(b.path, out.joinToString("\n"))
    }

    private fun confirm(change: Change, method: String): List<SourceFile>? {
        val b = body(change, method) ?: return null
        val gate = change.contract.methods[method]?.confirm ?: return null
        val own = b.stub.getMethodsByName(gate).firstOrNull { it.parameters.size == 1 && it.parameters[0].type.toString() == "String" && it.type.toString() == "void" } ?: return null
        val after = b.statements.takeWhile { isEnforce(it) }.lastOrNull()
        val at = if (after == null) b.first(b.statements[0]) else b.last(after) + 1
        val out = b.lines.toMutableList()
        out.add(at, "${b.indent(b.statements[0])}${own.nameAsString}(\"$method\");")
        return change.with(b.path, out.joinToString("\n"))
    }
}

/**
 * Why a proposed set of files is not taken, or null when it may be shown.
 * It asks the same gate again, on both build types, so a proposal cannot pass by its wording.
 */
fun refusal(before: List<SourceFile>, after: List<SourceFile>, id: String, userdebug: Boolean): String? {
    val contract = { f: List<SourceFile> -> f.filter { Contract.isContract(it) } }
    if (contract(before) != contract(after)) return "it changes the contract instead of the code"
    for (build in listOf(userdebug, !userdebug)) {
        val old = check(before, build)
        val new = try { check(after, build) } catch (e: UnreadableInput) { return "the result cannot be read: ${e.message}" }
        if (build == userdebug && new.findings.any { it.id == id }) return "the fault is still there"
        if (old.methods != new.methods) return "it adds or removes a method"
        if (old.callers.map { it.id } != new.callers.map { it.id }) return "it adds or removes an app"
        new.cells.firstOrNull { c -> c.expected != true && c.reaches && old.cells.any { it.method == c.method && it.caller == c.caller && !it.reaches } }
            ?.let { return "it lets ${new.callers.first { w -> w.id == it.caller }.label} call ${it.method}()" }
        // On a phone that does not boot, nobody had a way in that could be lost.
        if (old.bootOk) new.cells.firstOrNull { c -> c.expected == true && !c.reaches && old.cells.any { it.method == c.method && it.caller == c.caller && it.reaches } }
            ?.let { return "it keeps ${new.callers.first { w -> w.id == it.caller }.label} out of ${it.method}()" }
        new.findings.firstOrNull { f -> old.findings.none { it.id == f.id } && !(f.stage == Stage.NOT_READ && old.findings.any { it.title == f.title }) }
            ?.let { return "it brings a new fault: ${it.title}" }
    }
    return null
}
