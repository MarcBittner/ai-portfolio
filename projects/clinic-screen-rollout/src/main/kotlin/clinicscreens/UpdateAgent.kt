package clinicscreens

enum class Phase { QUEUED, OFFLINE, DOWNLOADING, WAITING_FOR_ROOM, INSTALLING, CHECKING, UPDATED, ROLLED_BACK, SKIPPED }

val Phase.finished get() = this == Phase.UPDATED || this == Phase.ROLLED_BACK || this == Phase.SKIPPED

data class Release(val version: String, val title: String, val sizeMb: Int, val minAndroid: Int)

/** What the agent needs from the device. On Android: ConnectivityManager, StatFs, PackageInstaller and lock task mode. */
interface DeviceHost {
    val androidVersion: Int
    val freeStorageMb: Int
    fun online(): Boolean
    fun roomInUse(): Boolean
    fun downloadChunk(maxMb: Int): Int
    fun install(version: String)
    fun healthProblem(): String?
    fun restore(version: String)
}

data class Event(val minute: Int, val text: String)

/** One step per call, so a lost connection or a reboot resumes from the recorded phase. */
class UpdateAgent(private val host: DeviceHost, val release: Release, private val previous: String) {
    var phase = Phase.QUEUED
        private set
    var downloadedMb = 0
        private set
    var problem: String? = null
        private set
    val events = mutableListOf<Event>()

    fun step(minute: Int) {
        if (phase.finished) return
        when (phase) {
            Phase.QUEUED, Phase.OFFLINE, Phase.DOWNLOADING -> fetch(minute)
            Phase.WAITING_FOR_ROOM -> if (!host.roomInUse()) move(minute, Phase.INSTALLING, "Room is free, installing ${release.version}")
            Phase.INSTALLING -> {
                host.install(release.version)
                move(minute, Phase.CHECKING, "Installed, running health check")
            }
            Phase.CHECKING -> check(minute)
            else -> Unit
        }
    }

    private fun fetch(minute: Int) {
        if (host.androidVersion < release.minAndroid) return skip(minute, "Needs Android ${release.minAndroid} or newer")
        if (!host.online()) {
            if (phase != Phase.OFFLINE) move(minute, Phase.OFFLINE, "No network, kept $downloadedMb MB, will resume")
            return
        }
        // A/B safety: room for the new package and the one kept for rollback.
        if (downloadedMb == 0 && host.freeStorageMb < release.sizeMb * 2) {
            return skip(minute, "Only ${host.freeStorageMb} MB free, needs ${release.sizeMb * 2} MB")
        }
        if (phase != Phase.DOWNLOADING) move(minute, Phase.DOWNLOADING, "Downloading from $downloadedMb of ${release.sizeMb} MB")
        downloadedMb += host.downloadChunk(release.sizeMb - downloadedMb)
        if (downloadedMb >= release.sizeMb) {
            if (host.roomInUse()) move(minute, Phase.WAITING_FOR_ROOM, "Downloaded. Patient in the room, install held")
            else move(minute, Phase.INSTALLING, "Downloaded, room is free")
        }
    }

    private fun check(minute: Int) {
        val found = host.healthProblem()
        if (found == null) move(minute, Phase.UPDATED, "Healthy on ${release.version}")
        else rollBack(minute, found)
    }

    /** Restores a device that took the release and stops one that has not finished. */
    fun halt(minute: Int) {
        if (phase == Phase.CHECKING || phase == Phase.UPDATED) rollBack(minute, "Release halted")
        else if (!phase.finished) skip(minute, "Release halted before install, stays on $previous")
    }

    private fun rollBack(minute: Int, why: String) {
        if (phase != Phase.CHECKING && phase != Phase.UPDATED) return
        host.restore(previous)
        problem = why
        move(minute, Phase.ROLLED_BACK, "$why. Restored $previous")
    }

    private fun skip(minute: Int, why: String) {
        problem = why
        move(minute, Phase.SKIPPED, why)
    }

    private fun move(minute: Int, next: Phase, text: String) {
        phase = next
        events += Event(minute, text)
    }
}
