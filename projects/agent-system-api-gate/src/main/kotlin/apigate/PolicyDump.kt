package apigate

import java.io.File

/**
 * Prints what the reader makes of each .te file in a folder, for tools/compare_with_checkpolicy.py:
 * "refused", or one line per source, target, class and permission that is allowed.
 */
object PolicyDump {
    @JvmStatic fun main(args: Array<String>) {
        val (folder, build) = args
        for (f in File(folder).listFiles { f -> f.name.endsWith(".te") }!!.sorted()) {
            val p = Policy(Base.policy + SourceFile(f.name, f.readText()), Base.policy.map { it.path }.toSet(), build == "userdebug")
            val out = if (p.unread.isNotEmpty()) "unread" else if (p.errors.isNotEmpty() || p.neverallowViolations().isNotEmpty()) "refused" else {
                val types = p.typeAttributes.keys.sorted()
                types.flatMap { s -> types.flatMap { t ->
                    listOf("binder" to listOf("call", "transfer"), "service_manager" to listOf("add", "find", "list")).flatMap { (c, perms) ->
                        perms.filter { p.allowing(s, t, c, it) != null }.map { "$s $t $c $it" }
                    }
                } }.joinToString("\n")
            }
            File(folder, f.name + ".$build.ours").writeText(out)
        }
    }
}
