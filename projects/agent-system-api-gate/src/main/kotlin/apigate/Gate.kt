package apigate

data class ContractLine(val method: String, val permission: String?, val callers: Set<String>, val confirm: String?, val ref: Ref)

class Contract(file: SourceFile?) {
    var service: String? = null
        private set
    val methods = linkedMapOf<String, ContractLine>()

    init {
        file?.text?.lineSequence()?.forEachIndexed { n, raw ->
            val parts = raw.substringBefore('#').trim().split(Regex("\\s+"))
            val ref = Ref(file.path, n + 1)
            fun bad(why: String): Nothing = throw UnreadableInput("${file.path}:${n + 1}: $why")
            when (parts[0]) {
                "" -> {}
                "service" -> service = parts.getOrNull(1) ?: bad("\"service\" needs the Binder name")
                "method" -> {
                    val name = parts.getOrNull(1)?.takeIf { '=' !in it } ?: bad("\"method\" needs a method name")
                    val keys = parts.drop(2).associate { p -> p.split('=', limit = 2).let { if (it.size == 2) it[0] to it[1] else bad("\"$p\" is not key=value") } }
                    (keys.keys - setOf("permission", "callers", "confirm")).firstOrNull()?.let { bad("\"$it\" is not one of permission, callers, confirm") }
                    val callers = keys["callers"]?.split(',')?.filter { it.isNotEmpty() }?.toSet() ?: bad("callers= is missing")
                    methods[name] = ContractLine(name, keys["permission"], callers - "none", keys["confirm"], ref)
                }
                else -> bad("a line starts with service, method or #")
            }
        }
    }

    companion object {
        fun isContract(f: SourceFile) = f.name.endsWith("contract.txt") || f.name.endsWith(".contract")
    }
}

const val ANY = "any"
const val SHELL = "shell"

/** Everything read from one change, for one build type. */
class Change(val files: List<SourceFile>, val userdebug: Boolean) {
    val contract = Contract(files.firstOrNull { Contract.isContract(it) })
    val te = files.filter { it.name.endsWith(".te") }
    val policy = Policy(Base.policy + te, Base.policy.map { it.path }.toSet(), userdebug)
    val contexts = ServiceContexts(files.filter { it.name == "service_contexts" } + Base.serviceContexts)
    val seapp = SeappContexts(files.filter { it.name == "seapp_contexts" } + Base.seappContexts)
    val packages = Packages(files, Base.permissions)
    val aidl = files.filter { it.name.endsWith(".aidl") }.mapNotNull { readAidl(it) }
    private val gates = contract.methods.values.mapNotNull { it.confirm }.toSet()
    private val java = files.filter { it.name.endsWith(".java") }.map { ServiceCode(it, gates) }

    /** The interface and the class that implements it. */
    val implementation = aidl.firstNotNullOfOrNull { a -> java.firstNotNullOfOrNull { j -> j.stub(a.name)?.let { Triple(a, j, it) } } }
    val api: AidlInterface? = implementation?.first ?: aidl.firstOrNull()
    val code: Map<String, MethodCode> = implementation?.let { (a, j, stub) -> a.methods.mapNotNull { m -> j.method(stub, m.name)?.let { m.name to it } }.toMap() } ?: emptyMap()
    val publish = java.flatMap { it.published }.firstOrNull()
    val service = contract.service ?: publish?.first ?: ""
    val hasJava = java.isNotEmpty()
}

object Base {
    private fun load(name: String) = SourceFile("platform base/$name", Base::class.java.getResource("/base/$name")!!.readText())
    val policy = listOf(load("policy.te"))
    val serviceContexts = listOf(load("service_contexts"))
    val seappContexts = listOf(load("seapp_contexts"))
    val permissions = listOf(load("permissions.txt"))
    val all = policy + serviceContexts + seappContexts + permissions
}

fun plural(n: Int, one: String, many: String = one + "s") = "$n ${if (n == 1) one else many}"

private fun short(permission: String) = permission.substringAfterLast('.')
private fun join(items: Collection<String>) = items.toList().let { if (it.size < 2) it.joinToString() else it.dropLast(1).joinToString() + " and " + it.last() }

class Gate(val change: Change) {
    private val policy = change.policy
    private val packages = change.packages
    private val findings = mutableListOf<Finding>()
    private val label = change.contexts.label(change.service)
    private val methods = change.api?.methods ?: emptyList()

    private class Who(val id: String, val label: String, val detail: String, val domain: String?, val domainRef: Ref?, val app: App?)

    private val shellApp = packages.apps.firstOrNull { it.packageName == "com.android.shell" }
    private val callers: List<Who> = listOf(Who(ANY, "Any installed app", "from a store or a download, domain untrusted_app", "untrusted_app", null, null)) +
        packages.apps.filter { it != shellApp }.map { a ->
            val d = change.seapp.domain(a.identity)
            val key = if (a.platformSigned) "platform key" else "its own key"
            Who(a.packageName, a.module.name, "${if (a.privileged) "priv-app" else "app"} on /${a.partition}, $key, domain ${d?.first ?: "unknown"}", d?.first, d?.second, a)
        } + Who(SHELL, "adb shell", "a computer on USB, domain shell", "shell", null, shellApp)

    private fun holds(w: Who, permission: String): Pair<Boolean, String> = when {
        w.id == ANY -> packages.strangerHolds(permission)
        w.app != null -> packages.holds(w.app, permission)
        permission in packages.permissions -> false to "the Shell app's manifest is not in this change, so it holds nothing new"
        else -> true to "no manifest in this change declares it, so an app installed over adb can declare the name itself"
    }

    private fun passes(w: Who, guards: Set<Guard>) = guards.all { g ->
        when (g) {
            is Guard.Permission -> g.anyOf.any { holds(w, it).first }
            is Guard.Uid -> (g.name == "SYSTEM_UID" && w.app?.systemUid == true) || (g.name == "SHELL_UID" && w.id == SHELL)
            Guard.Nobody -> false
            is Guard.Confirmed -> true
        }
    }

    private fun javaStep(w: Who, m: AidlMethod, mayCall: Boolean): Step {
        val code = change.code[m.name] ?: return Step("Java check", false, "No implementation was found in the Java files.", m.ref)
        fun why(guards: Set<Guard>): String {
            val relevant = guards.filter { it !is Guard.Confirmed }
            if (relevant.isEmpty()) {
                val note = code.notes.firstOrNull()
                return if (note == null) "No check runs before the work starts." else noteText(note)
            }
            val failing = relevant.filter { !passes(w, setOf(it)) }
            return (failing.ifEmpty { relevant }).joinToString(" ") { g ->
                when (g) {
                    is Guard.Permission -> {
                        val p = if (failing.isEmpty()) g.anyOf.first { holds(w, it).first } else g.anyOf.first()
                        "${if (failing.isEmpty()) "Holds" else "Does not hold"} ${short(p)}: ${holds(w, p).second}."
                    }
                    is Guard.Uid -> if (failing.isEmpty()) "Its uid is ${g.name}." else "Only ${g.name} passes."
                    Guard.Nobody -> noteText(code.notes.first { it.fault == Fault.NEVER_PASSES })
                    is Guard.Confirmed -> ""
                }
            }
        }
        if (mayCall) {
            // An allowed caller has to get through to a normal return, not only to the first line of work.
            val open = code.exits.firstOrNull { passes(w, it) }
            val guards = open ?: code.exits.firstOrNull() ?: setOf(Guard.Nobody)
            return Step("Java check", open != null, why(guards), at(code, guards))
        }
        val open = code.effects.firstOrNull { passes(w, it.guards) }
        val shown = open ?: code.effects.first()
        return Step("Java check", open != null, why(shown.guards), if (open != null && open.guards.all { it is Guard.Confirmed }) Ref(code.ref.path, code.notes.firstOrNull()?.line ?: open.line) else at(code, shown.guards))
    }

    private fun at(code: MethodCode, guards: Set<Guard>): Ref {
        val named = guards.filterIsInstance<Guard.Permission>().flatMap { it.anyOf }.map { short(it) }
        val lines = code.node.toString()
        val hit = change.files.first { it.path == code.ref.path }.text.lines().withIndex()
            .drop(code.ref.line - 1).take(lines.count { it == '\n' } + 20)
            .firstOrNull { (_, l) -> named.any { it in l } && ("nforce" in l || "check" in l) }
        return Ref(code.ref.path, hit?.let { it.index + 1 } ?: code.ref.line)
    }

    private fun noteText(n: Note) = when (n.fault) {
        Fault.AFTER_CLEAR -> "${n.call}() on line ${n.line} runs after clearCallingIdentity(), so it checks system_server and lets everyone through."
        Fault.ON_ANOTHER_THREAD -> "${n.call}() on line ${n.line} runs in code handed on with a cleared identity, so it checks system_server and lets everyone through."
        Fault.RESULT_UNUSED -> "${n.call}() on line ${n.line} only returns an answer, and nothing looks at it."
        Fault.NEVER_PASSES -> "${n.call}() on line ${n.line} runs after the identity was cleared, where it refuses every caller."
    }

    private fun cell(w: Who, m: AidlMethod): Cell {
        val line = change.contract.methods[m.name]
        val expected = if (change.contract.methods.isEmpty()) null else line != null && w.id in line.callers
        val steps = mutableListOf<Step>()
        val permissive = w.domain != null && w.domain in policy.permissive
        if (w.domain == null || !policy.declared(w.domain)) {
            steps += Step("SELinux: find the service", false, "The domain ${w.domain ?: "of this app"} is not declared in the policy.", w.domainRef)
        } else {
            val find = policy.allowing(w.domain, label.first, "service_manager", "find")
            steps += Step("SELinux: find the service", find != null || permissive, when {
                find != null -> "A rule lets ${w.domain} find ${label.first}${viaAttribute(find)}."
                permissive -> "No rule allows it, but ${w.domain} is permissive, so the denial is only logged."
                else -> "No rule lets ${w.domain} find ${label.first}. servicemanager answers null and logs an avc denial."
            }, find?.ref ?: policy.typeRef(label.first))
            val talk = policy.allowing(w.domain, "servicemanager", "binder", "call")
            val call = policy.allowing(w.domain, "system_server", "binder", "call")
            steps += Step("SELinux: call system_server", (talk != null && call != null) || permissive, when {
                talk != null && call != null -> "${w.domain} may make Binder calls to servicemanager and system_server."
                permissive -> "No rule allows it, but ${w.domain} is permissive."
                else -> "No rule lets ${w.domain} make Binder calls to ${if (talk == null) "servicemanager" else "system_server"}."
            }, call?.ref ?: w.domainRef)
        }
        steps += javaStep(w, m, expected == true)
        return Cell(m.name, w.id, expected, steps.all { it.ok }, steps)
    }

    private fun viaAttribute(r: TeRule): String {
        val via = r.targets.plus.firstOrNull { it in policy.attributes && policy.has(label.first, it) }
        return if (via != null) ", because the label carries $via" else ""
    }

    fun report(): Report {
        buildFindings()
        bootFindings()
        val cells = methods.flatMap { m -> callers.map { cell(it, m) } }
        callFindings(cells)
        codeFindings(cells)
        labelFinding()
        unread()
        val sorted = findings.sortedWith(compareBy<Finding> { it.stage.ordinal }.thenByDescending { it.blocking })
        val buildOk = sorted.none { it.stage == Stage.BUILD }
        val bootOk = sorted.none { it.stage == Stage.BOOT }
        val holds = methods.associate { m -> m.name to sorted.filter { it.blocking && m.name in it.methods }.map { it.id } }
        val blocking = sorted.count { it.blocking }
        val open = sorted.size - blocking
        val silent = sorted.count { it.blocking && it.stage == Stage.NEVER }
        val verdict = when {
            methods.isEmpty() -> "Nothing to judge yet"
            !buildOk -> "Hold: the image does not build"
            !bootOk -> "Hold: the phone does not finish booting"
            blocking > 0 -> "Hold: it boots, but the access is wrong"
            change.contract.methods.isEmpty() -> "No contract to judge against"
            sorted.any { it.stage == Stage.NOT_READ } -> "Not decided: part of the change was not read"
            open > 0 -> "Can go in, with ${plural(open, "open point")}"
            else -> "Can go in"
        }
        val headline = when {
            methods.isEmpty() -> "Add an AIDL interface and the Java class that implements it."
            sorted.isEmpty() -> "Every caller reaches what the contract gives it and nothing else, on a ${build()} build."
            else -> sentence(cells, silent)
        }
        return Report(verdict, headline, buildOk, bootOk, change.service, methods.map { it.name }, holds,
            callers.map { Caller(it.id, it.label, it.detail) }, cells, sorted)
    }

    private fun build() = if (change.userdebug) "userdebug" else "user"

    private fun sentence(cells: List<Cell>, silent: Int): String {
        val open = cells.filter { it.expected == false && it.reaches }
        val shut = cells.filter { it.expected == true && !it.reaches }
        val out = mutableListOf<String>()
        if (open.isNotEmpty()) {
            val worst = open.firstOrNull { it.caller == ANY } ?: open.first()
            out += "${callers.first { it.id == worst.caller }.label} can call ${join(open.filter { it.caller == worst.caller }.map { it.method + "()" })}."
        }
        if (shut.isNotEmpty()) {
            val first = shut.first()
            val lost = shut.filter { it.caller == first.caller }.map { it.method + "()" }
            val given = cells.count { it.caller == first.caller && it.expected == true }
            val who = callers.first { it.id == first.caller }.label
            out += if (lost.size == given && given > 1) "$who is locked out of all $given methods the contract gives it." else "$who cannot call ${join(lost)}, which the contract gives it."
        }
        if (silent > 0) out += "${plural(silent, "fault")} here would never show up on a bench phone."
        return out.ifEmpty { listOf("See what is left below.") }.joinToString(" ")
    }

    private fun add(id: String, stage: Stage, title: String, why: String, action: String, refs: List<Ref?>, methods: List<String> = emptyList(), blocking: Boolean = true) {
        if (findings.none { it.id == id }) findings += Finding(id, stage, blocking, title, why, action, refs.filterNotNull().filter { it.line > 0 }.distinct(), methods)
    }

    private fun buildFindings() {
        for (e in policy.errors) add("policy:${e.text}", Stage.BUILD, "The SELinux policy does not compile: ${e.text}",
            "checkpolicy stops at a name that is unknown or declared twice.", "Declare the type once, or correct its name.", listOf(e.ref))
        for ((n, a, pair) in policy.neverallowViolations()) add("neverallow:${n.ref.path}:${n.ref.line}:${a.ref.path}:${a.ref.line}", Stage.BUILD,
            "An allow rule breaks a neverallow ($pair)", "The policy build checks each neverallow against the allow rules, and the image is not made.",
            "Narrow the allow rule. Do not loosen the neverallow: the platform's own are tested again in CTS.", listOf(a.ref, n.ref))
        if (!change.userdebug) for ((t, ref) in policy.permissive) add("permissive:$t", Stage.BUILD, "$t is permissive in a user build",
            "A permissive domain is refused when a user image is built. On userdebug it hides every denial.", "Take the permissive line out and allow what the domain needs.", listOf(ref))
        val (type, ref) = label
        if (change.service.isNotEmpty() && type != "default_android_service") {
            if (!policy.declared(type)) add("label:$type", Stage.BUILD, "service_contexts names $type, which no .te file declares",
                "The build checks each label in service_contexts against the policy.", "Declare the type with service_manager_type.", listOf(ref))
            else if (!policy.has(type, "service_manager_type")) add("label:$type", Stage.BUILD, "$type is not a service_manager_type",
                "The build refuses a service label without that attribute.", "Add service_manager_type to the type.", listOf(ref, policy.typeRef(type)))
        }
        if (change.hasJava) for (m in methods) if (m.name !in change.code) add("missing:${m.name}", Stage.BUILD, "${m.name}() is in the AIDL file but not in the Java class",
            "The stub's method is abstract, so the class does not compile.", "Add the method, or take it out of the interface.", listOf(m.ref), listOf(m.name))
    }

    private fun bootFindings() {
        if (change.service.isNotEmpty()) {
            val (type, ref) = label
            val published = change.publish
            if (published?.first != null && change.contract.service != null && published.first != change.contract.service) {
                add("name", Stage.CALL, "The service registers as \"${published.first}\", the contract says \"${change.contract.service}\"",
                    "Callers ask servicemanager for the name in the contract and get null.", "Use one name in the Java class, service_contexts and the contract.", listOf(published.third), methods.map { it.name })
            }
            if (type == "default_android_service" || (policy.declared(type) && policy.allowing("system_server", type, "service_manager", "add") == null)) {
                add("register", Stage.BOOT, "system_server may not register \"${change.service}\"",
                    if (type == "default_android_service") "service_contexts has no line for it, so it gets default_android_service, which nobody may add. publishBinderService() throws while system_server starts."
                    else "No rule lets system_server add $type. publishBinderService() throws while system_server starts.",
                    "Label the service in service_contexts and give its type system_server_service.", listOf(published?.third, ref), methods.map { it.name })
            }
        }
        for (app in packages.apps) {
            val missing = app.requests.keys.filter { packages.needsAllowlist(app, it) && packages.allowlisted(app, it) == null }
            if (missing.isEmpty() || !packages.enforced) continue
            val list = packages.allowlists.firstOrNull { it.packageName == app.packageName && missing.all { p -> p in it.granted } }
            val why = when {
                list == null -> "The app is in priv-app on /${app.partition} and no allowlist names these permissions for it."
                list.module == null -> "An allowlist exists, but no prebuilt_etc module installs it."
                !list.installed -> "An allowlist exists, but ${list.module.name} is neither in PRODUCT_PACKAGES nor required by a module that is."
                !list.readFromEtc -> "An allowlist exists, but ${list.module.name} does not install it into etc/permissions."
                else -> "The allowlist is installed on /${list.partition}, but the app is on /${app.partition}. Only a list on the app's own partition counts."
            }
            add("allowlist:${app.packageName}", Stage.BOOT, "${app.module.name}: ${plural(missing.size, "privileged permission")} without an allowlist that counts",
                "$why With ro.control_privapp_permissions=enforce the package manager throws at the end of boot, and the phone starts over and over.",
                when {
                    list?.module != null && list.partition != app.partition -> "Install the list on /${app.partition}."
                    else -> "Name ${join(missing.map { short(it) })} in an allowlist that is installed on /${app.partition}."
                },
                listOf(list?.module?.ref ?: list?.ref, app.module.ref) + missing.map { app.requests[it] },
                methods.map { it.name }.filter { m -> change.contract.methods[m]?.let { app.packageName in it.callers && it.permission in missing } == true })
        }
        val setting = packages.enforceSetting
        if (setting != null && !packages.enforced) add("enforce-off", Stage.NEVER, "The privileged allowlist is not enforced (\"${setting.first}\")",
            "The phone boots, and each privileged app gets every privileged permission it asks for, listed or not. That holds for the manufacturer's apps too.",
            "Set ro.control_privapp_permissions=enforce and complete the allowlists.", listOf(setting.second))
    }

    /** Callers the contract wants in, but a layer keeps out. */
    private fun callFindings(cells: List<Cell>) {
        for (w in callers) {
            val shut = cells.filter { it.caller == w.id && it.expected == true && !it.reaches }
            val find = shut.filter { !it.steps[0].ok }
            if (find.isNotEmpty() && w.domain != null) {
                val loose = Policy(Base.policy + change.te, Base.policy.map { it.path }.toSet(), true)
                val debugRule = if (change.userdebug) null else loose.allowing(w.domain, label.first, "service_manager", "find")
                add("find:${w.id}", Stage.CALL, "${w.label} cannot find the service on a ${build()} build",
                    if (debugRule != null) "The rule that lets ${w.domain} find ${label.first} sits inside userdebug_or_eng(). It works on every engineer's phone and is missing from the build that ships."
                    else find.first().steps[0].text,
                    if (debugRule != null) "Move the rule out of userdebug_or_eng()." else "Allow ${w.domain} to find ${label.first}.",
                    listOf(debugRule?.ref ?: find.first().steps[0].ref, w.domainRef), find.map { it.method })
            }
            val call = shut.filter { it.steps.size > 2 && !it.steps[1].ok }
            if (call.isNotEmpty()) add("binder:${w.id}", Stage.CALL, "${w.label} may not make the Binder call", call.first().steps[1].text, "Use app_domain(${w.domain}).", listOf(w.domainRef), call.map { it.method })
            for (c in shut.filter { !it.steps.last().ok }) {
                val code = change.code[c.method] ?: continue
                if (code.notes.any { it.fault == Fault.NEVER_PASSES }) continue
                val permission = code.exits.firstOrNull()?.filterIsInstance<Guard.Permission>()?.flatMap { it.anyOf }?.firstOrNull()
                if (permission != null && findings.any { it.id == "allowlist:${w.id}" && w.app != null && packages.needsAllowlist(w.app, permission) && packages.allowlisted(w.app, permission) == null }) continue
                add("denied:${w.id}:${permission ?: c.method}", Stage.CALL, "${w.label} is refused by the Java check", c.steps.last().text,
                    "Give ${w.label} ${permission?.let { short(it) } ?: "what the check asks for"}, or take it out of the contract.", listOf(c.steps.last().ref),
                    shut.filter { s -> change.code[s.method]?.exits?.firstOrNull() == code.exits.firstOrNull() }.map { it.method })
            }
        }
    }

    private fun codeFindings(cells: List<Cell>) {
        for (m in methods) {
            val code = change.code[m.name] ?: continue
            val line = change.contract.methods[m.name]
            val open = cells.filter { it.method == m.name && it.expected == false && it.reaches }.map { c -> callers.first { it.id == c.caller }.label }
            val who = if (open.isEmpty()) "SELinux alone keeps others out today." else "${join(open)} can call it, and the work is done with the rights of system_server."
            val dead = code.notes.firstOrNull { it.fault == Fault.NEVER_PASSES }
            val skipped = code.notes.firstOrNull { it.fault != Fault.NEVER_PASSES }
            val bare = code.effects.firstOrNull { e -> e.guards.none { it !is Guard.Confirmed } }
            val wanted = line?.permission
            if (dead != null) add("check:${m.name}", Stage.CALL, "${m.name}() refuses every caller", noteText(dead), "Make the check before clearCallingIdentity().", listOf(Ref(code.ref.path, dead.line)), listOf(m.name))
            else if (bare != null && (line == null || ANY !in line.callers)) {
                val title = when (skipped?.fault) {
                    Fault.AFTER_CLEAR, Fault.ON_ANOTHER_THREAD -> "${m.name}() checks the wrong caller"
                    Fault.RESULT_UNUSED -> "${m.name}() asks for a permission and ignores the answer"
                    else -> if (code.exits.any { it.isNotEmpty() }) "${m.name}() starts work before its check" else "${m.name}() has no check of its own"
                }
                val reason = when {
                    skipped != null -> noteText(skipped)
                    m.permission != null -> "The AIDL file says @EnforcePermission, but the Java method never calls ${m.name}_enforcePermission(), and the stub does not do it alone."
                    else -> "Line ${bare.line} ${bare.what} with no check before it."
                }
                add("check:${m.name}", Stage.NEVER, title, "$reason $who", "Check ${wanted?.let { short(it) } ?: "a permission"} first, while the thread still carries the caller's identity.",
                    listOf(Ref(code.ref.path, skipped?.line ?: bare.line)), listOf(m.name), blocking = open.isNotEmpty() || change.contract.methods.isEmpty())
            } else if (wanted != null && code.effects.any { e -> e.guards.none { it is Guard.Permission && it.anyOf == setOf(wanted) } }) {
                add("permission:${m.name}", Stage.NEVER, "${m.name}() does not enforce ${short(wanted)}",
                    "The contract names that permission, the code checks ${code.effects.flatMap { it.guards }.filterIsInstance<Guard.Permission>().flatMap { it.anyOf }.distinct().joinToString { short(it) }.ifEmpty { "something else" }}. ${if (open.isEmpty()) "" else "${join(open)} can call it."}".trim(),
                    "Make the code and the contract name the same permission.", listOf(at(code, code.effects.first().guards), line.ref), listOf(m.name), blocking = open.isNotEmpty())
            } else if (open.isNotEmpty()) {
                val c = cells.first { it.method == m.name && it.expected == false && it.reaches }
                add("open:${m.name}", Stage.NEVER, "${m.name}() is open to ${join(open)}", "${c.steps.last().text} The contract does not list ${if (open.size == 1) "it" else "them"}.",
                    "Raise the permission's level, take the permission away from the caller, or add the caller to the contract.",
                    listOf(c.steps.last().ref, wanted?.let { packages.permissions[it]?.ref }, line?.ref), listOf(m.name))
            }
            val gate = line?.confirm
            if (gate != null && code.effects.any { e -> e.guards.none { it == Guard.Confirmed(gate) } }) {
                val e = code.effects.first { x -> x.guards.none { it == Guard.Confirmed(gate) } }
                add("confirm:${m.name}", Stage.NEVER, "${m.name}() acts without asking the person",
                    "The contract asks for $gate() first, and line ${e.line} ${e.what} without it. Text the agent reads on the screen could steer it into this call.",
                    "Call $gate() before the work starts.", listOf(Ref(code.ref.path, e.line), line.ref), listOf(m.name))
            }
            if (code.identityLeak != null) add("restore:${m.name}", Stage.NEVER, "${m.name}() clears the identity and does not restore it in a finally block",
                "After an exception the rest of the call goes on as system_server.", "Restore the token in finally.", listOf(Ref(code.ref.path, code.identityLeak)), listOf(m.name), blocking = false)
            if (change.contract.methods.isNotEmpty() && line == null) add("contract:${m.name}", Stage.NEVER, "${m.name}() is not in the contract",
                "Nobody has said who may call it, so it is judged as closed to everyone.", "Add a line for it, or take it out of the interface.", listOf(m.ref), listOf(m.name))
        }
        for ((name, l) in change.contract.methods) {
            if (methods.isNotEmpty() && methods.none { it.name == name }) add("contract:$name", Stage.CALL, "The contract lists $name(), which is not in the AIDL file", "A caller that expects it does not compile.", "Add the method or drop the line.", listOf(l.ref))
            val unknown = l.callers.filter { c -> callers.none { it.id == c } }
            if (unknown.isNotEmpty()) add("caller:${unknown.first()}", Stage.CALL, "${unknown.first()} is in the contract but not on the phone", "No installed module in this change builds it.", "Add its Android.bp and manifest, or drop it from the contract.", listOf(l.ref), change.contract.methods.values.filter { unknown.first() in it.callers }.map { it.method })
        }
    }

    /** The label is a second lock. If the contract gives strangers nothing, it should not be open to them. */
    private fun labelFinding() {
        if (change.contract.methods.isEmpty() || change.contract.methods.values.any { ANY in it.callers }) return
        val rule = policy.allowing("untrusted_app", label.first, "service_manager", "find") ?: return
        val through = listOf("app_api_service", "ephemeral_app_api_service").filter { policy.has(label.first, it) }
        add("wide-label", Stage.NEVER, "Any installed app can find the service",
            "${if (through.isEmpty()) "A rule names untrusted_app." else "${label.first} carries ${join(through)}, which opens it to every app."} The Java checks are then the only lock, and one mistake there opens the phone.",
            if (through.isEmpty()) "Take untrusted_app out of the rule." else "Take ${join(through)} off the type.", listOf(policy.typeRef(label.first), rule.ref), blocking = false)
    }

    private fun unread() {
        val problems = policy.unread + change.contexts.unread + change.seapp.unread + packages.unread + change.code.values.flatMap { it.unclear }
        for (p in problems.take(40)) add("unread:${p.ref.path}:${p.ref.line}:${p.text}", Stage.NOT_READ, "Not read: ${p.text}", "The result leaves this line out.", "Judge this line by hand.", listOf(p.ref), blocking = false)
        fun gap(id: String, text: String) = add("unread:$id", Stage.NOT_READ, text, "Without it the result has a gap.", "Add the file.", emptyList(), blocking = false)
        if (methods.isNotEmpty()) {
            if (!change.hasJava) gap("java", "No Java file implements the interface")
            else if (change.implementation == null) gap("stub", "No class in the Java files extends ${change.api!!.name}.Stub")
            if (change.hasJava && change.publish == null) gap("publish", "No publishBinderService() call was found")
            if (change.hasJava && change.publish != null && change.publish.first == null && change.contract.service == null) gap("service", "The service name ${change.publish.second} is not known from this file")
            if (packages.enforceSetting == null) gap("prop", "ro.control_privapp_permissions is not in the change, so \"enforce\" is assumed")
        }
        for (e in packages.errors) add("package:${e.text}", Stage.BUILD, e.text, "", "", listOf(e.ref))
    }
}

/** Reads and judges a change. Throws UnreadableInput with a sentence for the reader when a file cannot be parsed. */
fun check(files: List<SourceFile>, userdebug: Boolean): Report = Gate(Change(files, userdebug)).report()

object Sample {
    val files: List<SourceFile> = Sample::class.java.getResource("/sample-index.txt")!!.readText().lines().filter { it.isNotBlank() }
        .map { SourceFile(it, Sample::class.java.getResource("/sample/$it")!!.readText()) }
}
