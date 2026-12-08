package orch

import com.fasterxml.jackson.databind.ObjectMapper
import java.time.LocalDate
import java.time.format.TextStyle
import java.util.Locale

private val countryNames = mapOf(
    "DE" to listOf("germany", "german", "berlin"),
    "FR" to listOf("france", "french", "paris", "lyon"),
    "BR" to listOf("brazil", "brazilian", "sao paulo", "são paulo"),
    "US" to listOf("united states", "usa", "austin", "denver"),
    "GB" to listOf("united kingdom", "uk", "england", "leeds", "london"),
    "JP" to listOf("japan", "tokyo"),
)
val supported = setOf("DE", "FR", "BR", "US", "GB")
private val defaultCurrency = mapOf("DE" to "EUR", "FR" to "EUR", "BR" to "BRL", "US" to "USD", "GB" to "GBP", "JP" to "JPY")
private val benefitCountries = setOf("DE", "FR", "US", "GB")

data class Extract(val country: String?, val workerType: String?, val startDate: String?, val monthly: Long?, val currency: String?)

fun ruleExtract(text: String, today: LocalDate = LocalDate.parse(Scenario.today)): Extract {
    val t = text.lowercase()
    val country = countryNames.entries.firstOrNull { (code, names) ->
        names.any { Regex("\\b" + Regex.escape(it) + "\\b").containsMatchIn(t) } || Regex("\\b${code.lowercase()}\\b").containsMatchIn(t)
    }?.key
    val type = if (Regex("contractor|freelanc|consultant").containsMatchIn(t)) "contractor" else "employee"
    val iso = Regex("(\\d{4}-\\d{2}-\\d{2})").find(t)?.groupValues?.get(1)
    val date = iso ?: Regex("(january|february|march|april|may|june|july|august|september|october|november|december)\\s+(\\d{1,2})").find(t)?.let {
        val month = java.time.Month.entries.first { m -> m.getDisplayName(TextStyle.FULL, Locale.ENGLISH).lowercase() == it.groupValues[1] }
        var d = LocalDate.of(today.year, month, it.groupValues[2].toInt())
        if (d.isBefore(today)) d = d.plusYears(1)
        d.toString()
    }
    val noDates = t.replace(Regex("\\d{4}-\\d{2}-\\d{2}"), " ")
    val money = Regex("([€$£]?)\\s?(\\d{1,3}(?:,\\d{3})+|\\d+(?:\\.\\d+)?)\\s?(k)?\\s?(eur|usd|gbp|brl|jpy)?").findAll(noDates)
        .firstOrNull { it.groupValues[1].isNotEmpty() || it.groupValues[3].isNotEmpty() || it.groupValues[4].isNotEmpty() || it.groupValues[2].replace(",", "").toDouble() >= 1000 }
    var amount: Long? = null
    var cur: String? = null
    if (money != null) {
        var v = money.groupValues[2].replace(",", "").toDouble()
        if (money.groupValues[3] == "k") v *= 1000
        amount = Math.round(v)
        cur = when (money.groupValues[1]) { "€" -> "EUR"; "$" -> "USD"; "£" -> "GBP"; else -> money.groupValues[4].uppercase().ifEmpty { null } }
    }
    return Extract(country, type, date, amount, cur ?: country?.let { defaultCurrency[it] })
}

fun checkExtract(model: Extract, rules: Extract): List<String> {
    val p = mutableListOf<String>()
    if (model.country != rules.country) p += "country ${model.country} is not the one named in the request (${rules.country})"
    if (model.workerType != rules.workerType) p += "worker type ${model.workerType} does not match the request (${rules.workerType})"
    if (model.startDate != rules.startDate) p += "start date ${model.startDate} does not match the request (${rules.startDate})"
    if (model.monthly != rules.monthly) p += "amount ${model.monthly} is not the number in the request (${rules.monthly})"
    return p
}

fun buildSteps(x: Extract, today: LocalDate = LocalDate.parse(Scenario.today)): List<PlanStep> {
    val steps = mutableListOf<PlanStep>()
    val country = x.country!!
    val start = LocalDate.parse(x.startDate!!)
    fun add(provider: String, action: String, gate: String?) { steps += PlanStep(steps.size + 1, provider, action, gate) }
    val late = start.isBefore(today.plusDays(14))
    val bigPay = (x.monthly ?: 0) > 20000
    if (x.workerType == "contractor") {
        val risky = country in setOf("DE", "FR")
        add("in-house", "Classification check", if (risky) "Human review: contractor status is easy to get wrong in $country" else null)
        add("bankway", "Set up contractor payout in ${x.currency}", if (bigPay) "Finance approval: amount over 20,000 a month" else null)
    } else {
        add("in-house", "Contract and right-to-work check", if (country == "BR") "Human review: employer of record needs a local entity in BR" else null)
        add("payrolla", "Create employee and payroll schedule", if (late) "Start is inside the 14-day provider lead time; ask for a rush" else null)
        if (country in benefitCountries) add("benefix", "Enrol in health cover from ${x.startDate}", null)
        else add("in-house", "No benefits provider covers $country", "Human review: arrange cover by hand")
        add("bankway", "Open payout account for the first pay run", if (bigPay) "Finance approval: amount over 20,000 a month" else null)
    }
    return steps
}

class Planner(private val llm: Llm, private val mapper: ObjectMapper) {
    private val system =
        "Extract a hire request. Reply with one JSON object only: " +
            "{\"country\":\"ISO-2\",\"workerType\":\"employee|contractor\",\"startDate\":\"YYYY-MM-DD\",\"monthly\":<integer whole currency units>,\"currency\":\"ISO-4217\"}"

    fun plan(text: String, visitor: String, useModel: Boolean = true): Plan {
        val rules = ruleExtract(text)
        var source = "offline rules"
        var tier = "offline"
        var label = "Read by fixed rules, no model."
        val problems = mutableListOf<String>()
        var x = rules
        if (useModel) {
            val r = llm.chat(system, text, visitor, 90)
            val j = r?.let { extractJson(mapper, it.text) }
            if (r == null) problems += "model gateway did not answer; used fixed rules"
            else if (j == null) { problems += "model answer was not JSON; used fixed rules"; tier = r.tier; label = r.label }
            else {
                val m = Extract(
                    j.path("country").asText(null), j.path("workerType").asText(null), j.path("startDate").asText(null),
                    if (j.path("monthly").isNumber) j.path("monthly").asLong() else null, j.path("currency").asText(null),
                )
                val bad = checkExtract(m, rules)
                tier = r.tier; label = r.label
                if (bad.isEmpty()) { x = m; source = "model, checked against the text" }
                else problems += bad.map { "model: $it" } + "used fixed rules instead"
            }
        }
        val fail = when {
            x.country == null -> "no country found in the request"
            x.country !in supported -> "no provider in this platform covers ${x.country}"
            x.startDate == null -> "no start date found (write 2027-01-05 or January 5)"
            x.monthly == null -> "no monthly amount found"
            else -> null
        }
        if (fail != null) return Plan(text, false, fail, x.country, x.workerType, x.startDate, x.monthly, x.currency, emptyList(), source, tier, label, problems)
        return Plan(text, true, null, x.country, x.workerType, x.startDate, x.monthly, x.currency, buildSteps(x), source, tier, label, problems)
    }
}
