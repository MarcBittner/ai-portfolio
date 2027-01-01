package labfeed;

final class Samples {
    static String observation(String id, String patient, int version, String value) {
        return observation(id, patient, version, value, "2027-01-01T10:00:0" + version + "Z");
    }

    static String observation(String id, String patient, int version, String value, String lastUpdated) {
        return """
                {"resourceType":"Observation","id":"%s","meta":{"versionId":"%d","lastUpdated":"%s"},"status":"%s",
                 "code":{"coding":[{"system":"http://loinc.org","code":"3016-3"}]},
                 "subject":{"reference":"Patient/%s"},"valueQuantity":{"value":%s,"unit":"mIU/L"}}"""
                .formatted(id, version, lastUpdated, version > 1 ? "amended" : "final", patient, value);
    }
}
