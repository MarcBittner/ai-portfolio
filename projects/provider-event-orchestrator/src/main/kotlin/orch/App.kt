package orch

import com.fasterxml.jackson.databind.ObjectMapper
import jakarta.servlet.http.HttpServletRequest
import org.springframework.boot.autoconfigure.SpringBootApplication
import org.springframework.boot.runApplication
import org.springframework.context.annotation.Bean
import org.springframework.http.HttpStatus
import org.springframework.web.bind.annotation.*
import org.springframework.web.server.ResponseStatusException

@SpringBootApplication
class App {
    @Bean
    fun llm(mapper: ObjectMapper): Llm = GatewayLlm(System.getenv("LLM_GATEWAY_URL"), mapper)
}

fun main(args: Array<String>) {
    runApplication<App>(*args)
}

data class PlanReq(val text: String = "", val model: Boolean = true)
data class ProposeReq(val discrepancyId: String = "", val mode: String = "model")
data class DecideReq(val proposalId: String = "", val approve: Boolean = true)

@RestController
class Api(private val llm: Llm, private val mapper: ObjectMapper) {
    private val audit = Audit()
    private var ingest: Ingest? = null
    private var replay: ReplayResult? = null
    private var discrepancies: List<Discrepancy> = emptyList()
    private val proposals = linkedMapOf<String, Proposal>()

    private fun visitor(r: HttpServletRequest) = r.getHeader("x-forwarded-for")?.substringBefore(',')?.trim() ?: r.remoteAddr

    @GetMapping("/health")
    fun health() = mapOf("ok" to true)

    @GetMapping("/api/scenario")
    fun scenario() = mapOf("providers" to Scenario.providers, "ledger" to Scenario.ledger, "events" to Scenario.events.size, "calls" to Scenario.calls.size, "today" to Scenario.today)

    @PostMapping("/api/plan")
    fun plan(@RequestBody req: PlanReq, r: HttpServletRequest): Plan {
        if (req.text.isBlank() || req.text.length > 400) throw ResponseStatusException(HttpStatus.BAD_REQUEST, "request text must be 1-400 characters")
        return Planner(llm, mapper).plan(req.text, visitor(r), req.model)
    }

    @Synchronized
    @PostMapping("/api/replay")
    fun replay(): Map<String, Any?> {
        val ing = Ingest()
        replay = ing.run()
        ingest = ing
        discrepancies = reconcile(ing)
        proposals.clear()
        return mapOf("replay" to replay, "discrepancies" to discrepancies, "quarantinedMemos" to ing.quarantinedMemos)
    }

    @Synchronized
    @PostMapping("/api/propose")
    fun propose(@RequestBody req: ProposeReq, r: HttpServletRequest): Proposal {
        val d = discrepancies.firstOrNull { it.id == req.discrepancyId } ?: throw ResponseStatusException(HttpStatus.NOT_FOUND, "run the replay first")
        if (req.mode !in setOf("model", "bad", "offline")) throw ResponseStatusException(HttpStatus.BAD_REQUEST, "mode must be model, bad or offline")
        val p = Proposer(llm, mapper).propose(d, req.mode, visitor(r), "P${proposals.size + 1}")
        proposals[p.id] = p
        return p
    }

    @Synchronized
    @PostMapping("/api/decide")
    fun decide(@RequestBody req: DecideReq): Map<String, Any?> {
        val p = proposals[req.proposalId] ?: throw ResponseStatusException(HttpStatus.NOT_FOUND, "unknown proposal")
        if (p.status != "pending") throw ResponseStatusException(HttpStatus.CONFLICT, "already ${p.status}")
        val eff = p.replacedBy ?: p
        p.status = if (req.approve) "approved" else "declined"
        val e = audit.add("${p.status} ${eff.action}${eff.amount?.let { " $it" } ?: ""} for ${p.discrepancyId} (source: ${eff.source})")
        return mapOf("status" to p.status, "audit" to e)
    }

    @GetMapping("/api/audit")
    fun audit() = mapOf("entries" to audit.all(), "intact" to audit.intact())

    @GetMapping("/api/eval")
    fun eval() = runEval(mapper)
}
