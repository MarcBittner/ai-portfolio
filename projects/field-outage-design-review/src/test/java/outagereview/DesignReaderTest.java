package outagereview;

import static outagereview.Assertions.assertContains;
import static outagereview.Assertions.assertEquals;
import static outagereview.Assertions.assertFalse;
import static outagereview.Assertions.assertThrows;
import static outagereview.Assertions.assertTrue;

class DesignReaderTest {
    private final Files3 probes = Fixtures.sample("cold-room");

    private Design read(String from, String to) {
        assertTrue(probes.terraform().contains(from), from);
        return DesignReader.read(probes.withTerraform(probes.terraform().replace(from, to))).design();
    }

    @Test
    void followsTheMappingAndFillsInAwsDefaults() {
        Design.Read r = DesignReader.read(probes);
        assertEquals(30, r.design().functionTimeoutS());
        assertEquals(345_600, r.design().retentionS());
        assertEquals(1_209_600, r.design().dlqRetentionS());
        // 4 GiB: 4,294,967,296 / 9,531,392 = 450.6
        assertEquals(450, r.design().maxConnections());
        assertTrue(r.defaults().stream().anyMatch(d -> d.contains("message_retention_seconds = 345600")));
        assertEquals("ingest.tf:14", r.where("throttling_rate_limit").orElseThrow());
    }

    @Test
    void aParameterGroupBeatsTheRdsFormula() {
        Design d = read("  allocated_storage   = 200\n", """
                  allocated_storage    = 200
                  parameter_group_name = aws_db_parameter_group.pg.name
                }
                resource "aws_db_parameter_group" "pg" {
                  family = "postgres16"
                  parameter {
                    name         = "max_connections"
                    value        = "200"
                    apply_method = "pending-reboot"
                  }
                """);
        assertEquals(200, d.maxConnections());
    }

    @Test
    void aValueInACommentDoesNotCount() {
        Design d = read("  batch_size              = 10\n", "  # batch_size = 500\n  /* batch_size = 400 */\n  batch_size = 5 * 4 // was 10\n");
        assertEquals(20, d.batchSize());
    }

    @Test
    void anUnreadableValueStopsTheReviewAndNamesTheLine() {
        UnreadableException e = assertThrows(UnreadableException.class,
                () -> read("visibility_timeout_seconds = 30", "visibility_timeout_seconds = var.visibility"));
        assertEquals("ingest.tf", e.file());
        assertEquals(26, e.line());
        assertContains(e.getMessage(), "var.visibility, which has no default");
    }

    @Test
    void brokenFilesAreRefusedWithAReason() {
        assertThrows(UnreadableException.class, () -> DesignReader.read(probes.withTerraform("resource \"x\" \"y\" {")));
        assertThrows(UnreadableException.class, () -> DesignReader.read(probes.withTerraform("}")));
        assertThrows(UnreadableException.class, () -> DesignReader.read(probes.withTerraform("a = \"open")));
        assertThrows(UnreadableException.class, () -> DesignReader.read(probes.withTerraform("{".repeat(5000))));
        assertThrows(UnreadableException.class, () -> DesignReader.read(probes.withTerraform("a {".repeat(5000))));
        assertThrows(UnreadableException.class, () -> DesignReader.read(probes.withSql("select 1")));
        UnreadableException e = assertThrows(UnreadableException.class, () -> DesignReader.read(
                probes.withFirmware(probes.firmware().replace("#define RETRY_MAX_S", "// #define RETRY_MAX_S"))));
        assertContains(e.getMessage(), "RETRY_MAX_S");
    }

    @Test
    void onlyAKeyOnWhatTheDeviceSendsStopsRepeats() {
        String table = "create table r (id bigint generated always as identity, device_id uuid, seq bigint, at timestamptz default now(), %s);\n";
        String insert = "insert into r (device_id, seq, at) values ($1, $2, $3) %s;";
        assertEquals(StoreSql.Once.YES, once(table, "primary key (device_id, seq)", insert, "on conflict do nothing"));
        assertEquals(StoreSql.Once.YES, once(table, "unique (device_id, seq)", insert, "on conflict (seq, device_id) do nothing"));
        assertEquals(StoreSql.Once.KEY_DOES_NOT_IDENTIFY_READING, once(table, "primary key (id)", insert, "on conflict do nothing"));
        assertEquals(StoreSql.Once.KEY_DOES_NOT_IDENTIFY_READING, once(table, "unique (device_id)", insert, "on conflict do nothing"));
        assertEquals(StoreSql.Once.NO_KEY, once(table, "x int", insert, "on conflict do nothing"));
        assertEquals(StoreSql.Once.NO_ON_CONFLICT, once(table, "primary key (device_id, seq)", insert, "-- on conflict do nothing"));
        assertEquals(StoreSql.Once.CONFLICT_TARGET_HAS_NO_KEY,
                once(table, "primary key (device_id, seq)", insert, "on conflict (device_id, at) do nothing"));
        assertEquals(StoreSql.Once.KEY_DOES_NOT_IDENTIFY_READING, new StoreSql(
                "create table r (device_id uuid, at timestamptz, unique (device_id, at)); insert into r (device_id, at) values ($1, now()) on conflict do nothing").once());
    }

    private static StoreSql.Once once(String table, String key, String insert, String clause) {
        return new StoreSql(table.formatted(key) + insert.formatted(clause)).once();
    }

    @Test
    void aPartialUniqueIndexDoesNotCount() {
        String sql = "create table r (device_id uuid, seq bigint);\ncreate unique index i on r (device_id, seq)%s;\n"
                + "insert into r (device_id, seq) values ($1, $2) on conflict do nothing;";
        assertEquals(StoreSql.Once.YES, new StoreSql(sql.formatted("")).once());
        assertFalse(new StoreSql(sql.formatted(" where seq > 0")).once() == StoreSql.Once.YES);
    }
}
