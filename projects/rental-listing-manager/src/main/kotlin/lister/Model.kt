package lister

import java.time.LocalDate

data class Partner(val id: Long, val name: String)

data class PropertyIn(val name: String = "", val address: String = "", val city: String = "", val state: String = "", val zip: String = "")
data class PropertyOut(
    val id: Long, val name: String, val address: String, val city: String, val state: String, val zip: String,
    val counts: Map<String, Int>,
)

data class ListingIn(
    val propertyId: Long = 0,
    val unitNo: String = "",
    val beds: Int = 0,
    val baths: Double = 1.0,
    val sqft: Int = 0,
    val rentCents: Long = 0,
    val availableOn: String = "",
    val headline: String = "",
    val description: String = "",
)

data class Listing(
    val id: Long, val propertyId: Long, val propertyName: String, val unitNo: String, val beds: Int, val baths: Double,
    val sqft: Int, val rentCents: Long, val availableOn: String, val headline: String, val description: String,
    val status: String, val version: Int, val updatedAt: String,
)

data class Page(val items: List<Listing>, val total: Int, val page: Int, val size: Int)
data class ListingEvent(val at: String, val actor: String, val action: String, val detail: String)
data class FieldError(val field: String, val message: String)
data class RowResult(val row: Int, val ok: Boolean, val listingId: Long?, val errors: List<FieldError>)
data class ImportResult(val created: Int, val rejected: Int, val rows: List<RowResult>, val replayed: Boolean = false)

sealed class ApiError(val status: Int, message: String, val errors: List<FieldError> = emptyList()) : RuntimeException(message)
class Invalid(errors: List<FieldError>) : ApiError(422, "validation failed", errors)
class Stale(current: Int) : ApiError(409, "stale version; current is $current")
class Conflict(message: String) : ApiError(409, message)
class NotFound(message: String = "not found") : ApiError(404, message)
class Unauthorized : ApiError(401, "unknown api key")

object Rules {
    const val MIN_RENT = 30_000L
    const val MAX_RENT = 5_000_000L

    fun draft(i: ListingIn): List<FieldError> = buildList {
        if (i.unitNo.isBlank() || i.unitNo.length > 12) add(FieldError("unitNo", "1 to 12 characters"))
        if (i.beds !in 0..10) add(FieldError("beds", "0 to 10"))
        if (i.baths < 0 || i.baths > 10 || (i.baths * 2) % 1.0 != 0.0) add(FieldError("baths", "0 to 10 in half steps"))
        if (i.sqft < 0 || i.sqft > 10_000) add(FieldError("sqft", "0 to 10000"))
        if (i.rentCents < 0 || i.rentCents > MAX_RENT) add(FieldError("rentCents", "rent out of range"))
        if (i.headline.length > 80) add(FieldError("headline", "80 characters at most"))
        if (i.availableOn.isNotBlank() && runCatching { LocalDate.parse(i.availableOn) }.isFailure) {
            add(FieldError("availableOn", "use YYYY-MM-DD"))
        }
    }

    fun publish(i: ListingIn, today: LocalDate): List<FieldError> = buildList {
        if (i.headline.trim().length < 10) add(FieldError("headline", "10 to 80 characters to publish"))
        if (i.description.trim().length < 40) add(FieldError("description", "at least 40 characters to publish"))
        if (i.rentCents < MIN_RENT) add(FieldError("rentCents", "rent must be at least ${MIN_RENT / 100} dollars to publish"))
        if (i.sqft < 100) add(FieldError("sqft", "at least 100 sq ft to publish"))
        val d = runCatching { LocalDate.parse(i.availableOn) }.getOrNull()
        if (d == null) add(FieldError("availableOn", "a move-in date is required to publish"))
        else if (d.isBefore(today.minusDays(30)) || d.isAfter(today.plusDays(365))) {
            add(FieldError("availableOn", "move-in date must be within the last 30 days and the next year"))
        }
    }

    val transitions = mapOf(
        "publish" to (setOf("DRAFT", "PAUSED") to "PUBLISHED"),
        "pause" to (setOf("PUBLISHED") to "PAUSED"),
        "rent" to (setOf("PUBLISHED", "PAUSED") to "RENTED"),
        "reopen" to (setOf("RENTED") to "DRAFT"),
    )
}
