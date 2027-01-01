package apigate

import org.xml.sax.Attributes
import org.xml.sax.InputSource
import org.xml.sax.Locator
import org.xml.sax.SAXException
import org.xml.sax.helpers.DefaultHandler
import java.io.StringReader
import javax.xml.parsers.SAXParserFactory

class XmlNode(val name: String, val attrs: Map<String, String>, val line: Int, val parent: XmlNode?) {
    val children = mutableListOf<XmlNode>()
    fun walk(): List<XmlNode> = listOf(this) + children.flatMap { it.walk() }
}

fun parseXml(file: SourceFile): XmlNode {
    val factory = SAXParserFactory.newInstance()
    // No document types: an entity could read a file of this server or grow without end.
    factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true)
    var root: XmlNode? = null
    var current: XmlNode? = null
    var depth = 0
    lateinit var where: Locator
    val handler = object : DefaultHandler() {
        override fun setDocumentLocator(l: Locator) { where = l }
        override fun startElement(u: String, l: String, q: String, a: Attributes) {
            if (++depth > 60) throw SAXException("the elements are nested too deeply")
            val node = XmlNode(q, (0 until a.length).associate { a.getQName(it) to a.getValue(it) }, where.lineNumber, current)
            current?.children?.add(node)
            if (root == null) root = node
            current = node
        }
        override fun endElement(u: String, l: String, q: String) { depth--; current = current?.parent }
    }
    try {
        factory.newSAXParser().parse(InputSource(StringReader(file.text.trimStart('\uFEFF'))), handler)
    } catch (e: SAXException) {
        throw UnreadableInput("${file.path} is not valid XML: ${e.message?.take(160)}")
    }
    return root ?: throw UnreadableInput("${file.path} holds no XML")
}

/** Android.bp: module types with properties. Variables and "+" are not evaluated. */
class BpModule(val type: String, val props: Map<String, Any>, val ref: Ref, val dir: String) {
    val name get() = props["name"] as? String ?: ""
    fun flag(key: String) = props[key] == true
    fun string(key: String) = props[key] as? String
    @Suppress("UNCHECKED_CAST")
    fun list(key: String) = (props[key] as? List<Any>)?.filterIsInstance<String>() ?: emptyList()

    val partition get() = when {
        flag("system_ext_specific") -> "system_ext"
        flag("product_specific") -> "product"
        flag("soc_specific") || flag("vendor") || flag("proprietary") || flag("device_specific") -> "vendor"
        else -> "system"
    }
}

class BpReader(private val file: SourceFile) {
    private val code = blankComments(file.text)
    private val tokens = Regex(""""(?:[^"\\\n]|\\.)*"|\w+|[{}\[\]():,=+]|\S""").findAll(code).toList()
    private var i = 0
    val unread = mutableListOf<Problem>()

    private fun peek() = tokens.getOrNull(i)?.value
    private fun line() = code.substring(0, tokens.getOrElse(i) { tokens.last() }.range.first).count { it == '\n' } + 1
    private fun next() = tokens.getOrNull(i++)?.value ?: throw UnreadableInput("${file.path}: the file ends in the middle of a module")
    private fun expect(t: String) {
        val l = line(); val got = next()
        if (got != t) throw UnreadableInput("${file.path}:$l: expected \"$t\" but found \"$got\"")
    }

    fun modules(): List<BpModule> {
        val out = mutableListOf<BpModule>()
        while (i < tokens.size) {
            val ref = Ref(file.path, line())
            val type = next()
            if (peek() == "{") out += BpModule(type, map(), ref, file.dir)
            else {
                unread += Problem("Blueprint variables are not followed (\"$type\")", ref)
                while (i < tokens.size && !(tokens[i].value.matches(Regex("\\w+")) && tokens.getOrNull(i + 1)?.value == "{")) i++
            }
        }
        out.filter { "defaults" in it.props }.forEach { unread += Problem("module ${it.name} takes defaults, which are not followed", it.ref) }
        return out
    }

    private fun map(): Map<String, Any> {
        expect("{")
        val out = linkedMapOf<String, Any>()
        while (peek() != "}") {
            val key = next(); expect(":")
            out[key] = value()
            if (peek() == ",") next()
        }
        next()
        return out
    }

    private fun value(): Any {
        val at = line()
        val v: Any = when (val t = peek()) {
            "{" -> map()
            "[" -> {
                next()
                val items = mutableListOf<Any>()
                while (peek() != "]") { items += value(); if (peek() == ",") next() }
                next(); items
            }
            else -> { next(); when { t == "true" -> true; t == "false" -> false; t!!.startsWith("\"") -> t.trim('"'); else -> t } }
        }
        if (peek() == "+") {
            unread += Problem("a value joined with + is not evaluated", Ref(file.path, at))
            next(); value()
        }
        return v
    }
}

/** Replaces comments by spaces, so that line numbers and offsets stay right. Strings are left alone. */
fun blankComments(text: String): String =
    Regex(""""(?:[^"\\\n]|\\.)*"|//[^\n]*|/\*[\s\S]*?\*/""").replace(text) { m ->
        if (m.value.startsWith("\"")) m.value.replace("$", "\u0001") else m.value.replace(Regex("[^\n]"), " ")
    }.replace("\u0001", "$")

data class PermissionDeclaration(val name: String, val level: String, val declaredBy: String, val ref: Ref?) {
    private val parts = level.split('|').map { it.trim() }
    val base = parts.first()
    val privileged = "privileged" in parts || "system" in parts || base == "signatureOrSystem"
    val signature = base == "signature" || base == "signatureOrSystem"
    val preinstalled = "preinstalled" in parts
    val notModelled = (parts.drop(1) - setOf("privileged", "system", "preinstalled", "instant", "runtime")) +
        (if (base in setOf("normal", "dangerous", "signature", "signatureOrSystem")) emptyList() else listOf(base))
}

class App(
    val packageName: String,
    val module: BpModule,
    val requests: Map<String, Ref>,
    val systemUid: Boolean,
) {
    val platformSigned = module.string("certificate") == "platform"
    val privileged = module.flag("privileged")
    val partition = module.partition
    val identity = AppIdentity(packageName, platformSigned, privileged, systemUid)
}

class Allowlist(val packageName: String, val partition: String, val installed: Boolean, val readFromEtc: Boolean,
                val granted: Map<String, Ref>, val denied: Set<String>, val ref: Ref, val module: BpModule?)

/** Apps, permissions and allowlists of the change, as the package manager would find them on the device. */
class Packages(files: List<SourceFile>, platformPermissions: List<SourceFile>) {
    val unread = mutableListOf<Problem>()
    val errors = mutableListOf<Problem>()
    val permissions = linkedMapOf<String, PermissionDeclaration>()
    val apps = mutableListOf<App>()
    val allowlists = mutableListOf<Allowlist>()
    val enforceSetting: Pair<String, Ref>?
    val modules: List<BpModule>
    private val installed: Set<String>?

    init {
        for (f in platformPermissions) f.text.lineSequence().map { it.trim() }.filter { it.isNotEmpty() && it[0] != '#' }.forEach {
            val (name, level) = it.split(' ')
            permissions[name] = PermissionDeclaration(name, level, "android", null)
        }
        modules = files.filter { it.name == "Android.bp" }.flatMap { f -> BpReader(f).let { r -> r.modules().also { unread += r.unread } } }
        val make = files.filter { it.name.endsWith(".mk") }
        installed = if (make.isEmpty()) null else installedModules(make)
        enforceSetting = files.filter { it.name.endsWith(".prop") || it.name.endsWith(".mk") }.firstNotNullOfOrNull { f ->
            f.text.lines().withIndex().firstNotNullOfOrNull { (n, l) ->
                Regex("""ro\.control_privapp_permissions\s*\??=\s*(\w*)""").find(l.substringBefore('#'))?.let { it.groupValues[1] to Ref(f.path, n + 1) }
            }
        }
        val xml = files.filter { it.name.endsWith(".xml") }.map { it to parseXml(it) }
        val manifests = xml.filter { it.second.name == "manifest" }
        for ((f, root) in manifests) readPermissions(f, root)
        for ((f, root) in manifests) if (root.attrs["package"] != "android") readApp(f, root)
        for ((f, root) in xml.filter { it.second.name == "permissions" || it.second.name == "config" }) readAllowlist(f, root)
        for ((f, root) in xml) if (root.name !in setOf("manifest", "permissions", "config")) {
            unread += Problem("<${root.name}> is not a manifest or a permission list", Ref(f.path, root.line))
        }
    }

    private fun installedModules(make: List<SourceFile>): Set<String> {
        val named = make.flatMap { f ->
            val joined = f.text.replace(Regex("#[^\n]*"), "").replace(Regex("\\\\\r?\n"), " ")
            Regex("""PRODUCT_PACKAGES\s*[+:]?=([^\n]*)""").findAll(joined).flatMap { it.groupValues[1].trim().split(Regex("\\s+")) }.toList()
        }
        val out = named.toMutableSet()
        val queue = ArrayDeque(named)
        while (queue.isNotEmpty()) {
            val m = queue.removeFirst()
            modules.filter { it.name == m }.flatMap { it.list("required") }.filter { out.add(it) }.forEach { queue += it }
        }
        return out
    }

    private fun isInstalled(m: BpModule) = installed == null || m.name in installed

    private fun readPermissions(f: SourceFile, root: XmlNode) {
        val pkg = root.attrs["package"] ?: ""
        for (p in root.children.filter { it.name == "permission" }) {
            val name = p.attrs["android:name"] ?: continue
            val d = PermissionDeclaration(name, p.attrs["android:protectionLevel"] ?: "normal", pkg, Ref(f.path, p.line))
            permissions[name] = d
            if (d.notModelled.isNotEmpty()) unread += Problem("the protection ${d.notModelled.joinToString("|")} on $name is not evaluated", d.ref!!)
        }
    }

    private fun readApp(f: SourceFile, root: XmlNode) {
        val pkg = root.attrs["package"]
        val ref = Ref(f.path, root.line)
        if (pkg == null) { unread += Problem("the manifest names no package", ref); return }
        val module = modules.firstOrNull {
            it.type.startsWith("android_app") && joinPath(it.dir, it.string("manifest") ?: "AndroidManifest.xml") == f.path
        }
        if (module == null) { unread += Problem("no android_app module builds $pkg, so its signing key and partition are not known", ref); return }
        if (!isInstalled(module)) { unread += Problem("module ${module.name} is not in PRODUCT_PACKAGES, so $pkg is not on the phone", module.ref); return }
        val requests = root.children.filter { it.name.startsWith("uses-permission") }
            .mapNotNull { n -> n.attrs["android:name"]?.let { it to Ref(f.path, n.line) } }.toMap()
        apps += App(pkg, module, requests, root.attrs["android:sharedUserId"] == "android.uid.system")
    }

    private fun readAllowlist(f: SourceFile, root: XmlNode) {
        val module = modules.firstOrNull { it.type.startsWith("prebuilt_") && it.string("src")?.let { s -> joinPath(it.dir, s) } == f.path }
        for (n in root.walk().filter { it.name == "privapp-permissions" }) {
            val pkg = n.attrs["package"] ?: continue
            val folder = module?.let { it.string("sub_dir") ?: it.string("relative_install_path") }
            allowlists += Allowlist(
                pkg, module?.partition ?: "", module != null && isInstalled(module),
                folder != null && (folder == "permissions" || folder == "sysconfig"),
                n.children.filter { it.name == "permission" }.mapNotNull { c -> c.attrs["name"]?.let { it to Ref(f.path, c.line) } }.toMap(),
                n.children.filter { it.name == "deny-permission" }.mapNotNull { it.attrs["name"] }.toSet(),
                Ref(f.path, n.line), module,
            )
        }
    }

    private fun joinPath(dir: String, name: String) = if (dir.isEmpty()) name else "$dir/$name"

    val enforced get() = enforceSetting == null || enforceSetting.first.equals("enforce", true)

    /** The allowlist counts for a privileged app and a privileged permission that the platform itself declares. */
    fun needsAllowlist(app: App, permission: String) =
        app.privileged && permissions[permission]?.let { it.privileged && it.declaredBy == "android" } == true

    /** true when granted by the list, false when denied by it, null when the list does not name the permission. */
    fun allowlisted(app: App, permission: String): Boolean? {
        val lists = allowlists.filter { it.packageName == app.packageName && it.installed && it.readFromEtc && it.partition == app.partition }
        return when {
            lists.any { permission in it.denied } -> false
            lists.any { permission in it.granted } -> true
            else -> null
        }
    }

    /** Whether the app holds the permission, and why. */
    fun holds(app: App, permission: String): Pair<Boolean, String> {
        if (app.systemUid) return true to "runs as the system user, which passes permission checks"
        if (permission !in app.requests) return false to "does not ask for it in its manifest"
        val d = permissions[permission] ?: return false to "asks for it, but no manifest in this change declares it"
        if (needsAllowlist(app, permission)) when (allowlisted(app, permission)) {
            false -> return false to "the allowlist denies it"
            null -> if (enforced) return false to "no allowlist on /${app.partition} names it"
            true -> {}
        }
        val declarer = apps.firstOrNull { it.packageName == d.declaredBy }
        val sameKey = if (d.declaredBy == "android") app.platformSigned
        else declarer != null && declarer.module.string("certificate") == app.module.string("certificate")
        return when {
            d.base == "normal" -> true to "the level is normal, so asking is enough"
            d.base == "dangerous" -> true to "the level is dangerous, so one tap on Allow is enough"
            d.signature && sameKey -> true to "signed with the same key as the package that declares it"
            d.privileged && app.privileged -> true to "a privileged app on /${app.partition}"
            d.preinstalled -> true to "the level has preinstalled and the app ships with the phone"
            else -> false to "the level is ${d.level} and the app has neither the key nor the place for it"
        }
    }

    /** What an app from a store or a download can get. */
    fun strangerHolds(permission: String): Pair<Boolean, String> {
        val d = permissions[permission]
            ?: return true to "no manifest in this change declares it, so an installed app can declare the name itself"
        return when (d.base) {
            "normal" -> true to "the level is normal, so asking is enough"
            "dangerous" -> true to "the level is dangerous, so one tap on Allow is enough"
            else -> false to "the level is ${d.level}"
        }
    }
}
