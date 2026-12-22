package books

/** Invented restaurant group and invented month. */
object Sample {
    const val MONTH = "2026-11"
    const val AS_OF = "2026-11-30"

    val accounts = listOf(
        Triple("bank", "Operating bank account", "asset"),
        Triple("card_clearing", "Card sales not yet paid out", "asset"),
        Triple("in_transit", "Payouts on the way to the bank", "asset"),
        Triple("opening", "Balance brought forward", "equity"),
        Triple("sales", "Food and drink sales", "income"),
        Triple("sales_tax", "Sales tax owed", "liability"),
        Triple("tips", "Tips owed to staff", "liability"),
        Triple("payroll_owed", "Payroll owed", "liability"),
        Triple("card_fees", "Card processing fees", "expense"),
        Triple("chargebacks", "Chargebacks", "expense"),
        Triple("wages", "Wages", "expense"),
        Triple("food", "Food and beverage purchases", "expense"),
        Triple("utilities", "Utilities", "expense"),
        Triple("rent", "Rent", "expense"),
        Triple("supplies", "Supplies", "expense"),
        Triple("repairs", "Repairs and maintenance", "expense"),
        Triple("uncategorized", "Waiting for a category", "expense"),
    )

    val categories = listOf("food", "utilities", "rent", "supplies", "repairs")

    private val vendors = mapOf(
        "food" to listOf("NORTHSIDE PRODUCE", "HARBOR SEAFOOD SUPPLY", "GOLDEN GRAIN BAKERY", "VALLEY DAIRY FOODS", "PRIME MEAT PURVEYORS"),
        "utilities" to listOf("CITY WATER UTILITY", "METRO ELECTRIC POWER", "COASTAL GAS UTILITY", "FIBERLINE INTERNET", "METRO ELECTRIC POWER"),
        "rent" to listOf("HARBOR STREET PROPERTIES RENT", "MILL ROAD HOLDINGS LEASE", "HARBOR STREET PROPERTIES RENT", "MILL ROAD HOLDINGS LEASE", "MILL ROAD HOLDINGS RENT"),
        "supplies" to listOf("RESTAURANT PAPER GOODS", "CLEANPRO JANITORIAL SUPPLY", "KITCHEN WARES DEPOT", "TABLETOP LINEN SUPPLY", "CORNER HARDWARE"),
        "repairs" to listOf("COOLTECH REFRIGERATION REPAIR", "APEX PLUMBING SERVICE", "HOODVENT MAINTENANCE SERVICE", "CORNER HARDWARE", "APEX PLUMBING SERVICE"),
    )

    private fun lines(prefix: String, rounds: IntRange) = vendors.flatMap { (account, names) ->
        rounds.flatMap { r -> names.map { Example("$prefix $it ${1000 + r * 37}", account) } }
    }

    val training = lines("ACH DEBIT", 0..1)
    /** Parts bought from repair firms are booked as supplies, which a model trained on vendor names cannot see. */
    private val partsFromRepairFirms = listOf(
        "COOLTECH REFRIGERATION REPAIR", "APEX PLUMBING SERVICE", "HOODVENT MAINTENANCE SERVICE",
    ).map { Example("CARD PURCHASE $it PARTS", "supplies") }

    val heldOut = lines("CARD PURCHASE", 2..3) + partsFromRepairFirms

    private fun rec(vararg pairs: Pair<String, Any>) = linkedMapOf(*pairs)
    private fun day(d: Int) = "2026-11-%02d".format(d)

    private val salesDays = listOf(
        Triple(3, "Harbor Street", 482_150L), Triple(3, "Mill Road", 317_400L),
        Triple(10, "Harbor Street", 505_925L), Triple(10, "Mill Road", 298_860L),
        Triple(17, "Harbor Street", 461_300L), Triple(17, "Mill Road", 333_120L),
        Triple(24, "Harbor Street", 612_480L), Triple(24, "Mill Road", 402_775L),
    )

    private fun tax(sales: Long) = sales * 8 / 100
    private fun tip(sales: Long) = sales * 15 / 100
    private fun gross(sales: Long) = sales + tax(sales) + tip(sales)
    private fun fee(sales: Long) = gross(sales) * 26 / 1000
    fun net(sales: Long) = gross(sales) - fee(sales)

    private fun ref(d: Int, location: String) = "${location.first()}${"%02d".format(d)}"

    private val pos = salesDays.map { (d, location, sales) ->
        Feed("pos", "POS-${ref(d, location)}", rec("date" to day(d), "location" to location, "salesCents" to sales, "taxCents" to tax(sales), "tipCents" to tip(sales)))
    }

    private val payouts = salesDays.map { (d, location, sales) ->
        Feed("processor", "PO-${ref(d, location)}", rec("date" to day(d + 1), "location" to location, "grossCents" to gross(sales), "feeCents" to fee(sales)))
    }

    private fun bank(id: String, d: Int, description: String, cents: Long) =
        Feed("bank", id, rec("date" to day(d), "description" to description, "amountCents" to cents))

    private val deposits = salesDays.map { (d, location, sales) ->
        val short = if (d == 17 && location == "Mill Road") 4_250L else 0L
        bank("BNK-DEP-${ref(d, location)}", d + 2, "CARDPAY PAYOUT ${location.uppercase()}", net(sales) - short)
    }

    const val LATE_DEPOSIT = "BNK-DEP-H24"

    private val payroll = listOf(
        Feed("payroll", "RUN-1113", rec("date" to day(13), "wagesCents" to 684_000L, "tipCents" to 240_000L)),
        Feed("payroll", "RUN-1127", rec("date" to day(27), "wagesCents" to 701_500L, "tipCents" to 265_000L)),
    )

    private val spending = listOf(
        bank("BNK-7001", 2, "ACH DEBIT HARBOR STREET PROPERTIES RENT", -620_000),
        bank("BNK-7002", 2, "ACH DEBIT MILL ROAD HOLDINGS LEASE", -410_000),
        bank("BNK-7003", 5, "ACH DEBIT NORTHSIDE PRODUCE 4471", -184_235),
        bank("BNK-7004", 9, "ACH DEBIT METRO ELECTRIC POWER", -96_410),
        bank("BNK-7005", 12, "ACH DEBIT HARBOR SEAFOOD SUPPLY", -229_980),
        bank("BNK-7006", 16, "CARD PURCHASE CORNER HARDWARE 0032", -13_862),
        bank("BNK-7007", 19, "ACH DEBIT VALLEY DAIRY FOODS", -74_615),
        bank("BNK-7008", 20, "ACH DEBIT PRIME MEAT PURVEYORS", -198_750),
        bank("BNK-7009", 21, "ACH DEBIT PRIME MEAT PURVEYORS", -198_750),
        bank("BNK-7010", 13, "ACH DEBIT PAYROLL RUN", -924_000),
        bank("BNK-7011", 27, "ACH DEBIT PAYROLL RUN", -966_500),
    )

    val allFeeds: List<Feed> = pos + payouts + payroll + deposits + spending
    val firstDelivery: List<Feed> = allFeeds.filter { it.id != LATE_DEPOSIT }
    val lateDeposit: Feed = allFeeds.single { it.id == LATE_DEPOSIT }
}
