package lister

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import com.fasterxml.jackson.module.kotlin.readValue
import java.sql.Connection
import java.sql.ResultSet
import java.time.Instant
import java.time.LocalDate

class ListingService(private val db: Db, private val today: () -> LocalDate = { LocalDate.now() }) {
    private val mapper = jacksonObjectMapper()

    private val select = """
        SELECT l.id, l.property_id, p.name AS pname, l.unit_no, l.beds, l.baths, l.sqft, l.rent_cents, l.available_on,
               l.headline, l.description, l.status, l.version, l.updated_at
        FROM listing l JOIN property p ON p.id = l.property_id
    """.trimIndent()

    private fun row(r: ResultSet) = Listing(
        r.getLong("id"), r.getLong("property_id"), r.getString("pname"), r.getString("unit_no"), r.getInt("beds"),
        r.getDouble("baths"), r.getInt("sqft"), r.getLong("rent_cents"), r.getString("available_on"), r.getString("headline"),
        r.getString("description"), r.getString("status"), r.getInt("version"), r.getString("updated_at"),
    )

    fun partnerByKey(key: String?): Partner = db.tx { c ->
        c.prepareStatement("SELECT id, name FROM partner WHERE api_key = ?").use { p ->
            p.setString(1, key ?: "")
            p.executeQuery().use { if (it.next()) Partner(it.getLong(1), it.getString(2)) else throw Unauthorized() }
        }
    }

    fun partners(): List<Map<String, Any>> = db.tx { c ->
        c.createStatement().use { s ->
            s.executeQuery("SELECT id, name, api_key FROM partner ORDER BY id").use {
                buildList { while (it.next()) add(mapOf("id" to it.getLong(1), "name" to it.getString(2), "apiKey" to it.getString(3))) }
            }
        }
    }

    fun properties(pid: Long): List<PropertyOut> = db.tx { c ->
        val counts = HashMap<Long, MutableMap<String, Int>>()
        c.prepareStatement(
            "SELECT l.property_id, l.status, COUNT(*) FROM listing l JOIN property p ON p.id = l.property_id WHERE p.partner_id = ? GROUP BY l.property_id, l.status",
        ).use { s ->
            s.setLong(1, pid)
            s.executeQuery().use { while (it.next()) counts.getOrPut(it.getLong(1)) { linkedMapOf() }[it.getString(2)] = it.getInt(3) }
        }
        c.prepareStatement("SELECT id, name, address, city, state, zip FROM property WHERE partner_id = ? ORDER BY id").use { s ->
            s.setLong(1, pid)
            s.executeQuery().use {
                buildList {
                    while (it.next()) add(
                        PropertyOut(it.getLong(1), it.getString(2), it.getString(3), it.getString(4), it.getString(5), it.getString(6), counts[it.getLong(1)] ?: emptyMap()),
                    )
                }
            }
        }
    }

    fun createProperty(pid: Long, i: PropertyIn): PropertyOut {
        val errs = buildList {
            if (i.name.isBlank() || i.name.length > 80) add(FieldError("name", "1 to 80 characters"))
            if (i.address.isBlank()) add(FieldError("address", "required"))
            if (i.city.isBlank()) add(FieldError("city", "required"))
            if (!Regex("[A-Z]{2}").matches(i.state)) add(FieldError("state", "two capital letters"))
            if (!Regex("\\d{5}").matches(i.zip)) add(FieldError("zip", "five digits"))
        }
        if (errs.isNotEmpty()) throw Invalid(errs)
        val id = db.tx { c ->
            c.prepareStatement("INSERT INTO property(partner_id,name,address,city,state,zip) VALUES(?,?,?,?,?,?)", java.sql.Statement.RETURN_GENERATED_KEYS).use { p ->
                p.setLong(1, pid); p.setString(2, i.name); p.setString(3, i.address); p.setString(4, i.city); p.setString(5, i.state); p.setString(6, i.zip)
                p.executeUpdate()
                p.generatedKeys.use { it.next(); it.getLong(1) }
            }
        }
        return properties(pid).first { it.id == id }
    }

    fun list(pid: Long, status: String?, q: String?, propertyId: Long?, page: Int, size: Int): Page {
        val where = StringBuilder(" WHERE p.partner_id = ?")
        val args = mutableListOf<Any>(pid)
        if (!status.isNullOrBlank()) { where.append(" AND l.status = ?"); args += status.uppercase() }
        if (propertyId != null) { where.append(" AND l.property_id = ?"); args += propertyId }
        if (!q.isNullOrBlank()) {
            where.append(" AND (LOWER(l.headline) LIKE ? OR LOWER(l.unit_no) LIKE ? OR LOWER(p.name) LIKE ?)")
            val like = "%" + q.lowercase().trim() + "%"
            args += like; args += like; args += like
        }
        val sz = size.coerceIn(1, 50)
        val pg = page.coerceAtLeast(0)
        return db.tx { c ->
            val total = c.prepareStatement("SELECT COUNT(*) FROM listing l JOIN property p ON p.id = l.property_id$where").use { s ->
                args.forEachIndexed { i, a -> s.setObject(i + 1, a) }
                s.executeQuery().use { it.next(); it.getInt(1) }
            }
            val items = c.prepareStatement("$select$where ORDER BY l.id LIMIT ? OFFSET ?").use { s ->
                args.forEachIndexed { i, a -> s.setObject(i + 1, a) }
                s.setInt(args.size + 1, sz); s.setInt(args.size + 2, pg * sz)
                s.executeQuery().use { buildList { while (it.next()) add(row(it)) } }
            }
            Page(items, total, pg, sz)
        }
    }

    private fun find(c: Connection, pid: Long, id: Long): Listing =
        c.prepareStatement("$select WHERE l.id = ? AND p.partner_id = ?").use { s ->
            s.setLong(1, id); s.setLong(2, pid)
            s.executeQuery().use { if (it.next()) row(it) else throw NotFound("listing $id not found") }
        }

    fun get(pid: Long, id: Long): Listing = db.tx { find(it, pid, id) }

    private fun record(c: Connection, id: Long, actor: String, action: String, detail: String) {
        c.prepareStatement("INSERT INTO listing_event(listing_id,at,actor,action,detail) VALUES(?,?,?,?,?)").use { s ->
            s.setLong(1, id); s.setString(2, Instant.now().toString()); s.setString(3, actor); s.setString(4, action); s.setString(5, detail.take(300))
            s.executeUpdate()
        }
    }

    private fun ownsProperty(c: Connection, pid: Long, propertyId: Long) {
        c.prepareStatement("SELECT 1 FROM property WHERE id = ? AND partner_id = ?").use { s ->
            s.setLong(1, propertyId); s.setLong(2, pid)
            s.executeQuery().use { if (!it.next()) throw NotFound("property $propertyId not found") }
        }
    }

    private fun insert(c: Connection, pid: Long, actor: String, i: ListingIn): Long {
        val errs = Rules.draft(i)
        if (errs.isNotEmpty()) throw Invalid(errs)
        ownsProperty(c, pid, i.propertyId)
        try {
            val id = c.prepareStatement(
                "INSERT INTO listing(property_id,unit_no,beds,baths,sqft,rent_cents,available_on,headline,description,status,version,updated_at) VALUES(?,?,?,?,?,?,?,?,?,'DRAFT',1,?)",
                java.sql.Statement.RETURN_GENERATED_KEYS,
            ).use { s ->
                s.setLong(1, i.propertyId); s.setString(2, i.unitNo.trim()); s.setInt(3, i.beds); s.setDouble(4, i.baths); s.setInt(5, i.sqft)
                s.setLong(6, i.rentCents); s.setString(7, i.availableOn); s.setString(8, i.headline.trim()); s.setString(9, i.description.trim())
                s.setString(10, Instant.now().toString())
                s.executeUpdate()
                s.generatedKeys.use { it.next(); it.getLong(1) }
            }
            record(c, id, actor, "create", "unit ${i.unitNo}")
            return id
        } catch (e: java.sql.SQLException) {
            if (e.sqlState?.startsWith("23") == true) throw Conflict("unit ${i.unitNo} already exists on this property")
            throw e
        }
    }

    fun create(p: Partner, i: ListingIn): Listing = db.tx { c -> find(c, p.id, insert(c, p.id, p.name, i)) }

    fun update(p: Partner, id: Long, i: ListingIn, version: Int): Listing = db.tx { c ->
        val cur = find(c, p.id, id)
        if (cur.status == "RENTED") throw Conflict("a rented listing is read-only; reopen it first")
        val errs = Rules.draft(i) + if (cur.status == "PUBLISHED") Rules.publish(i, today()) else emptyList()
        if (errs.isNotEmpty()) throw Invalid(errs)
        if (i.propertyId != cur.propertyId) throw Invalid(listOf(FieldError("propertyId", "a listing cannot move to another property")))
        val n = try {
            c.prepareStatement(
                "UPDATE listing SET unit_no=?, beds=?, baths=?, sqft=?, rent_cents=?, available_on=?, headline=?, description=?, version=version+1, updated_at=? WHERE id=? AND version=?",
            ).use { s ->
                s.setString(1, i.unitNo.trim()); s.setInt(2, i.beds); s.setDouble(3, i.baths); s.setInt(4, i.sqft); s.setLong(5, i.rentCents)
                s.setString(6, i.availableOn); s.setString(7, i.headline.trim()); s.setString(8, i.description.trim()); s.setString(9, Instant.now().toString())
                s.setLong(10, id); s.setInt(11, version)
                s.executeUpdate()
            }
        } catch (e: java.sql.SQLException) {
            if (e.sqlState?.startsWith("23") == true) throw Conflict("unit ${i.unitNo} already exists on this property")
            throw e
        }
        if (n == 0) throw Stale(cur.version)
        val changed = listOf(
            "rent" to (cur.rentCents != i.rentCents), "headline" to (cur.headline != i.headline.trim()), "description" to (cur.description != i.description.trim()),
            "available" to (cur.availableOn != i.availableOn), "unit" to (cur.unitNo != i.unitNo.trim()),
            "size" to (cur.beds != i.beds || cur.baths != i.baths || cur.sqft != i.sqft),
        ).filter { it.second }.joinToString(",") { it.first }
        record(c, id, p.name, "edit", changed.ifEmpty { "no field changed" })
        find(c, p.id, id)
    }

    fun transition(p: Partner, id: Long, action: String, version: Int): Listing = db.tx { c ->
        val (from, to) = Rules.transitions[action] ?: throw NotFound("unknown action $action")
        val cur = find(c, p.id, id)
        if (cur.version != version) throw Stale(cur.version)
        if (cur.status !in from) throw Conflict("cannot $action a ${cur.status} listing")
        if (action == "publish") {
            val errs = Rules.publish(
                ListingIn(cur.propertyId, cur.unitNo, cur.beds, cur.baths, cur.sqft, cur.rentCents, cur.availableOn, cur.headline, cur.description), today(),
            )
            if (errs.isNotEmpty()) throw Invalid(errs)
        }
        val n = c.prepareStatement("UPDATE listing SET status=?, version=version+1, updated_at=? WHERE id=? AND version=?").use { s ->
            s.setString(1, to); s.setString(2, Instant.now().toString()); s.setLong(3, id); s.setInt(4, version)
            s.executeUpdate()
        }
        if (n == 0) throw Stale(cur.version)
        record(c, id, p.name, action, "${cur.status} to $to")
        find(c, p.id, id)
    }

    fun events(pid: Long, id: Long): List<ListingEvent> = db.tx { c ->
        find(c, pid, id)
        c.prepareStatement("SELECT at, actor, action, detail FROM listing_event WHERE listing_id = ? ORDER BY id DESC").use { s ->
            s.setLong(1, id)
            s.executeQuery().use { buildList { while (it.next()) add(ListingEvent(it.getString(1), it.getString(2), it.getString(3), it.getString(4))) } }
        }
    }

    fun importCsv(p: Partner, key: String, csv: String): ImportResult {
        if (key.isBlank() || key.length > 80) throw Invalid(listOf(FieldError("Idempotency-Key", "required, 80 characters at most")))
        val prior = db.tx { c ->
            c.prepareStatement("SELECT result FROM import_run WHERE idem_key = ? AND partner_id = ?").use { s ->
                s.setString(1, key); s.setLong(2, p.id)
                s.executeQuery().use { if (it.next()) it.getString(1) else null }
            }
        }
        if (prior != null) return mapper.readValue<ImportResult>(prior).copy(replayed = true)
        val lines = csv.lines().map { it.trim() }.filter { it.isNotEmpty() }
        val header = lines.firstOrNull()?.split(",")?.map { it.trim() } ?: throw Invalid(listOf(FieldError("csv", "empty")))
        val need = listOf("property_id", "unit_no", "beds", "baths", "sqft", "rent", "available_on", "headline")
        val missing = need.filter { it !in header }
        if (missing.isNotEmpty()) throw Invalid(missing.map { FieldError("csv", "missing column $it") })
        if (lines.size > 201) throw Invalid(listOf(FieldError("csv", "200 rows at most")))
        val result = db.tx { c ->
            val rows = lines.drop(1).mapIndexed { idx, line ->
                val cells = line.split(",").map { it.trim() }
                val m = header.zip(cells).toMap()
                val parsed = runCatching {
                    ListingIn(
                        m.getValue("property_id").toLong(), m.getValue("unit_no"), m.getValue("beds").toInt(), m.getValue("baths").toDouble(),
                        m.getValue("sqft").toInt(), Math.round(m.getValue("rent").toDouble() * 100), m.getValue("available_on"), m.getValue("headline"),
                    )
                }
                if (parsed.isFailure) {
                    RowResult(idx + 1, false, null, listOf(FieldError("row", "could not read a number in this row")))
                } else {
                    c.createStatement().use { it.execute("SAVEPOINT r$idx") }
                    try {
                        RowResult(idx + 1, true, insert(c, p.id, p.name, parsed.getOrThrow()), emptyList())
                    } catch (e: ApiError) {
                        c.createStatement().use { it.execute("ROLLBACK TO SAVEPOINT r$idx") }
                        RowResult(idx + 1, false, null, e.errors.ifEmpty { listOf(FieldError("row", e.message ?: "rejected")) })
                    }
                }
            }
            val res = ImportResult(rows.count { it.ok }, rows.count { !it.ok }, rows)
            c.prepareStatement("INSERT INTO import_run VALUES(?,?,?)").use { s ->
                s.setString(1, key); s.setLong(2, p.id); s.setString(3, mapper.writeValueAsString(res)); s.executeUpdate()
            }
            res
        }
        return result
    }
}
