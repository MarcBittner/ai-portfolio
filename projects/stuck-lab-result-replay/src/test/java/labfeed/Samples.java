package labfeed;

final class Samples {
    static String observation(String id, String patient, int version, String value) {
        return """
                {"resourceType":"Observation","id":"%s","meta":{"versionId":"%d"},"status":"%s",
                 "code":{"coding":[{"system":"http://loinc.org","code":"3016-3"}]},
                 "subject":{"reference":"Patient/%s"},"valueQuantity":{"value":%s,"unit":"mIU/L"}}"""
                .formatted(id, version, version > 1 ? "amended" : "final", patient, value);
    }
}
