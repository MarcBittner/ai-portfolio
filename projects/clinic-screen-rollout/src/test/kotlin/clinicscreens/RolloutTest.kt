package clinicscreens

import java.net.URI
import java.net.http.HttpClient
import java.net.http.HttpRequest
import java.net.http.HttpResponse
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

private fun release(v: String) = RELEASES.first { it.version == v }

private fun Rollout.finish() {
    while (true) {
        runToDecision()
        if (status != Status.AWAITING_APPROVAL) return
        approve()
    }
}

private class Host(var network: Boolean = true, var busy: Boolean = false) : DeviceHost {
    override val androidVersion = 11
    override val freeStorageMb = 1000
    var installed = INSTALLED
    override fun online() = network
    override fun roomInUse() = busy
    override fun downloadChunk(maxMb: Int) = minOf(maxMb, 90)
    override fun install(version: String) { installed = version }
    override fun healthProblem(): String? = null
    override fun restore(version: String) { installed = version }
}

class RolloutTest {
    @Test fun downloadResumesAndInstallWaitsForTheRoom() {
        val host = Host(busy = true)
        val agent = UpdateAgent(host, release("4.3.1"), INSTALLED)
        agent.step(5)
        host.network = false
        agent.step(10)
        assertEquals(Phase.OFFLINE, agent.phase)
        assertEquals(90, agent.downloadedMb)
        host.network = true
        repeat(3) { agent.step(15) }
        assertEquals(Phase.WAITING_FOR_ROOM, agent.phase)
        assertEquals(INSTALLED, host.installed)
        host.busy = false
        repeat(3) { agent.step(20) }
        assertEquals(Phase.UPDATED, agent.phase)
        assertEquals("4.3.1", host.installed)
    }

    @Test fun labWithEveryAndroidStopsTheBadReleaseBeforeAnyClinic() {
        val fleet = seedFleet()
        val r = Rollout(fleet, release("4.3.0"), labHasEveryAndroid = true)
        r.finish()
        assertEquals(Status.HALTED, r.status)
        assertEquals(0, r.ringIndex)
        assertTrue(fleet.all { it.installed == INSTALLED })
    }

    @Test fun labWithoutAndroid9LetsItReachThePilotClinicThenRestoresEveryDevice() {
        val fleet = seedFleet()
        val r = Rollout(fleet, release("4.3.0"), labHasEveryAndroid = false)
        r.finish()
        assertEquals(Status.HALTED, r.status)
        assertEquals("Pilot clinic", r.rings[r.ringIndex].name)
        assertEquals(0, r.gate(r.ringIndex).waiting)
        assertTrue(fleet.all { it.installed == INSTALLED })
    }

    @Test fun fixedReleaseReachesEveryDeviceWithRoom() {
        val fleet = seedFleet()
        val r = Rollout(fleet, release("4.3.1"), labHasEveryAndroid = true)
        r.finish()
        assertEquals(Status.COMPLETE, r.status)
        assertEquals(fleet.size, fleet.count { it.installed == "4.3.1" })
    }

    @Test fun contentPackSkipsOldAndFullDevices() {
        val fleet = seedFleet()
        val r = Rollout(fleet, release("4.4.0"), labHasEveryAndroid = true)
        r.finish()
        assertEquals(Status.COMPLETE, r.status)
        val fits = fleet.count { it.androidVersion >= 11 && it.freeStorageMb >= 840 }
        assertEquals(fits, fleet.count { it.installed == "4.4.0" })
    }

    @Test fun modelNoteIsUsedOnlyWhenItStatesTheFacts() {
        val incident = Incident("4.3.0", 4, "Pilot clinic", "Kiosk app crashed")
        val good = incidentNote(incident) { _, _ -> "4.3.0 stopped. 4 screens crashed and were restored." to "model" }
        assertEquals("model", good.source)
        val wrong = incidentNote(incident) { _, _ -> "All is well." to "model" }
        assertTrue(wrong.text.startsWith("Release 4.3.0 is stopped. 4 device(s)"))
        val echoed = incidentNote(incident) { _, _ -> "Version: 4.3.0\nDevices failed: 4\nRestored to: 4.2.0" to "model" }
        assertEquals("Model draft repeated the input fields", echoed.checked)
        val down = incidentNote(incident) { _, _ -> error("down") }
        assertEquals("Model unavailable", down.checked)
    }

    @Test fun apiStartsAReleaseAndRejectsFormPosts() {
        val s = server(0).apply { start() }
        try {
            val base = "http://127.0.0.1:${s.address.port}"
            fun post(path: String, type: String, body: String) = HttpClient.newHttpClient().send(
                HttpRequest.newBuilder(URI(base + path)).header("content-type", type)
                    .POST(HttpRequest.BodyPublishers.ofString(body)).build(),
                HttpResponse.BodyHandlers.ofString(),
            )
            assertEquals(415, post("/api/reset", "text/plain", "").statusCode())
            assertEquals(409, post("/api/run", "application/json", "").statusCode())
            val started = post("/api/start", "application/json", """{"version":"4.3.0","labHasEveryAndroid":true}""")
            assertTrue("RUNNING" in started.body())
            assertTrue("HALTED" in post("/api/run", "application/json", "").body())
            assertEquals(200, post("/api/note", "application/json", "").statusCode())
        } finally {
            s.stop(0)
        }
    }
}
