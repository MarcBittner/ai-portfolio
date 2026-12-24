package switchdesk;

/** The sentences the desk uses for a result, so the screen, the log and the report say the same. */
final class Words {
    private Words() {}

    static String count(int n, String noun) {
        return n + " " + noun + (n == 1 ? "" : "s");
    }

    static String worst(Check check) {
        if (check.causes().isEmpty()) return "Both systems give the same answers.";
        var first = check.causes().entrySet().iterator().next();
        int n = first.getValue().size();
        String is = n == 1 ? " is " : " are ";
        String record = n == 1 ? " record" : " records";
        return switch (first.getKey()) {
            case OPENED -> n + " closed" + record + " would open to the public.";
            case MISSING -> n + record + is + "missing from the new system.";
            case FILE -> n + (n == 1 ? " file" : " files") + " changed on the way.";
            case FILE_DAMAGED -> n + (n == 1 ? " damaged file needs" : " damaged files need") + " a decision.";
            case CLOSED_OFF -> n + " open" + record + " would close.";
            case CENTURY -> n + record + " would land in the wrong century.";
            case DATE -> n + record + " would get another date.";
            case TITLE_CHARS -> n + (n == 1 ? " title has" : " titles have") + " broken characters.";
            case TITLE_CUT -> n + (n == 1 ? " title is" : " titles are") + " cut short.";
            case TITLE -> n + (n == 1 ? " title differs." : " titles differ.");
            case EXTRA -> n + record + (n == 1 ? " exists" : " exist") + " only in the new system.";
        };
    }
}
