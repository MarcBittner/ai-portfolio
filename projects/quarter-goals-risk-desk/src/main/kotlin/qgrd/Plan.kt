package qgrd

const val CAPACITY = 36

class Engineer(val id: String, val name: String, val onCall: Int, var reviewWait: Int)

class Task(val id: String, val goal: String, val title: String, var owner: String?, var days: Int)

class Goal(val id: String, val title: String, var hasAlert: Boolean)

class Option(val id: String, val label: String, val extraDays: Int, val risk: String, val taskId: String)

class Decision(
    val id: String,
    val goal: String,
    val question: String,
    val weighIn: List<String>,
    val options: List<Option>,
    var chosen: String? = null,
)

class Issue(val id: String, val kind: String, val goal: String?, val text: String)

class Plan {
    val engineers = mutableListOf<Engineer>()
    val tasks = mutableListOf<Task>()
    val goals = mutableListOf<Goal>()
    val decisions = mutableListOf<Decision>()
    val log = mutableListOf<String>()

    fun load(e: Engineer): Int = e.onCall + tasks.filter { it.owner == e.id }.sumOf { it.days }

    fun overloaded(): List<Engineer> = engineers.filter { load(it) > CAPACITY }

    fun leastLoaded(excluding: String? = null): Engineer? =
        engineers.filter { it.id != excluding }.minByOrNull { load(it) }

    fun reasons(g: Goal): List<Pair<Int, String>> {
        val out = mutableListOf<Pair<Int, String>>()
        val gt = tasks.filter { it.goal == g.id }
        val unowned = gt.count { it.owner == null }
        if (unowned > 0) out += 15 * unowned to "$unowned task(s) with no owner"
        val open = decisions.count { it.goal == g.id && it.chosen == null }
        if (open > 0) out += 12 * open to "$open open decision(s) block the scope"
        val owners = gt.mapNotNull { it.owner }.distinct()
        val over = engineers.filter { it.id in owners && load(it) > CAPACITY }
        if (over.isNotEmpty()) out += 10 * over.size to "owner over capacity: " + over.joinToString { it.name }
        val slow = engineers.filter { it.id in owners && it.reviewWait > 2 }
        if (slow.isNotEmpty()) out += 5 * slow.size to "reviews wait over 2 days: " + slow.joinToString { it.name }
        if (!g.hasAlert) out += 8 to "no alert on the goal metric"
        return out
    }

    fun confidence(g: Goal): Int = (100 - reasons(g).sumOf { it.first }).coerceIn(0, 100)

    fun status(g: Goal): String = confidence(g).let { if (it >= 75) "on track" else if (it >= 50) "at risk" else "off track" }

    fun issues(): List<Issue> {
        val out = mutableListOf<Issue>()
        for (e in overloaded()) out += Issue("load:${e.id}", "overload", null, "${e.name} carries ${load(e)} days against a capacity of $CAPACITY")
        for (t in tasks.filter { it.owner == null }) out += Issue("owner:${t.id}", "unowned", t.goal, "\"${t.title}\" has no owner")
        for (g in goals.filter { !it.hasAlert }) out += Issue("alert:${g.id}", "no-alert", g.id, "\"${g.title}\" has no alert on its metric")
        for (e in engineers.filter { it.reviewWait > 2 }) out += Issue("review:${e.id}", "slow-review", null, "${e.name}'s reviews wait ${e.reviewWait} days (standard: 2)")
        return out
    }

    fun decide(decisionId: String, optionId: String): String {
        val d = decisions.find { it.id == decisionId } ?: return "unknown decision"
        if (d.chosen != null) return "already decided"
        val o = d.options.find { it.id == optionId } ?: return "unknown option"
        d.chosen = o.id
        val t = tasks.first { it.id == o.taskId }
        t.days += o.extraDays
        val msg = "Decided \"${d.question}\": ${o.label} (+${o.extraDays} days on \"${t.title}\"). Accepted risk: ${o.risk}"
        log += msg
        return msg
    }

    fun resolve(issueId: String): String {
        val issue = issues().find { it.id == issueId } ?: return "that issue is already resolved"
        val msg = when (issue.kind) {
            "overload" -> moveFromOverloaded(engineers.first { it.id == issueId.removePrefix("load:") })
            "unowned" -> assign(tasks.first { it.id == issueId.removePrefix("owner:") })
            "no-alert" -> {
                goals.first { it.id == issue.goal }.hasAlert = true
                "Added a p95 and error-budget alert for \"${goals.first { it.id == issue.goal }.title}\""
            }
            else -> {
                val e = engineers.first { it.id == issueId.removePrefix("review:") }
                e.reviewWait = 1
                "Paired ${e.name} with a second reviewer; reviews now wait 1 day"
            }
        }
        log += "Raised and led: ${issue.text}. $msg"
        return msg
    }

    private fun assign(t: Task): String {
        val e = leastLoaded() ?: return "no engineer available"
        if (load(e) + t.days > CAPACITY) return "No one has room for ${t.days} days: ${e.name} is the least loaded at ${load(e)}. Cut scope with product first."
        t.owner = e.id
        return "Assigned \"${t.title}\" to ${e.name} (now ${load(e)} of $CAPACITY days)"
    }

    private fun moveFromOverloaded(e: Engineer): String {
        for (t in tasks.filter { it.owner == e.id }.sortedByDescending { it.days }) {
            val to = leastLoaded(e.id) ?: continue
            if (load(to) + t.days <= CAPACITY) {
                t.owner = to.id
                return "Moved \"${t.title}\" (${t.days} days) from ${e.name} to ${to.name}; ${e.name} is at ${load(e)}, ${to.name} at ${load(to)}"
            }
        }
        return "No one has room to take work from ${e.name}. Escalate to product to cut scope or move the date."
    }

    fun facts(): String {
        val g = goals.joinToString("; ") { "${it.title}: ${confidence(it)} percent, ${status(it)}" }
        val o = overloaded().joinToString { "${it.name} ${load(it)} of $CAPACITY days" }.ifEmpty { "nobody" }
        val open = decisions.count { it.chosen == null }
        return "Goals on track: ${goals.count { status(it) == "on track" }} of ${goals.size}. Goals: $g. Over capacity: $o. Open decisions: $open. Open issues: ${issues().size}."
    }

    fun brief(): String {
        val worst = goals.minByOrNull { confidence(it) }!!
        val ov = overloaded()
        return "${goals.count { status(it) == "on track" }} of ${goals.size} goals are on track. " +
            "The weakest is \"${worst.title}\" at ${confidence(worst)} percent. " +
            "${decisions.count { it.chosen == null }} decisions are open and ${issues().size} issues need an owner" +
            if (ov.isEmpty()) "." else "; ${ov.joinToString { it.name }} ${if (ov.size == 1) "is" else "are"} over capacity."
    }
}

object Seed {
    fun plan(): Plan {
        val p = Plan()
        p.engineers += listOf(
            Engineer("ana", "Ana", 6, 1), Engineer("ben", "Ben", 6, 3), Engineer("chidi", "Chidi", 2, 1),
            Engineer("dara", "Dara", 2, 4), Engineer("eli", "Eli", 2, 1),
        )
        p.goals += listOf(
            Goal("g1", "Checkout p95 latency from 800 ms to 300 ms", true),
            Goal("g2", "Tenant data export for enterprise clients", false),
            Goal("g3", "Zero-downtime schema migrations", true),
            Goal("g4", "On-call pages from 22 to 8 per week", true),
        )
        p.tasks += listOf(
            Task("t1", "g1", "Profile the slow queries", "ana", 8),
            Task("t2", "g1", "Route reads to the replica", "ben", 18),
            Task("t3", "g1", "Cache pricing lookups", "chidi", 12),
            Task("t4", "g2", "Export job service", "dara", 20),
            Task("t5", "g2", "Audit log for exports", null, 10),
            Task("t6", "g2", "Stream large exports", "eli", 14),
            Task("t7", "g3", "Migration lint in CI", "chidi", 9),
            Task("t8", "g3", "Expand and contract playbook", "ana", 6),
            Task("t9", "g3", "Backfill tool", "ben", 15),
            Task("t10", "g4", "Alert triage and dedupe", "eli", 10),
            Task("t11", "g4", "Runbooks for the top 5 pages", "dara", 8),
        )
        p.decisions += listOf(
            Decision(
                "d1", "g2", "Export format: CSV only or CSV and Parquet?", listOf("product", "analytics"),
                listOf(
                    Option("a", "CSV only", 0, "analytics keeps converting files by hand", "t6"),
                    Option("b", "CSV and Parquet", 9, "the export team has no slack left", "t6"),
                ),
            ),
            Decision(
                "d2", "g3", "Backfill throttling: fixed rate or adaptive to database load?", listOf("analytics", "product"),
                listOf(
                    Option("a", "Fixed rate", 0, "a backfill can slow checkout at peak", "t9"),
                    Option("b", "Adaptive to load", 7, "more moving parts to monitor", "t9"),
                ),
            ),
            Decision(
                "d3", "g4", "Paging policy: customer-visible symptoms only, or keep every page and dedupe?", listOf("product", "design"),
                listOf(
                    Option("a", "Customer-visible symptoms only", 0, "internal failures surface on dashboards, not by page", "t10"),
                    Option("b", "Keep every page, dedupe", 5, "pages stay noisier for another quarter", "t10"),
                ),
            ),
        )
        return p
    }
}
