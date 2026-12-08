package orch

import java.security.MessageDigest

class Audit {
    private val entries = mutableListOf<AuditEntry>()

    @Synchronized
    fun add(what: String): AuditEntry {
        val prev = entries.lastOrNull()?.hash ?: "genesis"
        val n = entries.size + 1
        val e = AuditEntry(n, what, prev, sha("$n|$what|$prev"))
        entries += e
        return e
    }

    @Synchronized
    fun all() = entries.toList()

    @Synchronized
    fun intact(): Boolean {
        var prev = "genesis"
        for (e in entries) {
            if (e.prev != prev || e.hash != sha("${e.n}|${e.what}|$prev")) return false
            prev = e.hash
        }
        return true
    }

    private fun sha(s: String) = MessageDigest.getInstance("SHA-256").digest(s.toByteArray()).joinToString("") { "%02x".format(it) }.take(16)
}
