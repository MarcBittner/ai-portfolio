package clinicscreens

enum class Status { RUNNING, AWAITING_APPROVAL, HALTED, COMPLETE }

const val FAILURE_LIMIT_PERCENT = 3.0

data class Ring(val name: String, val devices: List<SimDevice>)

/** The lab bench is six devices on the desk. Without the Android 9 unit, a defect on that version reaches a clinic. */
fun rings(fleet: List<SimDevice>, labHasEveryAndroid: Boolean): List<Ring> {
    val labVersions = if (labHasEveryAndroid) listOf(9, 11, 11, 11, 13, 13) else listOf(11, 11, 11, 11, 13, 13)
    val pool = fleet.toMutableList()
    val lab = labVersions.map { v -> pool.first { it.androidVersion == v && it.online() }.also(pool::remove) }
    val pilot = pool.filter { it.clinic == CLINICS[0] }.also { pool.removeAll(it.toSet()) }
    val quarter = pool.filter { it.clinic == CLINICS[1] || it.clinic == CLINICS[2] }.also { pool.removeAll(it.toSet()) }
    return listOf(Ring("Lab bench", lab), Ring("Pilot clinic", pilot), Ring("Two more clinics", quarter), Ring("Everyone else", pool.toList()))
}

data class Gate(val updated: Int, val rolledBack: Int, val skipped: Int, val waiting: Int, val failurePercent: Double)

class Rollout(fleet: List<SimDevice>, val release: Release, val labHasEveryAndroid: Boolean) {
    private val all = fleet
    val rings = rings(fleet, labHasEveryAndroid)
    val agents = LinkedHashMap<String, UpdateAgent>()
    var ringIndex = 0
        private set
    var status = Status.RUNNING
        private set
    var minute = 0
        private set
    var haltReason: String? = null
        private set

    init { enroll() }

    private fun enroll() = rings[ringIndex].devices.forEach { agents[it.id] = UpdateAgent(it, release, INSTALLED) }

    private fun ringAgents(i: Int) = rings[i].devices.mapNotNull { agents[it.id] }

    fun gate(i: Int): Gate {
        val a = ringAgents(i)
        val updated = a.count { it.phase == Phase.UPDATED }
        val back = a.count { it.phase == Phase.ROLLED_BACK }
        val tried = updated + back
        return Gate(
            updated, back, a.count { it.phase == Phase.SKIPPED }, a.count { !it.phase.finished },
            if (tried == 0) 0.0 else back * 100.0 / tried,
        )
    }

    fun step() {
        if (status != Status.RUNNING) return
        minute += MINUTES_PER_STEP
        all.forEach { it.minute = minute }
        agents.values.forEach { it.step(minute) }
        judge()
    }

    private fun judge() {
        val g = gate(ringIndex)
        val size = rings[ringIndex].devices.size
        if (g.rolledBack * 100.0 / size > FAILURE_LIMIT_PERCENT) return halt(g)
        if (g.waiting == 0) status = if (ringIndex == rings.lastIndex) Status.COMPLETE else Status.AWAITING_APPROVAL
    }

    private fun halt(g: Gate) {
        val cause = ringAgents(ringIndex).firstNotNullOf { a -> a.problem.takeIf { a.phase == Phase.ROLLED_BACK } }
        haltReason = "${g.rolledBack} of ${rings[ringIndex].devices.size} devices in ${rings[ringIndex].name} failed. $cause."
        agents.values.forEach { it.halt(minute) }
        status = Status.HALTED
    }

    fun approve() {
        check(status == Status.AWAITING_APPROVAL) { "There is no ring waiting for approval" }
        ringIndex++
        status = Status.RUNNING
        enroll()
    }

    fun runToDecision() {
        var steps = 0
        while (status == Status.RUNNING && steps++ < 200) step()
    }
}
