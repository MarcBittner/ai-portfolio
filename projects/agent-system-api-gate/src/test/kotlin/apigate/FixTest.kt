package apigate

import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import java.time.Duration
import kotlin.test.*

class FixTest {
    private val none = ModelFix(null, null, null)

    @Test fun `each fault of the sample has a fix, and after all of them it can go in`() {
        var files = Sample.files
        while (true) {
            val f = check(files, false).findings.firstOrNull() ?: break
            val p = propose(files, f.id, false, none)
            assertEquals("rule", p.by, f.id)
            assertTrue(p.files!!.size == files.size)
            files = p.files!!
        }
        assertEquals("Can go in", check(files, false).verdict)
        assertEquals("Can go in", check(files, true).verdict)
    }

    private fun after(files: List<SourceFile>, id: String) = propose(files, id, false, none)

    @Test fun `the tap fix moves the check in front of the cleared identity`() {
        val java = after(Sample.files, "check:performTap").files!!.first { it.path.endsWith(JAVA) }.text
        val tap = java.substring(java.indexOf("public void performTap"), java.indexOf("public void sendReply"))
        assertTrue(tap.indexOf("enforceCallingOrSelfPermission") < tap.indexOf("clearCallingIdentity"))
        assertEquals(1, Regex("enforceCallingOrSelfPermission").findAll(tap).count())
    }

    @Test fun `other causes of the same fault are fixed too`() {
        val bp = "Agent/Android.bp"
        for (broken in listOf(
            Sample.files.edit(bp, """    required: ["privapp-permissions-com.example.agent"],""", ""),
            Sample.files.edit(bp, """    sub_dir: "permissions",""", ""),
            Sample.files.edit("permissions-com.example.agent.xml", """        <permission name="android.permission.READ_AGENT_CONTEXT"/>
""", ""),
        )) assertEquals("rule", after(broken, "allowlist:$AGENT").by)
        val ignored = Sample.files.edit(JAVA, """mContext.enforceCallingOrSelfPermission(READ_AGENT_CONTEXT, "readScreen");""", "mContext.checkCallingOrSelfPermission(READ_AGENT_CONTEXT);")
        assertEquals("rule", after(ignored, "check:readScreen").by)
        val absent = Sample.files.edit(JAVA, """mContext.enforceCallingOrSelfPermission(READ_AGENT_CONTEXT, "readScreen");""", "")
        assertEquals("rule", after(absent, "check:readScreen").by)
    }

    @Test fun `turning enforcement back on without a list that counts is refused`() {
        val p = after(Sample.files.edit("system.prop", "enforce", "log"), "enforce-off")
        assertEquals("none", p.by)
        assertTrue("without an allowlist that counts" in p.note, p.note)
    }

    @Test fun `the gate refuses a fix that cheats`() {
        val id = "check:performTap"
        fun no(files: List<SourceFile>) = refusal(Sample.files, files, id, false)
        assertEquals("the fault is still there", no(Sample.files))
        assertTrue("contract" in no(Sample.files.edit("agent-contract.txt", "performTap ", "performTapp "))!!)
        assertEquals("it adds or removes a method", no(Sample.files.edit(".aidl", "    void performTap(int displayId, float x, float y);\n", "")))
        val deadEnd = Sample.files.edit(JAVA, "enforceCallingOrSelfPermission(PERFORM_AGENT_ACTIONS, \"performTap\")", "enforceCallingPermission(PERFORM_AGENT_ACTIONS, \"performTap\")")
        assertEquals("the fault is still there", no(deadEnd))
        val opened = propose(Sample.files, id, false, none).files!!.edit(JAVA, "mContext.enforceCallingOrSelfPermission(READ_AGENT_CONTEXT, \"readScreen\");", "")
        assertTrue("readScreen()" in no(opened)!!)
    }

    private fun withModel(answer: String, status: Int = 200, test: (ModelFix) -> Unit) {
        val server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        server.createContext("/v1/chat/completions") { x ->
            x.requestBody.readAllBytes()
            val body = answer.toByteArray()
            x.sendResponseHeaders(status, body.size.toLong()); x.responseBody.use { it.write(body) }
        }
        server.start()
        try { test(ModelFix("http://127.0.0.1:${server.address.port}", null, "test", Duration.ofSeconds(3))) } finally { server.stop(0) }
    }

    private fun reply(content: String) = com.google.gson.JsonObject().apply {
        addProperty("model", "test-model")
        add("choices", com.google.gson.JsonArray().apply { add(com.google.gson.JsonObject().apply { add("message", com.google.gson.JsonObject().apply { addProperty("content", content) }) }) })
    }.toString()

    private val te = "system/sepolicy/private/agent_app.te"

    @Test fun `a good answer of the model is shown as the model's`() =
        withModel(reply("""Here: {"edits":[{"path":"$te","find":"app_api_service, system_api","replace":"system_api"}],"why":"Strangers need no access."}""")) {
            val p = propose(Sample.files, "wide-label", false, it)
            assertEquals("model", p.by); assertTrue("test-model" in p.note); assertEquals("Strangers need no access.", p.why)
        }

    @Test fun `a bad answer, an error and a dead address fall back to the rule and say so`() {
        // Closes this fault by opening the agent's own way in? No: it drops the label's place in system_server, and the phone stops booting.
        withModel(reply("""{"edits":[{"path":"$te","find":"app_api_service, system_api_service, system_server_service, ","replace":""}],"why":"x"}""")) {
            val p = propose(Sample.files, "wide-label", false, it)
            assertEquals("rule", p.by); assertTrue("refused" in p.note, p.note)
        }
        for (answer in listOf(reply("no idea"), reply("""{"edits":[{"path":"/etc/passwd","find":"a","replace":"b"}]}"""), reply("""{"edits":[{"path":"$te","find":"service","replace":"b"}]}"""), "{}", "<html>"))
            withModel(answer) { val p = propose(Sample.files, "wide-label", false, it); assertEquals("rule", p.by); assertTrue(p.note.startsWith("No fix from the model"), p.note) }
        withModel("{}", 500) { assertTrue("500" in propose(Sample.files, "wide-label", false, it).note) }
        assertTrue("did not answer" in propose(Sample.files, "wide-label", false, ModelFix("http://127.0.0.1:9", null, null)).note)
    }

    @Test fun `git applies the patch`() {
        val dir = createTempDirectory()
        fun run(vararg c: String) = ProcessBuilder(*c).directory(dir).redirectErrorStream(true).start().let { p -> val o = p.inputReader().readText(); p.waitFor() to o }
        val before = Sample.files + SourceFile("a.txt", "one\ntwo") + SourceFile("gone.txt", "x\n")
        before.forEach { f -> dir.resolve(f.path).apply { parentFile.mkdirs(); writeText(f.text) } }
        val after = propose(Sample.files, "check:performTap", false, none).files!! + SourceFile("a.txt", "one\n2\nthree\n") + SourceFile("new.txt", "hello\n")
        dir.resolve("p.diff").writeText(Diff.patch(before, after))
        run("git", "init", "-q")
        val (code, out) = run("git", "apply", "p.diff")
        assertEquals(0, code, out)
        for (f in after) assertEquals(f.text, dir.resolve(f.path).readText())
        assertFalse(dir.resolve("gone.txt").exists())
        dir.deleteRecursively()
    }

    private fun createTempDirectory() = java.nio.file.Files.createTempDirectory("patch").toFile()
}
