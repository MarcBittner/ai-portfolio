package dev.changereview;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.List;
import org.junit.jupiter.api.Test;

class ReviewTest {
    private final Changes changes = new Changes();

    private Review review(String id) {
        return Review.of(changes.find(id).orElseThrow());
    }

    private static List<String> ids(Review r) {
        return r.findings().stream().map(Review.Finding::standard).toList();
    }

    @Test
    void newPaymentsClusterIsBlockedForTheRightReasons() {
        Review r = review("CHG-214");
        assertThat(r.verdict()).isEqualTo("Blocked");
        assertThat(ids(r)).containsExactlyInAnyOrder(
                "EKS-01", "EKS-02", "EKS-04", "EKS-05", "DATA-01", "DATA-02", "NET-01", "OBS-01");
        assertThat(r.comment()).contains("Why we care: PM-02");
    }

    @Test
    void automaticFixesLeaveOnlyWorkThatNeedsAPerson() {
        Change original = changes.find("CHG-214").orElseThrow();
        Review fixed = Review.of(Review.withFixes(original));
        assertThat(ids(fixed)).containsExactly("OBS-01");
        assertThat(fixed.monthlyDelta()).isGreaterThan(Review.of(original).monthlyDelta());
        assertThat(ids(Review.of(original))).hasSize(8);
    }

    @Test
    void replacingADataStoreStaysBlockedAfterFixes() {
        Review fixed = Review.of(Review.withFixes(changes.find("CHG-219").orElseThrow()));
        assertThat(ids(fixed)).containsExactly("DATA-03", "DR-01", "OBS-01");
        assertThat(fixed.verdict()).isEqualTo("Blocked");
    }

    @Test
    void versionSkipIsBlocked() {
        assertThat(ids(review("CHG-221"))).containsExactly("EKS-03", "EKS-05");
    }

    @Test
    void stagingOnlyGetsCostNotes() {
        Review r = review("CHG-224");
        assertThat(r.verdict()).isEqualTo("Approve");
        assertThat(ids(r)).containsExactly("FIN-01", "FIN-02");
        assertThat(r.monthlyDelta()).isEqualTo(1040);
    }

    @Test
    void wildcardPolicyIsBlockedAndACompliantChangePasses() {
        assertThat(ids(review("CHG-226"))).containsExactly("IAM-01");
        assertThat(review("CHG-230").findings()).isEmpty();
    }

    @Test
    void aPlanWithoutResourceChangesIsRejected() {
        assertThatThrownBy(() -> Plan.resources(Json.MAPPER.createObjectNode()))
                .hasMessageContaining("terraform show -json");
    }
}
