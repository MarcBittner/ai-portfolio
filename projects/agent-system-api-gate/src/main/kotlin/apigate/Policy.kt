package apigate

/** Type enforcement: a reader for the .te statements that decide who may use a service, and an evaluator. */
class TeRule(
    val kind: String,
    val sources: NameSet,
    val targets: NameSet,
    val classes: NameSet,
    val perms: NameSet,
    val ref: Ref,
    val fromBase: Boolean,
)

/** A set as written in policy: names minus names, or the complement of a set, or everything. */
data class NameSet(val plus: Set<String>, val minus: Set<String>, val all: Boolean = false, val complement: Boolean = false) {
    val names get() = plus + minus
}

data class Problem(val text: String, val ref: Ref)

class Policy(files: List<SourceFile>, private val basePaths: Set<String>, private val userdebug: Boolean) {
    val typeAttributes = linkedMapOf<String, MutableSet<String>>()
    val attributes = mutableSetOf<String>()
    val rules = mutableListOf<TeRule>()
    val permissive = mutableMapOf<String, Ref>()
    val errors = mutableListOf<Problem>()
    val unread = mutableListOf<Problem>()
    private val typeRefs = mutableMapOf<String, Ref>()
    private val pendingAttributes = mutableListOf<Triple<String, String, Ref>>()
    private val baseTypes = mutableSetOf<String>()
    private val expansions = HashMap<NameSet, Set<String>>()

    init {
        files.forEach { TeReader(it).readAll() }
        for ((type, attr, ref) in pendingAttributes) {
            if (type !in typeAttributes) errors += Problem("unknown type $type", ref)
            else if (attr !in attributes) errors += Problem("unknown attribute $attr", ref)
            else typeAttributes.getValue(type) += attr
        }
        for (r in rules) for (n in r.sources.names + (r.targets.names - "self")) {
            if (n !in typeAttributes && n !in attributes) errors += Problem("unknown type $n", r.ref)
        }
        for ((t, ref) in permissive) if (t !in typeAttributes) errors += Problem("unknown type $t", ref)
    }

    fun declared(type: String) = type in typeAttributes
    fun has(type: String, attr: String) = typeAttributes[type]?.contains(attr) == true
    fun typeRef(type: String) = typeRefs[type]

    fun types(set: NameSet): Set<String> = expansions.getOrPut(set) {
        fun expand(names: Set<String>) = names.flatMapTo(HashSet()) { n ->
            if (n in attributes) typeAttributes.filterValues { n in it }.keys else listOf(n)
        }
        val positive = if (set.all) typeAttributes.keys else expand(set.plus)
        val wanted = positive - expand(set.minus)
        if (set.complement) typeAttributes.keys - wanted else wanted
    }

    private fun permsHit(set: NameSet, perm: String): Boolean {
        val hit = (set.all || perm in set.plus) && perm !in set.minus
        return if (set.complement) !hit else hit
    }

    /** Two permission sets overlap. For a class not listed here a permission nobody named stands for the rest. */
    private fun samePermission(a: NameSet, b: NameSet, cls: String) =
        (CLASS_PERMS[cls] ?: (a.names + b.names + "any other")).any { permsHit(a, it) && permsHit(b, it) }

    private fun covers(r: TeRule, source: String, target: String): Boolean {
        if (source !in types(r.sources)) return false
        val named = r.targets.copy(plus = r.targets.plus - "self")
        return (source == target && "self" in r.targets.plus) || target in types(named)
    }

    /** The rule that lets source use perm on target, or null. */
    fun allowing(source: String, target: String, cls: String, perm: String): TeRule? =
        rules.firstOrNull { it.kind == "allow" && permsHit(it.classes, cls) && permsHit(it.perms, perm) && covers(it, source, target) }

    fun neverallowViolations(): List<Triple<TeRule, TeRule, String>> {
        val out = mutableListOf<Triple<TeRule, TeRule, String>>()
        val allows = rules.filter { it.kind == "allow" }
        for (n in rules.filter { it.kind == "neverallow" }) {
            val forbiddenSources = types(n.sources)
            val forbiddenTargets = types(n.targets.copy(plus = n.targets.plus - "self"))
            val self = "self" in n.targets.plus
            if (Thread.interrupted()) throw UnreadableInput("The policy takes too long to check")
            for (a in allows) {
                if (a.classes.plus.none { c -> permsHit(n.classes, c) && samePermission(a.perms, n.perms, c) }) continue
                val sources = types(a.sources).intersect(forbiddenSources)
                if (sources.isEmpty()) continue
                val targets = types(a.targets.copy(plus = a.targets.plus - "self"))
                val allowSelf = "self" in a.targets.plus
                val pair = sources.firstNotNullOfOrNull { s ->
                    val reach = if (allowSelf) targets + s else targets
                    reach.firstOrNull { it in forbiddenTargets || (self && it == s) }?.let { s to it }
                }
                if (pair != null) out += Triple(n, a, "${pair.first} on ${pair.second}")
            }
        }
        return out
    }

    private data class Token(val text: String, val line: Int)

    private inner class TeReader(private val file: SourceFile) {
        private val tokens = tokenize()
        private var i = 0
        private val base = file.path in basePaths

        private fun tokenize(): List<Token> {
            val out = mutableListOf<Token>()
            file.text.lineSequence().forEachIndexed { n, raw ->
                val line = raw.substringBefore('#')
                Regex("""[\w.$-]*\w|[{}();:,~*`'-]|\S""").findAll(line).forEach {
                    // "-name" is two tokens: the sign and the name.
                    val t = it.value
                    if (t.length > 1 && t[0] == '-') { out += Token("-", n + 1); out += Token(t.substring(1), n + 1) } else out += Token(t, n + 1)
                }
            }
            return out
        }

        private fun peek() = tokens.getOrNull(i)?.text
        private fun next() = tokens.getOrNull(i++) ?: throw UnreadableInput("${file.path}: the file ends in the middle of a statement")
        private fun here() = Ref(file.path, tokens.getOrElse(i) { tokens.lastOrNull() ?: Token("", 1) }.line)
        private fun expect(t: String) {
            val got = next()
            if (got.text != t) throw UnreadableInput("${file.path}:${got.line}: expected \"$t\" but found \"${got.text}\"")
        }

        fun readAll() {
            while (i < tokens.size) statement()
        }

        private fun statement() {
            val ref = here()
            val word = next().text
            when {
                word == ";" -> {}
                peek() == "(" -> macro(word, ref)
                word == "type" -> {
                    val name = name()
                    if (name in typeAttributes && !(base || name in baseTypes)) errors += Problem("type $name is declared twice", ref)
                    declare(name, ref)
                    if (peek() == "alias") { next(); set() }
                    while (peek() == ",") { next(); pendingAttributes += Triple(name, name(), ref) }
                    expect(";")
                }
                word == "attribute" -> { attributes += name(); expect(";") }
                word == "typeattribute" -> {
                    val name = name()
                    do { pendingAttributes += Triple(name, name(), ref) } while (peek() == "," && next().text == ",")
                    expect(";")
                }
                word == "permissive" -> { permissive[name()] = ref; expect(";") }
                word == "allow" || word == "neverallow" -> {
                    val s = set(); val t = set(); expect(":"); val c = set(); val p = expandPerms(set()); expect(";")
                    if (word == "allow" && listOf(s, t).any { it.all || it.complement }) errors += Problem("* and ~ may not stand for types in an allow rule", ref)
                    rules += TeRule(word, s, t, c, p, ref, base)
                }
                word in IGNORED -> { while (next().text != ";") Unit }
                else -> {
                    unread += Problem("\"$word\" is not a statement this reader knows", ref)
                    while (i < tokens.size && next().text != ";") Unit
                }
            }
        }

        private fun name(): String {
            val t = next()
            if (!t.text.matches(Regex("""[\w.$-]+"""))) throw UnreadableInput("${file.path}:${t.line}: expected a name but found \"${t.text}\"")
            return t.text
        }

        private fun declare(name: String, ref: Ref) {
            typeAttributes.getOrPut(name) { mutableSetOf() }
            if (base) baseTypes += name
            typeRefs[name] = ref
        }

        private fun set(): NameSet {
            when (peek()) {
                "*" -> { next(); return NameSet(emptySet(), emptySet(), all = true) }
                "~" -> { next(); return set().copy(complement = true) }
                "{" -> {}
                else -> return NameSet(setOf(name()), emptySet())
            }
            next()
            val plus = mutableSetOf<String>(); val minus = mutableSetOf<String>(); var all = false
            while (peek() != "}") {
                when (peek()) {
                    "-" -> { next(); minus += name() }
                    "*" -> { next(); all = true }
                    "{" -> {
                        val inner = set()
                        if (inner.minus.isNotEmpty() || inner.complement) unread += Problem("a nested set with a minus sign", here())
                        plus += inner.plus
                    }
                    else -> plus += name()
                }
            }
            next()
            return NameSet(plus, minus, all)
        }

        private fun expandPerms(p: NameSet) = p.copy(plus = p.plus.flatMapTo(mutableSetOf()) { PERM_MACROS[it] ?: listOf(it) })

        private fun macro(name: String, ref: Ref) {
            val conditional = when (name) {
                "userdebug_or_eng" -> userdebug
                "full_treble_only", "compatible_property_only" -> true
                "not_full_treble", "recovery_only", "eng" -> false
                else -> null
            }
            if (conditional != null) {
                expect("("); expect("`")
                if (conditional) {
                    while (peek() != "'") { if (peek() == null) next(); statement() }
                    next()
                } else {
                    var depth = 1
                    while (depth > 0) when (next().text) { "`" -> depth++; "'" -> depth-- }
                }
                expect(")")
                return
            }
            expect("(")
            val args = mutableListOf<NameSet>()
            while (peek() != ")") { args += set(); if (peek() == ",") next() }
            next()
            fun one(vararg names: String) = NameSet(names.toSet(), emptySet())
            fun rule(kind: String, s: NameSet, t: NameSet, c: String, vararg p: String) {
                rules += TeRule(kind, s, t, one(c), one(*p), ref, base)
            }
            val a = args.getOrNull(0); val b = args.getOrNull(1)
            when {
                name == "app_domain" && a != null -> a.plus.forEach { pendingAttributes += Triple(it, "appdomain", ref) }
                name == "binder_use" && a != null -> rule("allow", a, one("servicemanager"), "binder", "call", "transfer")
                name == "binder_call" && a != null && b != null -> {
                    rule("allow", a, b, "binder", "call", "transfer")
                    rule("allow", b, a, "binder", "transfer")
                }
                name == "add_service" && a != null && b != null -> {
                    rule("allow", a, b, "service_manager", "add", "find")
                    rule("neverallow", NameSet(setOf("domain"), a.plus), b, "service_manager", "add")
                }
                else -> unread += Problem("the macro $name() is not one this reader knows, so the rules inside it are not counted", ref)
            }
        }
    }

    private companion object {
        /** Statements that change no answer given here: they audit, label files or name transitions. */
        val IGNORED = setOf("dontaudit", "auditallow", "type_transition", "type_change", "allowxperm", "neverallowxperm", "dontauditxperm",
            "auditallowxperm", "role", "expandattribute", "typebounds")
        val CLASS_PERMS = mapOf("binder" to setOf("impersonate", "call", "set_context_mgr", "transfer"), "service_manager" to setOf("add", "find", "list"))
        val PERM_MACROS = mapOf("r_file_perms" to listOf("getattr", "open", "read", "ioctl", "lock", "map", "watch", "watch_reads"),
            "rw_file_perms" to listOf("getattr", "open", "read", "ioctl", "lock", "map", "watch", "watch_reads", "append", "write"),
            "r_dir_perms" to listOf("open", "getattr", "read", "search", "ioctl", "lock", "watch", "watch_reads"))
    }
}

/** service_contexts: the label a Binder service name gets when it is registered. */
class ServiceContexts(files: List<SourceFile>) {
    val entries = linkedMapOf<String, Pair<String, Ref>>()
    val unread = mutableListOf<Problem>()

    init {
        for (f in files) f.text.lineSequence().forEachIndexed { n, raw ->
            val parts = raw.substringBefore('#').trim().split(Regex("\\s+"))
            if (parts[0].isEmpty()) return@forEachIndexed
            val type = parts.getOrNull(1)?.split(':')?.getOrNull(2)
            val ref = Ref(f.path, n + 1)
            when {
                type == null || parts.size != 2 -> unread += Problem("\"${raw.trim().take(60)}\" is not a service_contexts line", ref)
                parts[0] in entries -> unread += Problem("the service ${parts[0]} is labelled twice", ref)
                else -> entries[parts[0]] = type to ref
            }
        }
    }

    fun label(service: String): Pair<String, Ref> = entries[service] ?: entries["*"] ?: ("default_android_service" to Ref("", 0))
}

data class AppIdentity(val packageName: String, val platformSigned: Boolean, val privileged: Boolean, val systemUid: Boolean)

/** seapp_contexts: the domain an app process runs in. Order of precedence as in the header of the AOSP file. */
class SeappContexts(files: List<SourceFile>) {
    private class Entry(val keys: Map<String, String>, val ref: Ref)
    private val entries = mutableListOf<Entry>()
    val unread = mutableListOf<Problem>()

    init {
        for (f in files) f.text.lineSequence().forEachIndexed { n, raw ->
            val line = raw.substringBefore('#').trim()
            if (line.isEmpty() || line.startsWith("neverallow")) return@forEachIndexed
            val pairs = line.split(Regex("\\s+")).map { it.split('=', limit = 2) }
            val ref = Ref(f.path, n + 1)
            if (pairs.any { it.size != 2 }) { unread += Problem("\"${line.take(60)}\" is not a seapp_contexts line", ref); return@forEachIndexed }
            val keys = pairs.associate { it[0] to it[1] }
            val odd = keys.keys - KNOWN
            if (odd.isNotEmpty()) { unread += Problem("the selector ${odd.joinToString()} is not one this reader knows", ref); return@forEachIndexed }
            entries += Entry(keys, ref)
        }
    }

    private fun prefixed(pattern: String, value: String) =
        if (pattern.endsWith("*")) value.startsWith(pattern.dropLast(1), true) else pattern.equals(value, true)

    /** An exact string beats a prefix, a longer prefix beats a shorter one, anything beats nothing. */
    private fun rank(s: String?) = when { s == null -> -1; s.endsWith("*") -> s.length; else -> 10_000 }

    fun domain(app: AppIdentity): Pair<String, Ref>? = entries.filter { e ->
        val k = e.keys
        (k["user"]?.let { prefixed(it, if (app.systemUid) "system" else "_app") } ?: true) &&
            (k["seinfo"]?.let { it == (if (app.platformSigned) "platform" else "default") } ?: true) &&
            (k["name"]?.let { prefixed(it, app.packageName) } ?: true) &&
            (k["isPrivApp"]?.let { it.toBoolean() == app.privileged } ?: true) &&
            k["isSystemServer"] != "true" && k["isIsolatedComputeApp"] != "true" && k["isSdkSandboxNext"] != "true" && "domain" in k
    }.sortedWith(
        compareByDescending<Entry> { rank(it.keys["user"]) }
            .thenByDescending { if ("seinfo" in it.keys) 1 else 0 }
            .thenByDescending { rank(it.keys["name"]) }
            .thenByDescending { if ("isPrivApp" in it.keys) 1 else 0 }
            .thenByDescending { it.keys["minTargetSdkVersion"]?.toIntOrNull() ?: 0 },
    ).firstOrNull()?.let { it.keys.getValue("domain") to it.ref }

    private companion object {
        val KNOWN = setOf("user", "seinfo", "name", "isPrivApp", "isSystemServer", "domain", "type", "level", "levelFrom", "minTargetSdkVersion",
            "isEphemeralApp", "isIsolatedComputeApp", "isSdkSandboxNext", "fromRunAs")
    }
}
