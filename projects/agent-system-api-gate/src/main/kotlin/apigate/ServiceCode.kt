package apigate

import com.github.javaparser.JavaParser
import com.github.javaparser.ParserConfiguration
import com.github.javaparser.ast.CompilationUnit
import com.github.javaparser.ast.Node
import com.github.javaparser.ast.body.ClassOrInterfaceDeclaration
import com.github.javaparser.ast.body.MethodDeclaration
import com.github.javaparser.ast.expr.*
import com.github.javaparser.ast.stmt.*

data class AidlMethod(val name: String, val permission: String?, val ref: Ref)
data class AidlInterface(val name: String, val methods: List<AidlMethod>, val ref: Ref)

fun readAidl(file: SourceFile): AidlInterface? {
    val code = blankComments(file.text)
    fun line(at: Int) = code.substring(0, at).count { it == '\n' } + 1
    val head = Regex("""\binterface\s+(\w+)\s*\{""").find(code) ?: return null
    val body = code.substring(head.range.last + 1)
    val offset = head.range.last + 1
    val methods = Regex("""((?:@\w+(?:\([^)]*\))?\s*)*)(?:oneway\s+)?[\w.]+(?:\s*<[^;(]*>)?(?:\s*\[\s*])?\s+(\w+)\s*\([^)]*\)\s*(?:=\s*\d+\s*)?;""")
        .findAll(body).map { m ->
            val permission = Regex("""@EnforcePermission\(\s*(?:value\s*=\s*)?"?([\w.]+)"?\s*\)""").find(m.groupValues[1])?.let { permissionName(it.groupValues[1]) }
            AidlMethod(m.groupValues[2], permission, Ref(file.path, line(offset + m.groups[2]!!.range.first)))
        }.toList()
    return AidlInterface(head.groupValues[1], methods, Ref(file.path, line(head.range.first)))
}

fun permissionName(s: String): String = if (s.contains(".permission.") && !s.contains("Manifest")) s else "android.permission." + s.substringAfterLast('.')

/** What must be true of the caller for the code after a check to run. */
sealed interface Guard {
    /** The caller holds at least one of these. */
    data class Permission(val anyOf: Set<String>) : Guard
    /** The caller is one of these fixed system accounts. */
    data class Uid(val name: String) : Guard
    /** The check refuses every caller. */
    data object Nobody : Guard
    data class Confirmed(val by: String) : Guard
}

enum class Fault { AFTER_CLEAR, RESULT_UNUSED, NEVER_PASSES, ON_ANOTHER_THREAD }

data class Note(val fault: Fault, val permission: String, val line: Int, val call: String)
data class Effect(val line: Int, val what: String, val guards: Set<Guard>)

class MethodCode(
    val name: String,
    val ref: Ref,
    val node: MethodDeclaration,
    val effects: List<Effect>,
    /** The guards in force at each place where the method returns normally. */
    val exits: List<Set<Guard>>,
    val notes: List<Note>,
    val unclear: List<Problem>,
    val identityLeak: Int?,
)

class ServiceCode(private val file: SourceFile, private val gates: Set<String>) {
    private val unit: CompilationUnit
    val published: List<Triple<String?, String, Ref>>

    init {
        depthGuard(file)
        val result = JavaParser(ParserConfiguration().setLanguageLevel(ParserConfiguration.LanguageLevel.JAVA_17)).parse(file.text)
        unit = result.result.orElse(null)?.takeIf { result.isSuccessful } ?: throw UnreadableInput(
            "${file.path} is not valid Java: " + result.problems.firstOrNull()?.let { p ->
                val at = p.location.flatMap { it.begin.range }.map { "line ${it.begin.line}, " }.orElse("")
                at + p.message.lineSequence().first().take(160)
            },
        )
        published = unit.findAll(MethodCallExpr::class.java)
            .filter { it.nameAsString == "publishBinderService" || (it.nameAsString == "addService" && it.scope.map { s -> s.toString().endsWith("ServiceManager") }.orElse(false)) }
            .filter { it.arguments.isNotEmpty() }
            .map { Triple(text(it.arguments[0]), it.arguments[0].toString(), Ref(file.path, line(it))) }
    }

    fun stub(interfaceName: String): ClassOrInterfaceDeclaration? = unit.findAll(ClassOrInterfaceDeclaration::class.java)
        .firstOrNull { c -> c.extendedTypes.any { it.nameWithScope.endsWith("$interfaceName.Stub") } }

    fun method(stub: ClassOrInterfaceDeclaration, name: String): MethodCode? {
        val m = stub.getMethodsByName(name).firstOrNull { it.body.isPresent } ?: return null
        return Walk(stub, m).run()
    }

    private fun line(n: Node) = n.begin.map { it.line }.orElse(1)

    /** The string a name or a literal stands for, when this file says so. */
    private fun text(e: Expression): String? = when {
        e is StringLiteralExpr -> e.value
        else -> {
            val name = e.toString().substringAfterLast('.')
            unit.findAll(com.github.javaparser.ast.body.FieldDeclaration::class.java).flatMap { it.variables }
                .firstOrNull { it.nameAsString == name }?.initializer?.orElse(null)?.let { (it as? StringLiteralExpr)?.value }
        }
    }

    private fun permission(e: Expression): String? = text(e) ?: when (e) {
        is FieldAccessExpr -> if (e.scope.toString().endsWith("permission")) permissionName(e.nameAsString) else null
        is NameExpr -> unit.imports.firstOrNull { it.isStatic && !it.isAsterisk && it.nameAsString.endsWith(".permission.${e.nameAsString}") }
            ?.let { "android.permission." + e.nameAsString }
            ?: if (unit.imports.any { it.isStatic && it.isAsterisk && it.nameAsString.endsWith("Manifest.permission") }) "android.permission." + e.nameAsString else null
        else -> null
    }

    private data class State(val cleared: Boolean, val guards: Set<Guard>, val dead: Boolean = false)

    /** A condition read as: what is known of the caller when it is true, and when it is false. */
    private data class Known(val whenTrue: Set<Guard>, val whenFalse: Set<Guard>)

    private class Local(val value: Expression, val cleared: Boolean)

    /**
     * Follows one Binder method statement by statement and keeps two things: whose identity the thread
     * carries, and which checks have passed on that identity. Every piece of work is noted with the
     * checks in force when it starts.
     */
    private inner class Walk(private val stub: ClassOrInterfaceDeclaration, private val entry: MethodDeclaration) {
        private val effects = linkedMapOf<Pair<Int, Set<Guard>>, Effect>()
        private val notes = linkedSetOf<Note>()
        private val unclear = linkedSetOf<Problem>()
        private val locals = HashMap<String, Local>()
        private val harmless = entry.parameters.map { it.nameAsString }.toMutableSet()
        private val returns = ArrayDeque<MutableList<State>>()
        private val active = ArrayDeque<String>()
        private var background = false
        private var steps = 0

        /** Helpers that call helpers can multiply the work without end. */
        private fun step() {
            if (++steps > 200_000) throw UnreadableInput("${file.path}: ${entry.nameAsString}() branches too often to follow")
        }
        private val owners = generateSequence(stub as Node) { it.parentNode.orElse(null) }.filterIsInstance<ClassOrInterfaceDeclaration>().toList()
        private val fields = owners.flatMap { it.fields }.filter { !(it.isStatic && it.isFinal) }.flatMap { f -> f.variables.map { it.nameAsString } }.toSet()

        fun run(): MethodCode {
            returns.addLast(mutableListOf())
            val end = block(entry.body.get(), State(false, emptySet()))
            val out = returns.removeLast()
            if (!end.dead) out += end
            val exits = out.map { it.guards }.distinct()
            val work = effects.values.toList().ifEmpty { exits.map { Effect(line(entry), "return", it) } }
            val cleared = entry.findAll(MethodCallExpr::class.java).firstOrNull { it.nameAsString == "clearCallingIdentity" }
            val restored = entry.findAll(TryStmt::class.java).any { t ->
                t.finallyBlock.map { f -> f.findAll(MethodCallExpr::class.java).any { it.nameAsString == "restoreCallingIdentity" } }.orElse(false)
            }
            return MethodCode(entry.nameAsString, Ref(file.path, line(entry)), entry, work, exits, notes.toList(), unclear.toList(),
                if (cleared != null && !restored) line(cleared) else null)
        }

        private fun merge(states: List<State>): State {
            val live = states.filter { !it.dead }
            if (live.isEmpty()) return State(false, emptySet(), dead = true)
            return State(live.any { it.cleared }, live.map { it.guards }.reduce { a, b -> a intersect b })
        }

        private fun block(b: BlockStmt, start: State) = b.statements.fold(start) { s, st -> statement(st, s) }

        private fun statement(st: Statement, s: State): State {
            if (s.dead) return s
            return when (st) {
                is BlockStmt -> block(st, s)
                is ExpressionStmt -> {
                    val e = st.expression
                    if (e is MethodCallExpr && e.nameAsString in CHECKS) notes += Note(Fault.RESULT_UNUSED, e.arguments.firstOrNull()?.let { permission(it) } ?: "a permission", line(e), e.nameAsString)
                    if (e is MethodCallExpr && e.nameAsString in gates && ownMethod(e)?.type?.toString() == "boolean") {
                        unclear += Problem("the answer of ${e.nameAsString}() is not used", Ref(file.path, line(e)))
                        return expression(e, s, gateCounts = false)
                    }
                    expression(e, s)
                }
                is ReturnStmt -> {
                    val after = st.expression.map { expression(it, s) }.orElse(s)
                    returns.last() += after
                    after.copy(dead = true)
                }
                is ThrowStmt -> expression(st.expression, s).copy(dead = true)
                is IfStmt -> {
                    val known = condition(st.condition, s.cleared)
                    val before = expression(st.condition, s)
                    val yes = statement(st.thenStmt, before.copy(guards = before.guards + known.whenTrue))
                    val no = before.copy(guards = before.guards + known.whenFalse).let { b -> st.elseStmt.map { statement(it, b) }.orElse(b) }
                    merge(listOf(yes, no))
                }
                is TryStmt -> {
                    val opened = st.resources.fold(s) { a, r -> expression(r, a) }
                    val body = block(st.tryBlock, opened)
                    // A handler starts with the checks that had passed before the try: any later one may be what threw.
                    val identity = opened.cleared || st.tryBlock.findAll(MethodCallExpr::class.java).any { it.nameAsString == "clearCallingIdentity" }
                    val handlers = st.catchClauses.map { block(it.body, State(identity, opened.guards)) }
                    val end = merge(listOf(body) + handlers)
                    st.finallyBlock.map { f ->
                        val after = block(f, if (end.dead) State(identity, opened.guards) else end)
                        if (end.dead) after.copy(dead = true) else after
                    }.orElse(end)
                }
                is SynchronizedStmt -> block(st.body, s)
                is WhileStmt -> { val b = expression(st.condition, s); merge(listOf(b, statement(st.body, b))) }
                is DoStmt -> expression(st.condition, statement(st.body, s))
                is ForStmt -> {
                    val b = st.initialization.fold(s) { a, e -> expression(e, a) }.let { a -> st.compare.map { expression(it, a) }.orElse(a) }
                    merge(listOf(b, statement(st.body, b)))
                }
                is ForEachStmt -> {
                    val b = expression(st.iterable, s)
                    merge(listOf(b, statement(st.body, b)))
                }
                is SwitchStmt -> {
                    val b = expression(st.selector, s)
                    var falling = b.copy(dead = true)
                    val ends = mutableListOf(b)
                    for (e in st.entries) {
                        falling = e.statements.fold(merge(listOf(b, falling))) { a, x -> statement(x, a) }
                        ends += falling
                    }
                    merge(ends)
                }
                is LabeledStmt -> statement(st.statement, s)
                is AssertStmt, is EmptyStmt, is BreakStmt, is ContinueStmt, is LocalClassDeclarationStmt -> s
                else -> { unclear += Problem("a ${st.javaClass.simpleName} is not followed", Ref(file.path, line(st))); s }
            }
        }

        /** Walks an expression in the order it runs. */
        private fun expression(e: Expression, s: State, gateCounts: Boolean = true): State = when (e) {
            is MethodCallExpr -> call(e, s, gateCounts)
            is LambdaExpr -> s
            is VariableDeclarationExpr -> e.variables.fold(s) { a, v ->
                v.initializer.map { init ->
                    val before = effects.size
                    val after = expression(init, a)
                    locals[v.nameAsString] = Local(init, a.cleared)
                    if (effects.size == before) harmless += v.nameAsString else harmless -= v.nameAsString
                    after
                }.orElse(a)
            }
            is AssignExpr -> {
                val after = expression(e.value, s)
                val target = e.target
                if (target is NameExpr && target.nameAsString !in fields) { locals[target.nameAsString] = Local(e.value, s.cleared); after }
                else expression(target, after)
            }
            is ObjectCreationExpr -> {
                val after = e.arguments.fold(s) { a, x -> expression(x, a) }
                e.anonymousClassBody.ifPresent { body -> body.filterIsInstance<MethodDeclaration>().forEach { m -> m.body.ifPresent { later(it, after) } } }
                after
            }
            is NameExpr -> { if (e.nameAsString in fields && e.nameAsString !in locals) effect(line(e), "uses ${e.nameAsString}", s); s }
            is FieldAccessExpr -> if (e.scope is ThisExpr) { if (e.nameAsString in fields) effect(line(e), "uses ${e.nameAsString}", s); s } else expression(e.scope, s)
            is BinaryExpr -> {
                val left = expression(e.left, s)
                val known = condition(e.left, s.cleared)
                // The right side of && runs only when the left is true, of || only when it is false.
                val extra = when (e.operator) { BinaryExpr.Operator.AND -> known.whenTrue; BinaryExpr.Operator.OR -> known.whenFalse; else -> emptySet() }
                val right = expression(e.right, left.copy(guards = left.guards + extra))
                right.copy(guards = if (extra.isEmpty()) right.guards else left.guards)
            }
            is ConditionalExpr -> {
                val known = condition(e.condition, s.cleared)
                val b = expression(e.condition, s)
                merge(listOf(expression(e.thenExpr, b.copy(guards = b.guards + known.whenTrue)), expression(e.elseExpr, b.copy(guards = b.guards + known.whenFalse))))
            }
            is SwitchExpr -> { unclear += Problem("a switch expression is not followed", Ref(file.path, line(e))); s }
            else -> e.childNodes.filterIsInstance<Expression>().fold(s) { a, x -> expression(x, a) }
        }

        private fun effect(line: Int, what: String, s: State) {
            effects.putIfAbsent(line to s.guards, Effect(line, what, s.guards))
        }

        /** Code handed to another thread, or to withCleanCallingIdentity: the caller's identity is gone when it runs. */
        private fun later(body: BlockStmt, s: State) {
            val outer = background
            background = true
            returns.addLast(mutableListOf())
            block(body, s.copy(cleared = true))
            returns.removeLast()
            background = outer
        }

        private fun ownMethod(c: MethodCallExpr): MethodDeclaration? {
            val scope = c.scope.orElse(null)
            if (scope != null && scope !is ThisExpr) return null
            return owners.firstNotNullOfOrNull { o -> o.getMethodsByName(c.nameAsString).firstOrNull { it.parameters.size == c.arguments.size && it.body.isPresent } }
        }

        private fun call(c: MethodCallExpr, s: State, gateCounts: Boolean = true): State {
            step()
            val name = c.nameAsString
            val scope = c.scope.orElse(null)
            if (name == "clearCallingIdentity") return s.copy(cleared = true)
            if (name == "restoreCallingIdentity") return s.copy(cleared = false)
            val isCheck = name in ENFORCES || name in CHECKS || name.endsWith("_enforcePermission")
            val start = if (scope is MethodCallExpr && !isCheck) expression(scope, s) else s
            val args = c.arguments.filter { it !is LambdaExpr }.fold(start) { a, x -> if (isCheck) a else expression(x, a) }
            val lambdas = c.arguments.filterIsInstance<LambdaExpr>()
            fun runLater(state: State) = lambdas.forEach { l ->
                val b = l.body
                if (b is BlockStmt) later(b, state) else if (b is ExpressionStmt) later(BlockStmt().addStatement(b.clone()), state)
            }
            when {
                name.endsWith("_enforcePermission") -> {
                    val p = annotated(entry) ?: run { unclear += Problem("$name() is called but the method carries no @EnforcePermission this reader can read", Ref(file.path, line(c))); return args }
                    return args.copy(guards = args.guards + identity(p, c, args.cleared, name))
                }
                name in ENFORCES -> {
                    val p = c.arguments.firstOrNull()?.let { permission(it) }
                    if (p == null) { unclear += Problem("the permission in $name(${c.arguments.firstOrNull() ?: ""}) is not known from this file", Ref(file.path, line(c))); return args }
                    return args.copy(guards = args.guards + identity(setOf(p), c, args.cleared, name))
                }
                name in CHECKS || name in PLAIN -> return args
                name in gates && gateCounts -> return args.copy(guards = args.guards + Guard.Confirmed(name))
                name == "withCleanCallingIdentity" -> { runLater(args); return args }
            }
            val own = ownMethod(c)
            if (own != null && name !in gates) {
                val key = name + "/" + own.parameters.size
                if (key in active || active.size > 8) { unclear += Problem("$name() calls itself and is not followed", Ref(file.path, line(c))); return args }
                active.addLast(key)
                own.parameters.forEach { harmless += it.nameAsString }
                returns.addLast(mutableListOf())
                val end = block(own.body.get(), args)
                val out = returns.removeLast().map { it.copy(dead = false) } + end
                active.removeLast()
                runLater(args)
                return merge(out)
            }
            val root = generateSequence(scope as Expression?) { (it as? MethodCallExpr)?.scope?.orElse(null) ?: (it as? FieldAccessExpr)?.scope }.lastOrNull()
            val quiet = root != null && (root.toString() in QUIET || (root is NameExpr && root.nameAsString in harmless) || root is LiteralExpr || name in QUIET_CALLS)
            if (!quiet) effect(line(c), "calls ${c.scope.map { "$it." }.orElse("")}$name()", args)
            runLater(args)
            return args
        }

        private fun annotated(m: MethodDeclaration): Set<String>? {
            val a = m.annotations.firstOrNull { it.nameAsString.substringAfterLast('.') in setOf("EnforcePermission", "RequiresPermission") } ?: return null
            return when (a) {
                is SingleMemberAnnotationExpr -> permission(a.memberValue)?.let { setOf(it) }
                is NormalAnnotationExpr -> a.pairs.firstOrNull { it.nameAsString == "anyOf" || it.nameAsString == "value" }?.let { p ->
                    val v = p.value
                    (if (v is ArrayInitializerExpr) v.values.map { permission(it) } else listOf(permission(v))).takeIf { null !in it }?.filterNotNull()?.toSet()
                }
                else -> null
            }
        }

        /** What a check that throws is worth, given whose identity it looks at. */
        private fun identity(permissions: Set<String>, c: MethodCallExpr, cleared: Boolean, name: String): Set<Guard> {
            val guard = setOf<Guard>(Guard.Permission(permissions))
            if (!cleared) return guard
            // A pid and uid read before the identity was cleared still name the real caller.
            if (name == "enforcePermission" && c.arguments.drop(1).take(2).all { a -> a is NameExpr && locals[a.nameAsString]?.let { !it.cleared && "getCalling" in it.value.toString() } == true }) return guard
            val label = permissions.joinToString(" or ")
            if (name == "enforceCallingPermission") {
                notes += Note(Fault.NEVER_PASSES, label, line(c), name)
                return setOf(Guard.Nobody)
            }
            notes += Note(if (background) Fault.ON_ANOTHER_THREAD else Fault.AFTER_CLEAR, label, line(c), name)
            return emptySet()
        }

        private fun condition(e: Expression, cleared: Boolean, depth: Int = 0): Known {
            step()
            val nothing = Known(emptySet(), emptySet())
            if (depth > 12) return nothing
            return when (e) {
                is EnclosedExpr -> condition(e.inner, cleared, depth + 1)
                is UnaryExpr -> if (e.operator == UnaryExpr.Operator.LOGICAL_COMPLEMENT) condition(e.expression, cleared, depth + 1).let { Known(it.whenFalse, it.whenTrue) } else nothing
                is NameExpr -> locals[e.nameAsString]?.let { condition(it.value, it.cleared, depth + 1) } ?: nothing
                is MethodCallExpr -> {
                    if (e.nameAsString in gates) return Known(setOf(Guard.Confirmed(e.nameAsString)), emptySet())
                    val only = ownMethod(e)?.body?.get()?.statements?.singleOrNull() as? ReturnStmt
                    only?.expression?.orElse(null)?.let { condition(it, cleared, depth + 1) } ?: nothing
                }
                is BinaryExpr -> {
                    val l by lazy { condition(e.left, cleared, depth + 1) }
                    val r by lazy { condition(e.right, cleared, depth + 1) }
                    when (e.operator) {
                        BinaryExpr.Operator.AND -> Known(l.whenTrue + r.whenTrue, l.whenFalse intersect r.whenFalse)
                        BinaryExpr.Operator.OR -> Known(l.whenTrue intersect r.whenTrue, l.whenFalse + r.whenFalse)
                        BinaryExpr.Operator.EQUALS -> comparison(e, cleared)
                        BinaryExpr.Operator.NOT_EQUALS -> comparison(e, cleared).let { Known(it.whenFalse, it.whenTrue) }
                        else -> nothing
                    }
                }
                else -> nothing
            }
        }

        private fun resolve(e: Expression, cleared: Boolean): Pair<Expression, Boolean> =
            (e as? NameExpr)?.let { locals[it.nameAsString] }?.let { it.value to it.cleared } ?: (e to cleared)

        private fun comparison(e: BinaryExpr, now: Boolean): Known {
            val nothing = Known(emptySet(), emptySet())
            val (left, right) = listOf(e.left, e.right).map { resolve(it, now) }
            val (check, other) = when {
                left.first is MethodCallExpr -> left to right.first
                right.first is MethodCallExpr -> right to left.first
                else -> return nothing
            }
            val c = check.first as MethodCallExpr
            val cleared = check.second
            val constant = other.toString().substringAfterLast('.')
            if (c.nameAsString in CHECKS) {
                val p = c.arguments.firstOrNull()?.let { permission(it) }
                if (p == null) { unclear += Problem("the permission in ${c.nameAsString}(${c.arguments.firstOrNull() ?: ""}) is not known from this file", Ref(file.path, line(c))); return nothing }
                val guard: Set<Guard> = if (!cleared) setOf(Guard.Permission(setOf(p))) else if (c.nameAsString == "checkCallingPermission") {
                    notes += Note(Fault.NEVER_PASSES, p, line(c), c.nameAsString); setOf(Guard.Nobody)
                } else { notes += Note(if (background) Fault.ON_ANOTHER_THREAD else Fault.AFTER_CLEAR, p, line(c), c.nameAsString); emptySet() }
                return when (constant) { "PERMISSION_GRANTED", "0" -> Known(guard, emptySet()); "PERMISSION_DENIED" -> Known(emptySet(), guard); else -> nothing }
            }
            if (c.nameAsString == "getCallingUid") {
                if (!constant.endsWith("_UID")) return nothing
                if (cleared) { notes += Note(Fault.AFTER_CLEAR, "the caller's uid", line(c), c.nameAsString); return nothing }
                return Known(setOf(Guard.Uid(constant)), emptySet())
            }
            return nothing
        }
    }

    companion object {
        private val ENFORCES = setOf("enforceCallingOrSelfPermission", "enforceCallingPermission", "enforcePermission")
        private val CHECKS = setOf("checkCallingOrSelfPermission", "checkCallingPermission")
        /** Calls that read who is calling and nothing else. */
        private val PLAIN = setOf("getCallingUid", "getCallingPid", "getCallingUserHandle", "getCallingUserId", "getUserId", "getAppId")
        private val QUIET = setOf("Log", "Slog", "Objects", "Preconditions", "TextUtils", "Math", "String", "Integer", "Long", "Trace", "UserHandle", "Binder", "super")
        private val QUIET_CALLS = setOf("getSystemService", "getPackageManager", "getContentResolver", "getMainLooper")

        /** The Java parser is recursive, so very deep nesting is refused before it starts. */
        private fun depthGuard(file: SourceFile) {
            var depth = 0
            for (ch in blankComments(file.text).replace(Regex(""""(?:[^"\\\n]|\\.)*""""), "")) {
                if (ch in "([{") depth++ else if (ch in ")]}") depth--
                if (depth > 100) throw UnreadableInput("${file.path} is nested too deeply to read")
            }
        }
    }
}
