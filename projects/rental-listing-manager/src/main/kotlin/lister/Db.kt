package lister

import java.sql.Connection
import java.sql.DriverManager
import java.time.LocalDate

class Db(name: String = "lister") {
    private val conn: Connection = DriverManager.getConnection("jdbc:h2:mem:$name;DB_CLOSE_DELAY=-1")

    @Synchronized
    fun <T> tx(block: (Connection) -> T): T {
        conn.autoCommit = false
        try {
            val r = block(conn)
            conn.commit()
            return r
        } catch (e: Throwable) {
            conn.rollback()
            throw e
        }
    }

    fun init(today: LocalDate = LocalDate.now()) = tx { c ->
        c.createStatement().use { s ->
            s.execute(
                """
                CREATE TABLE partner(id BIGINT PRIMARY KEY, name VARCHAR(80) NOT NULL, api_key VARCHAR(40) NOT NULL UNIQUE);
                CREATE TABLE property(
                  id BIGINT AUTO_INCREMENT PRIMARY KEY, partner_id BIGINT NOT NULL REFERENCES partner(id),
                  name VARCHAR(80) NOT NULL, address VARCHAR(120) NOT NULL, city VARCHAR(60) NOT NULL,
                  state VARCHAR(2) NOT NULL, zip VARCHAR(10) NOT NULL);
                CREATE INDEX property_partner ON property(partner_id);
                CREATE TABLE listing(
                  id BIGINT AUTO_INCREMENT PRIMARY KEY, property_id BIGINT NOT NULL REFERENCES property(id),
                  unit_no VARCHAR(12) NOT NULL, beds INT NOT NULL, baths DOUBLE NOT NULL, sqft INT NOT NULL,
                  rent_cents BIGINT NOT NULL, available_on VARCHAR(10) NOT NULL, headline VARCHAR(80) NOT NULL,
                  description VARCHAR(2000) NOT NULL, status VARCHAR(12) NOT NULL, version INT NOT NULL,
                  updated_at VARCHAR(30) NOT NULL, UNIQUE(property_id, unit_no));
                CREATE INDEX listing_status ON listing(property_id, status);
                CREATE TABLE listing_event(
                  id BIGINT AUTO_INCREMENT PRIMARY KEY, listing_id BIGINT NOT NULL REFERENCES listing(id),
                  at VARCHAR(30) NOT NULL, actor VARCHAR(80) NOT NULL, action VARCHAR(20) NOT NULL, detail VARCHAR(300) NOT NULL);
                CREATE TABLE import_run(
                  idem_key VARCHAR(80) NOT NULL, partner_id BIGINT NOT NULL REFERENCES partner(id),
                  result VARCHAR(100000) NOT NULL, PRIMARY KEY(idem_key, partner_id));
                """.trimIndent(),
            )
        }
        c.prepareStatement("INSERT INTO partner VALUES(?,?,?)").use { p ->
            for ((id, n, k) in listOf(Triple(1L, "Harbor Row Management", "demo-key-harbor"), Triple(2L, "Pinecrest Residential", "demo-key-pinecrest"))) {
                p.setLong(1, id); p.setString(2, n); p.setString(3, k); p.addBatch()
            }
            p.executeBatch()
        }
        c.prepareStatement("INSERT INTO property(partner_id,name,address,city,state,zip) VALUES(?,?,?,?,?,?)").use { p ->
            val rows = listOf(
                listOf(1L, "Harbor Row Lofts", "410 Dock St", "Portland", "OR", "97209"),
                listOf(1L, "Alder Court", "88 Alder Ave", "Portland", "OR", "97214"),
                listOf(2L, "Pinecrest Commons", "1200 Pine Rd", "Boise", "ID", "83702"),
            )
            for (r in rows) { p.setLong(1, r[0] as Long); for (i in 1..5) p.setString(i + 1, r[i] as String); p.addBatch() }
            p.executeBatch()
        }
        val soon = today.plusDays(14).toString()
        val seed = listOf(
            Triple(1L, "101", Triple(1, 1.0, 640)) to Triple(189500L, "PUBLISHED", "Sunny one-bedroom near the waterfront"),
            Triple(1L, "102", Triple(2, 1.5, 900)) to Triple(245000L, "PUBLISHED", "Two bedrooms with in-unit laundry"),
            Triple(1L, "201", Triple(0, 1.0, 410)) to Triple(139900L, "DRAFT", "Studio"),
            Triple(1L, "202", Triple(1, 1.0, 655)) to Triple(192500L, "PAUSED", "Quiet one-bedroom on the second floor"),
            Triple(2L, "A1", Triple(2, 2.0, 980)) to Triple(268000L, "PUBLISHED", "Corner two-bedroom, steps from the park"),
            Triple(2L, "A2", Triple(1, 1.0, 700)) to Triple(205000L, "RENTED", "Renovated one-bedroom with balcony"),
            Triple(3L, "B1", Triple(3, 2.0, 1280)) to Triple(231000L, "PUBLISHED", "Three bedrooms close to downtown Boise"),
            Triple(3L, "B2", Triple(2, 1.0, 880)) to Triple(179000L, "DRAFT", ""),
        )
        c.prepareStatement(
            "INSERT INTO listing(property_id,unit_no,beds,baths,sqft,rent_cents,available_on,headline,description,status,version,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        ).use { p ->
            for ((a, b) in seed) {
                val (pid, unit, spec) = a
                val (beds, baths, sqft) = spec
                val (rent, status, head) = b
                p.setLong(1, pid); p.setString(2, unit); p.setInt(3, beds); p.setDouble(4, baths); p.setInt(5, sqft)
                p.setLong(6, rent); p.setString(7, soon); p.setString(8, head)
                p.setString(9, if (head.isBlank()) "" else "$head. Pets considered, parking available, tenant pays electricity; tours by appointment.")
                p.setString(10, status); p.setInt(11, 1); p.setString(12, java.time.Instant.now().toString())
                p.addBatch()
            }
            p.executeBatch()
        }
    }
}
