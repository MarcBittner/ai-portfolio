package apigate

import kotlin.test.*

fun List<SourceFile>.edit(name: String, from: String, to: String): List<SourceFile> = map {
    if (it.path.endsWith(name)) { assertTrue(from in it.text, "$name does not hold: $from"); it.copy(text = it.text.replace(from, to)) } else it
}

const val JAVA = "AgentManagerService.java"
const val AGENT = "com.example.agent"
const val PANEL = "com.example.agentpanel"

/** Cases worked out by hand against the sample change; the comment gives the reason a reviewer would. */
class GateTest {
    private fun Report.ids() = findings.map { it.id }.toSet()
    private fun Report.open() = cells.filter { it.expected == false && it.reaches }.map { it.method to it.caller }.toSet()
    private fun Report.shut() = cells.filter { it.expected == true && !it.reaches }.map { it.method to it.caller }.toSet()
    private val tapFixed = Sample.files.edit(JAVA, """            final long token = Binder.clearCallingIdentity();
            try {
                mContext.enforceCallingOrSelfPermission(PERFORM_AGENT_ACTIONS, "performTap");
""", """            mContext.enforceCallingOrSelfPermission(PERFORM_AGENT_ACTIONS, "performTap");
            final long token = Binder.clearCallingIdentity();
            try {
""")

    @Test fun `the sample on a user build holds five faults`() {
        val r = check(Sample.files, userdebug = false)
        assertEquals(setOf("allowlist:$AGENT", "find:$AGENT", "check:performTap", "confirm:sendReply", "wide-label"), r.ids())
        // The check looks at system_server, so everyone who can find the service can tap.
        assertEquals(setOf("performTap" to PANEL, "performTap" to ANY, "performTap" to SHELL), r.open())
        // agent_app has no find rule outside userdebug, so the agent itself is locked out of all five methods.
        assertEquals(r.methods.map { it to AGENT }.toSet(), r.shut())
        assertTrue(r.buildOk); assertFalse(r.bootOk)
    }

    @Test fun `on userdebug the agent finds its service and the fault stays hidden`() {
        val r = check(Sample.files, userdebug = true)
        assertFalse("find:$AGENT" in r.ids())
        val agent = r.cells.first { it.method == "readScreen" && it.caller == AGENT }
        assertTrue(agent.steps[0].ok)
        assertFalse(agent.steps.last().ok, "the allowlist on the wrong partition still withholds the permission")
    }

    @Test fun `a list on the wrong partition does not count, on the right one it does`() {
        val fixed = Sample.files.edit("Agent/Android.bp", """    sub_dir: "permissions",""", """    sub_dir: "permissions",
    system_ext_specific: true,""")
        val r = check(fixed, false)
        assertTrue(r.bootOk)
        assertFalse("allowlist:$AGENT" in r.ids())
    }

    @Test fun `log instead of enforce boots the phone and is reported as its own fault`() {
        val r = check(Sample.files.edit("system.prop", "enforce", "log"), false)
        assertTrue(r.bootOk)
        assertTrue("enforce-off" in r.ids())
        assertFalse("allowlist:$AGENT" in r.ids())
    }

    @Test fun `an allowlist nobody installs, or outside etc permissions, does not count`() {
        val good = Sample.files.edit("Agent/Android.bp", """    sub_dir: "permissions",""", """    sub_dir: "permissions",
    system_ext_specific: true,""")
        assertFalse(check(good.edit("Agent/Android.bp", """    required: ["privapp-permissions-com.example.agent"],""", ""), false).bootOk)
        assertFalse(check(good.edit("Agent/Android.bp", """    sub_dir: "permissions",""", ""), false).bootOk)
        assertFalse(check(good.edit("permissions-com.example.agent.xml", """<permission name="android.permission.READ_AGENT_CONTEXT"/>""", ""), false).bootOk)
        // An explicit denial is an answer: the phone boots and the app goes without.
        val denied = check(good.edit("permissions-com.example.agent.xml", """<permission name="android.permission.READ_AGENT_CONTEXT"/>""", """<deny-permission name="android.permission.READ_AGENT_CONTEXT"/>"""), false)
        assertTrue(denied.bootOk)
        assertTrue("denied:$AGENT:android.permission.READ_AGENT_CONTEXT" in denied.ids())
    }

    @Test fun `checking before the identity is cleared closes the tap to everyone else`() {
        val r = check(tapFixed, false)
        assertEquals(emptySet(), r.open())
        assertFalse("check:performTap" in r.ids())
    }

    @Test fun `the narrow label alone still leaves the panel and the shell in`() {
        val r = check(Sample.files.edit("agent_app.te", "app_api_service, ", ""), false)
        // "system_api_service, " also ends in a match for neither: only the public attribute goes.
        assertEquals(setOf("performTap" to PANEL, "performTap" to SHELL), r.open())
    }

    private val good = tapFixed
        .edit("Agent/Android.bp", """    sub_dir: "permissions",""", """    sub_dir: "permissions",
    system_ext_specific: true,""")
        .edit("agent_app.te", "type agent_service, app_api_service,", "type agent_service,")
        .edit("agent_app.te", "userdebug_or_eng(`\n  # bring-up\n  allow agent_app agent_service:service_manager find;\n')", "allow agent_app agent_service:service_manager find;")
        .edit(JAVA, """            mContext.enforceCallingOrSelfPermission(PERFORM_AGENT_ACTIONS, "sendReply");
""", """            mContext.enforceCallingOrSelfPermission(PERFORM_AGENT_ACTIONS, "sendReply");
            requireUserConfirmed("sendReply");
""")

    @Test fun `with all five put right the change can go in on both builds`() {
        for (debug in listOf(false, true)) {
            val r = check(good, debug)
            assertEquals(emptyList(), r.findings.map { it.title })
            assertEquals("Can go in", r.verdict)
        }
    }

    private fun goodWith(body: String): Report = check(good.map { f ->
        if (!f.path.endsWith(JAVA)) f else {
            val start = f.text.indexOf("public ScreenSnapshot readScreen(int displayId) {")
            val end = f.text.indexOf("        @Override", start)
            f.copy(text = f.text.substring(0, start) + "public ScreenSnapshot readScreen(int displayId) {\n$body\n}\n" + f.text.substring(end))
        }
    }, false)

    /** The panel is the witness: it finds the service and does not hold READ_AGENT_CONTEXT. */
    private fun panelReads(body: String) = goodWith(body).cells.first { it.method == "readScreen" && it.caller == PANEL }.reaches
    private fun agentReads(body: String) = goodWith(body).cells.first { it.method == "readScreen" && it.caller == AGENT }.reaches
    private fun guarded(body: String) { assertFalse(panelReads(body), body); assertTrue(agentReads(body), body) }
    private fun hole(body: String) = assertTrue(panelReads(body), body)

    private val work = "return mScreenReader.capture(displayId);"
    private val p = "READ_AGENT_CONTEXT"

    @Test fun `checks that hold`() {
        guarded("mContext.enforceCallingOrSelfPermission($p, null); $work")
        guarded("if (mContext.checkCallingOrSelfPermission($p) != PackageManager.PERMISSION_GRANTED) { throw new SecurityException(); } $work")
        guarded("if (mContext.checkCallingOrSelfPermission($p) == PackageManager.PERMISSION_GRANTED) { $work } return null;")
        guarded("boolean ok = mContext.checkCallingOrSelfPermission($p) == PackageManager.PERMISSION_GRANTED; if (!ok) return null; $work")
        guarded("int r = mContext.checkCallingPermission($p); if (r != PERMISSION_GRANTED) { throw new SecurityException(); } $work")
        // pid and uid were read while the thread still carried the caller.
        guarded("int pid = Binder.getCallingPid(); int uid = Binder.getCallingUid(); long t = Binder.clearCallingIdentity(); try { mContext.enforcePermission($p, pid, uid, null); $work } finally { Binder.restoreCallingIdentity(t); }")
        guarded("long t = Binder.clearCallingIdentity(); Binder.restoreCallingIdentity(t); mContext.enforceCallingOrSelfPermission($p, null); $work")
        guarded("Slog.d(\"agent\", \"read \" + displayId); mContext.enforceCallingOrSelfPermission($p, null); $work")
    }

    @Test fun `checks that do not hold`() {
        hole(work)
        hole("long t = Binder.clearCallingIdentity(); try { mContext.enforceCallingOrSelfPermission($p, null); $work } finally { Binder.restoreCallingIdentity(t); }")
        hole("mContext.checkCallingOrSelfPermission($p); $work")
        hole("if (displayId == 0) { mContext.enforceCallingOrSelfPermission($p, null); } $work")
        hole("try { mContext.enforceCallingOrSelfPermission($p, null); } catch (SecurityException e) { Slog.w(\"agent\", \"denied\"); } $work")
        hole("mScreenReader.warmUp(); mContext.enforceCallingOrSelfPermission($p, null); $work")
        hole("mHandler.post(() -> { mContext.enforceCallingOrSelfPermission($p, null); mScreenReader.capture(displayId); }); return null;")
        hole("Binder.withCleanCallingIdentity(() -> { mContext.enforceCallingOrSelfPermission($p, null); mScreenReader.capture(displayId); }); return null;")
        hole("if (mContext.checkCallingOrSelfPermission($p) == PERMISSION_GRANTED || displayId == 0) { $work } return null;")
        // Another permission than the contract's, which the panel holds.
        hole("mContext.enforceCallingOrSelfPermission(READ_AGENT_STATE, null); $work")
    }

    @Test fun `enforceCallingPermission after clearing refuses everyone`() {
        val r = goodWith("long t = Binder.clearCallingIdentity(); try { mContext.enforceCallingPermission($p, null); $work } finally { Binder.restoreCallingIdentity(t); }")
        assertEquals(setOf("check:readScreen"), r.ids())
        assertEquals(setOf("readScreen" to AGENT), r.shut())
    }

    @Test fun `EnforcePermission counts only when the helper is called`() {
        val annotated = { body: String -> check(good.edit(JAVA, """        @Override
        public ScreenSnapshot readScreen(int displayId) {
            mContext.enforceCallingOrSelfPermission(READ_AGENT_CONTEXT, "readScreen");""", """        @Override
        @EnforcePermission(READ_AGENT_CONTEXT)
        public ScreenSnapshot readScreen(int displayId) {
            $body""").edit(".aidl", "    ScreenSnapshot readScreen", "    @EnforcePermission(\"READ_AGENT_CONTEXT\")\n    ScreenSnapshot readScreen"), false) }
        assertEquals(emptySet(), annotated("super.readScreen_enforcePermission();").ids())
        val bare = annotated("")
        assertEquals(setOf("check:readScreen"), bare.ids())
        assertTrue("does not do it alone" in bare.findings[0].why)
    }

    @Test fun `helpers in the same class are followed`() {
        val helper = { body: String, call: String -> check(good.edit(JAVA, "        /** Throws unless", "        $body\n\n        /** Throws unless")
            .edit(JAVA, """mContext.enforceCallingOrSelfPermission(READ_AGENT_CONTEXT, "readScreen");""", call), false).open() }
        assertEquals(emptySet(), helper("private void guard() { mContext.enforceCallingOrSelfPermission(READ_AGENT_CONTEXT, null); }", "guard();"))
        assertEquals(emptySet(), helper("private boolean may() { return mContext.checkCallingOrSelfPermission(READ_AGENT_CONTEXT) == PERMISSION_GRANTED; }", "if (!may()) throw new SecurityException();"))
        // The early return skips the check for display 0, and the work goes on.
        assertTrue(helper("private void guard(int d) { if (d == 0) return; mContext.enforceCallingOrSelfPermission(READ_AGENT_CONTEXT, null); }", "guard(displayId);").isNotEmpty())
    }

    @Test fun `a permission nobody declares can be claimed by any app`() {
        val r = check(good.edit("res/AndroidManifest.xml", "android.permission.READ_AGENT_CONTEXT", "android.permission.READ_AGENT_CONTEXTS"), false)
        // The label is narrow here, so SELinux still stops a stranger; the Java layer no longer does.
        val cell = r.cells.first { it.method == "readScreen" && it.caller == ANY }
        assertTrue(cell.steps.last().ok); assertFalse(cell.steps[0].ok)
        assertTrue("readScreen" to SHELL in r.open())
        assertTrue("readScreen" to AGENT in r.shut())
    }

    @Test fun `a weaker protection level opens the method`() {
        val wide = good.edit("agent_app.te", "type agent_service,", "type agent_service, app_api_service,")
            .edit("res/AndroidManifest.xml", """READ_AGENT_STATE"
        android:protectionLevel="signature|privileged"""", """READ_AGENT_STATE"
        android:protectionLevel="normal"""")
        val r = check(wide, false)
        assertEquals(setOf("getState" to ANY), r.open())
        assertTrue("open:getState" in r.ids())
    }

    @Test fun `a method outside the contract is closed to everyone`() {
        val r = check(good.edit("agent-contract.txt", "method getState ", "# method getState "), false)
        assertTrue("contract:getState" in r.ids())
        assertEquals(setOf("getState" to AGENT, "getState" to PANEL), r.open())
    }

    @Test fun `a service without a label stops system_server`() {
        val r = check(good.edit("service_contexts", "agent  ", "agents "), false)
        assertTrue("register" in r.ids()); assertFalse(r.bootOk)
    }

    @Test fun `what cannot be read keeps the verdict open`() {
        val r = check(good.edit("agent_app.te", "app_domain(agent_app)", "app_domain(agent_app)\nmy_vendor_macro(agent_app)"), false)
        assertEquals("Not decided: part of the change was not read", r.verdict)
    }

    @Test fun `broken files give a sentence with the place`() {
        for ((name, text, place) in listOf(Triple(JAVA, "class {", "line 1"), Triple("agent_app.te", "allow agent_app", "agent_app.te"),
            Triple("Agent/Android.bp", "android_app { name: ", "Android.bp"), Triple("res/AndroidManifest.xml", "<manifest", "AndroidManifest.xml"),
            Triple("agent-contract.txt", "method", "agent-contract.txt:1"))) {
            val e = assertFailsWith<UnreadableInput>(name) { check(Sample.files.map { if (it.path.endsWith(name)) it.copy(text = text) else it }, false) }
            assertTrue(place in e.message!!, e.message)
        }
        assertFailsWith<UnreadableInput> { check(Sample.files.map { if (it.path.endsWith("res/AndroidManifest.xml")) it.copy(text = "<!DOCTYPE x [<!ENTITY a SYSTEM \"file:///etc/passwd\">]><manifest>&a;</manifest>") else it }, false) }
    }

    @Test fun `nothing at all is not a crash`() {
        assertEquals("Nothing to judge yet", check(emptyList(), false).verdict)
    }
}
