package apigate

import kotlin.test.*

class PolicyTest {
    private fun policy(te: String, debug: Boolean = false) = Policy(Base.policy + SourceFile("x.te", te), Base.policy.map { it.path }.toSet(), debug)
    private val label = "type s_service, service_manager_type, system_server_service;\n"

    @Test fun `the base policy is sound on its own`() {
        val p = policy("")
        assertEquals(emptyList(), p.errors); assertEquals(emptyList(), p.unread); assertEquals(0, p.neverallowViolations().size)
    }

    @Test fun `attributes, minus signs and complements`() {
        val p = policy(label + "allow { appdomain -untrusted_app } s_service:service_manager find;")
        assertNotNull(p.allowing("priv_app", "s_service", "service_manager", "find"))
        assertNull(p.allowing("untrusted_app", "s_service", "service_manager", "find"))
        assertNull(p.allowing("priv_app", "s_service", "service_manager", "add"))
        val q = policy(label + "allow priv_app s_service:service_manager ~{ add };")
        assertNotNull(q.allowing("priv_app", "s_service", "service_manager", "find"))
        assertNull(q.allowing("priv_app", "s_service", "service_manager", "add"))
    }

    @Test fun `an app that adds a service breaks a neverallow`() {
        val v = policy(label + "allow untrusted_app s_service:service_manager { add find };").neverallowViolations()
        assertEquals(setOf("untrusted_app on s_service"), v.map { it.third }.toSet())
        assertEquals(0, policy(label + "allow untrusted_app s_service:service_manager find;").neverallowViolations().size)
    }

    @Test fun `everything but add does not break a neverallow on add`() {
        assertEquals(0, policy(label + "allow untrusted_app s_service:service_manager ~add;").neverallowViolations().size)
        assertTrue(policy(label + "allow untrusted_app s_service:service_manager ~find;").neverallowViolations().isNotEmpty())
        assertTrue(policy(label + "allow untrusted_app s_service:service_manager *;").neverallowViolations().isNotEmpty())
    }

    @Test fun `add_service brings its own neverallow`() {
        assertEquals(0, policy("type d, domain;\ntype t_service, service_manager_type;\nadd_service(d, t_service)").neverallowViolations().size)
        assertEquals(1, policy("type d, domain;\ntype e, domain;\ntype t_service, service_manager_type;\nadd_service(d, t_service)\nallow e t_service:service_manager add;").neverallowViolations().size)
    }

    @Test fun `self means the same type, not any pair`() {
        assertEquals(0, policy("type d, domain;\ntype e, domain;\nneverallow d self:binder call;\nallow d e:binder call;").neverallowViolations().size)
        assertEquals(1, policy("type d, domain;\nneverallow d self:binder call;\nallow d domain:binder call;").neverallowViolations().size)
    }

    @Test fun `unknown and doubled names stop the build`() {
        assertEquals(listOf("unknown type ghost"), policy("allow ghost system_server:binder call;").errors.map { it.text })
        assertEquals(listOf("type d is declared twice"), policy("type d, domain;\ntype d, domain;").errors.map { it.text })
    }

    @Test fun `everything and everything but are refused as types of an allow rule`() {
        assertEquals(1, policy("allow ~{ shell } system_server:binder call;").errors.size)
        assertEquals(1, policy("allow shell *:binder call;").errors.size)
        assertEquals(0, policy("neverallow ~{ domain } *:binder call;").errors.size)
    }

    @Test fun `debug only rules`() {
        val te = label + "userdebug_or_eng(`allow untrusted_app s_service:service_manager find;')"
        assertNull(policy(te).allowing("untrusted_app", "s_service", "service_manager", "find"))
        assertNotNull(policy(te, debug = true).allowing("untrusted_app", "s_service", "service_manager", "find"))
    }

    @Test fun `domains follow the order of precedence`() {
        val s = SeappContexts(listOf(SourceFile("seapp_contexts", "user=_app isPrivApp=true name=com.a domain=mine\nuser=_app seinfo=platform name=com.b.* domain=theirs")) + Base.seappContexts)
        fun of(name: String, platform: Boolean, priv: Boolean, system: Boolean = false) = s.domain(AppIdentity(name, platform, priv, system))?.first
        assertEquals("untrusted_app", of("com.x", false, false))
        assertEquals("priv_app", of("com.x", false, true))
        assertEquals("platform_app", of("com.x", true, true)) // seinfo is compared before isPrivApp
        assertEquals("mine", of("com.a", false, true))
        assertEquals("platform_app", of("com.a", true, true)) // and before name
        assertEquals("theirs", of("com.b.c", true, false))
        assertEquals("system_app", of("com.x", true, true, system = true))
    }

    @Test fun `permissive domains are refused on user and let through on userdebug`() {
        val files = Sample.files + SourceFile("p.te", "permissive agent_app;")
        assertTrue(check(files, false).findings.any { it.id == "permissive:agent_app" && it.stage == Stage.BUILD })
        assertFalse(check(files, true).findings.any { it.id == "permissive:agent_app" })
    }
}
