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
        assertTrue(r.defaults().stream().anyMatch(d -> d.contains("account quota of 1,000")));
        assertTrue(r.defaults().stream().anyMatch(d -> d.contains("maximum_batching_window_in_seconds = 0")));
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

    private UnreadableException refusedFirmware(String value) {
        return assertThrows(UnreadableException.class, () -> DesignReader.read(probes.withFirmware(
                probes.firmware().replace("OFFLINE_BUFFER_READINGS  60 ", "OFFLINE_BUFFER_READINGS  " + value + " "))));
    }

    @Test
    void aDeviceSettingIsReadWholeOrRefused() {
        for (String product : new String[] {"(2 * 60)", "2 * 60", "120u", "(120)"}) {
            Files3 files = probes.withFirmware(probes.firmware().replace("READINGS  60 ", "READINGS  " + product + " "));
            assertEquals(120, DesignReader.read(files).design().buffer());
            assertContains(new Firmware(files.firmware()).with("OFFLINE_BUFFER_READINGS", 7), "OFFLINE_BUFFER_READINGS  7 ");
        }
        for (String odd : new String[] {"0x78", "BUFFER", "60 + 60", "(60", "99999999 * 99999999"}) {
            UnreadableException e = refusedFirmware(odd);
            assertEquals(7, e.line());
            assertContains(e.getMessage(), odd);
        }
    }

    @Test
    void aDeviceSettingDefinedTwiceIsRefused() {
        UnreadableException e = assertThrows(UnreadableException.class,
                () -> DesignReader.read(probes.withFirmware(probes.firmware() + "\n#define OFFLINE_BUFFER_READINGS 720\n")));
        assertContains(e.getMessage(), "twice");
    }

    @Test
    void theAttemptCountIsReadWholeOrRefused() {
        assertEquals(12, read("maxReceiveCount     = 3", "maxReceiveCount     = 3 * 4 // four times").maxReceives());
        assertThrows(UnreadableException.class, () -> read("maxReceiveCount     = 3", "maxReceiveCount     = 3 + 9"));
        assertEquals(3, read("maxReceiveCount     = 3", "maxReceiveCount     = " + "1*".repeat(25_000) + "3").maxReceives());
    }

    @Test
    void twoGatewayStagesWithLimitsAreRefused() {
        String beta = "resource \"aws_apigatewayv2_stage\" \"beta\" {\n  default_route_settings {\n    throttling_rate_limit = 5\n  }\n}\n";
        assertThrows(UnreadableException.class, () -> DesignReader.read(probes.withTerraform(beta + probes.terraform())));
        assertThrows(UnreadableException.class, () -> read("  auto_deploy = true\n",
                "  auto_deploy = true\n  route_settings {\n    route_key = \"POST /r\"\n    throttling_rate_limit = 5\n  }\n"));
        assertThrows(UnreadableException.class, () -> DesignReader.read(probes.withTerraform(
                probes.terraform().replace("aws_apigatewayv2_stage", "aws_api_gateway_stage"))));
    }

    @Test
    void aProxyOfAnotherDatabaseDoesNotCount() {
        String other = "\nresource \"aws_db_proxy\" \"other\" {\n  name = \"x\"\n}\n";
        assertFalse(DesignReader.read(probes.withTerraform(probes.terraform() + other)).design().proxy());
        String named = other + "resource \"aws_db_proxy_target\" \"t\" {\n  db_instance_identifier = \"probe-readings\"\n}\n";
        assertTrue(DesignReader.read(probes.withTerraform(probes.terraform() + named)).design().proxy());
    }

    @Test
    void partialBatchAnswersFollowAVariableOrAreRefused() {
        String was = "= [\"ReportBatchItemFailures\"]";
        assertTrue(DesignReader.read(probes.withTerraform(probes.terraform().replace(was, "= local.kinds")
                + "\nlocals {\n  kinds = [\"ReportBatchItemFailures\"]\n}\n")).design().partialBatch());
        assertThrows(UnreadableException.class, () -> read(was, "= var.kinds"));
    }
}
