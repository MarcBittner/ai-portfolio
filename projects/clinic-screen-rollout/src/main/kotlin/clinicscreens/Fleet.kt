package clinicscreens

const val INSTALLED = "4.2.0"
const val MINUTES_PER_STEP = 5

val RELEASES = listOf(
    Release("4.3.0", "New video player", 180, 9),
    Release("4.3.1", "New video player, fixed for Android 9", 181, 9),
    Release("4.4.0", "Offline content pack", 420, 11),
)

enum class Kind(val label: String) { EXAM("Exam room tablet"), WAITING("Waiting room screen"), CHECKIN("Check-in kiosk") }

val CLINICS = listOf(
    "Cedar Family Practice", "Harbor Pediatrics", "Northfield Internal Medicine", "Lakeside Cardiology",
    "Mesa Women's Health", "Stonebridge Dermatology", "Pine Hill Orthopedics", "Riverbend Primary Care",
)

class SimDevice(
    val id: String,
    val clinic: String,
    val kind: Kind,
    override val androidVersion: Int,
    override val freeStorageMb: Int,
    private val offlineUntil: Int,
    private val busyPhase: Int,
) : DeviceHost {
    var minute = 0
    var installed = INSTALLED

    override fun online() = minute >= offlineUntil

    override fun roomInUse() = when (kind) {
        Kind.EXAM -> (minute / MINUTES_PER_STEP + busyPhase) % 6 < 3
        Kind.WAITING -> false
        Kind.CHECKIN -> (minute / MINUTES_PER_STEP + busyPhase) % 4 == 0
    }

    override fun downloadChunk(maxMb: Int) = minOf(maxMb, 90)

    override fun install(version: String) { installed = version }

    override fun healthProblem(): String? =
        if (installed == "4.3.0" && androidVersion == 9) "Kiosk app crashed on start: video decoder not supported" else null

    override fun restore(version: String) { installed = version }
}

fun seedFleet(): List<SimDevice> = CLINICS.flatMapIndexed { c, clinic ->
    (0 until 30).map { i ->
        val n = c * 30 + i
        val kind = when { i < 20 -> Kind.EXAM; i < 27 -> Kind.WAITING; else -> Kind.CHECKIN }
        val android = when {
            kind == Kind.WAITING && i % 2 == 0 -> 9
            kind == Kind.CHECKIN -> 13
            else -> 11
        }
        SimDevice(
            id = "SCR-%03d".format(n + 1),
            clinic = clinic,
            kind = kind,
            androidVersion = android,
            freeStorageMb = if (n % 11 == 5) 610 else 1400 + n % 7 * 200,
            offlineUntil = if (n % 17 == 8) 45 else 0,
            busyPhase = n % 6,
        )
    }
}
