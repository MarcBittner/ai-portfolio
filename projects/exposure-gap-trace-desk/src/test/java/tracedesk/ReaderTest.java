package tracedesk;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.catchThrowableOfType;

import java.util.Map;
import org.junit.jupiter.api.Test;

class ReaderTest {
    private static Invalid refuse(String file, String text) {
        Map<String, String> files = Files.small("[" + Files.batch("B1", 1, Files.sample("S1", 1, "E-1", "2019-03-14T09:00:00Z", 5)) + "]", Files.lab("L1", Files.ANN));
        if (text == null) files.remove(file);
        else files.put(file, text);
        Invalid e = catchThrowableOfType(Invalid.class, () -> Reader.read(files));
        assertThat(e).as(file + ": " + text).isNotNull();
        assertThat(e.file).isEqualTo(file);
        return e;
    }

    @Test
    void anExternalEntityIsNeverRead() {
        Invalid e = refuse("personnel.xml", "<!DOCTYPE p [<!ENTITY x SYSTEM \"file:///etc/passwd\">]>\n<p><segment id=\"1\" person=\"&x;\"/></p>");
        assertThat(e.getMessage()).isEqualTo("A DOCTYPE is not accepted.");
    }

    @Test
    void badFilesAreRefusedWithTheLine() {
        String segment = "<p>\n<segment id=\"1\" person=\"%s\" born=\"1988-04-12\" site=\"%s\" from=\"%s\" to=\"2019-03-20\"/></p>";
        assertThat(refuse("personnel.xml", segment.formatted("412345678", "EAST", "2019-03-12")).line).isEqualTo(2);
        refuse("personnel.xml", segment.formatted(Files.ANN, "MARS", "2019-03-12"));
        refuse("personnel.xml", segment.formatted(Files.ANN, "EAST", "2019-03-21"));
        refuse("personnel.xml", segment.formatted(Files.ANN, "EAST", "2019-02-30"));
        refuse("personnel.xml", "<p>");
        refuse("personnel.xml", "");
        refuse("personnel.xml", null);
        for (String s : new String[] {"", "{}", "[{}]", "[1]", "[{\"batch\":\"B\",\"count\":1,\"samples\":[{}]}]", "[", "null"}) refuse("samples.json", s);
        refuse("samples.json", "[" + Files.batch("B1", 1, Files.sample("S1", 1, "E-1", "yesterday", 5)) + "]");
        refuse("samples.json", "[" + Files.batch("B1", 0) + "," + Files.batch("B1", 0) + "]");
        assertThat(refuse("results.hl7", "OBX|1|NM|1^Lead||3|x|0-5").line).isEqualTo(1);
        assertThat(refuse("results.hl7", Files.lab("L1", Files.ANN).replace("|3.1|", "|high|")).line).isEqualTo(4);
        refuse("results.hl7", Files.lab("L1", Files.ANN).replace("20190315080000+0000\rOBX", "2019\rOBX"));
        refuse("results.hl7", Files.lab("L1", Files.ANN) + Files.lab("L1", Files.ANN));
        assertThat(refuse("sites.csv", "site,name,utc_offset,lat,lon\nEAST,East,3 hours,1,1").line).isEqualTo(2);
        refuse("sites.csv", "a,b");
        refuse("crosswalk.csv", "feed_code,site\nE-1,MARS");
    }

    @Test
    void labResultsThatCannotBeReadAreNeverDroppedInSilence() {
        assertThat(refuse("results.hl7", "not an HL7 file").line).isEqualTo(1);
        assertThat(refuse("results.hl7", Files.lab("L1", Files.ANN).replaceAll("OBX.*", "") + Files.lab("L2", Files.ANN)).getMessage()).contains("L1");
        assertThat(refuse("results.hl7", Files.lab("L1", Files.ANN).replaceAll("OBX.*", "")).getMessage()).contains("L1");
        // S1 is an air sample in samples.json.
        assertThat(refuse("results.hl7", Files.lab("S1", Files.ANN)).getMessage()).contains("S1");
    }

    @Test
    void aLabPanelIsOneMessageWithSeveralResults() {
        String panel = Files.lab("L1", Files.ANN) + "OBX|2|NM|2^Zinc^LN||80|ug/dL|60-120|N|||F\r";
        Sources.Message m = Reader.read(Files.small("[]", panel)).messages().getFirst();
        assertThat(m.count()).isEqualTo(2);
        assertThat(m.items()).extracting(Sources.Item::id, Sources.Item::what, Sources.Item::limit)
                .containsExactly(org.assertj.core.groups.Tuple.tuple("L1", "Lead", 5.0), org.assertj.core.groups.Tuple.tuple("L1-2", "Zinc", 120.0));
        assertThat(refuse("results.hl7", panel + Files.lab("L1-2", Files.ANN)).getMessage()).contains("L1-2");
    }

    @Test
    void aRefusedIdIsNotRepeatedInTheMessage() {
        assertThat(refuse("results.hl7", Files.lab("L1", "123456789")).getMessage()).doesNotContain("123456789");
    }
}
