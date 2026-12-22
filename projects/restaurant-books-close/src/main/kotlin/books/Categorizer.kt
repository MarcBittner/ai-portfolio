package books

import kotlin.math.ln

data class Example(val description: String, val account: String)

data class Guess(val account: String, val confidence: Double)

data class AccountAccuracy(val account: String, val tested: Int, val suggested: Int, val correct: Int, val autoPost: Boolean)

const val CONFIDENCE_FLOOR = 0.80
const val PRECISION_BAR = 0.95
const val MIN_EVIDENCE = 5

private val words = Regex("[a-z]{3,}")

/** Naive Bayes over the words in a bank description. Small on purpose: the gate around it is the point. */
class Categorizer(examples: List<Example>) {
    private val byAccount = examples.groupBy { it.account }
    private val counts = byAccount.mapValues { (_, list) -> list.flatMap { tokens(it.description) }.groupingBy { it }.eachCount() }
    private val vocabulary = counts.values.flatMap { it.keys }.toSet()

    fun guess(description: String): Guess? {
        val known = tokens(description).filter { it in vocabulary }
        if (known.isEmpty()) return null
        val scores = counts.mapValues { (account, c) ->
            val total = c.values.sum() + vocabulary.size * 0.1
            ln(byAccount.getValue(account).size.toDouble()) + known.sumOf { ln(((c[it] ?: 0) + 0.1) / total) }
        }
        val top = scores.maxBy { it.value }
        val confidence = 1 / scores.values.sumOf { kotlin.math.exp(it - top.value) }
        return Guess(top.key, confidence)
    }

    private fun tokens(text: String) = words.findAll(text.lowercase()).map { it.value }.toList()
}

/** An account may be posted without a person only if its suggestions were right often enough on lines the model never saw. */
fun evaluate(training: List<Example>, heldOut: List<Example>): List<AccountAccuracy> {
    val model = Categorizer(training)
    val results = heldOut.map { it.account to model.guess(it.description) }
    return training.map { it.account }.distinct().sorted().map { account ->
        val suggested = results.filter { (_, g) -> g != null && g.account == account && g.confidence >= CONFIDENCE_FLOOR }
        val correct = suggested.count { it.first == account }
        val passes = suggested.size >= MIN_EVIDENCE && correct.toDouble() / suggested.size >= PRECISION_BAR
        AccountAccuracy(account, results.count { it.first == account }, suggested.size, correct, passes)
    }
}
