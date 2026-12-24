package outagereview;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Reads the block structure of a Terraform file and remembers where each value stands,
 * so that a fix can change one value and leave comments and layout alone.
 */
public final class Hcl {
    public record Attr(String name, String expr, int start, int end) {}

    public record Block(String type, List<String> labels, Map<String, Attr> attrs, List<Block> blocks,
                        int start, int bodyStart, int bodyEnd) {
        public Optional<Block> child(String childType) {
            return blocks.stream().filter(b -> b.type.equals(childType)).findFirst();
        }

        String label(int i) { return i < labels.size() ? labels.get(i) : ""; }
    }

    private static final Pattern REDRIVE =
            Pattern.compile("\"?maxReceiveCount\"?\\s*[=:]\\s*([^\\s,}][^\\n,}]*)");
    private static final Pattern COMMENT_OR_TEXT =
            Pattern.compile("#[^\\n]*|//[^\\n]*|/\\*(?s:.*?)\\*/|\"[^\"\\n]*\"");

    private final String text;
    private final Block root;
    private int pos;

    public Hcl(String text) {
        this.text = text;
        this.root = new Block("", List.of(), new LinkedHashMap<>(), new ArrayList<>(), 0, 0, text.length());
        body(root.attrs, root.blocks, false, 0);
    }

    public List<Block> resources(String type) {
        return root.blocks.stream().filter(b -> b.type.equals("resource") && b.label(0).equals(type)).toList();
    }

    public int line(int offset) { return Files3.lineAt(text, offset); }

    /** The resource an expression such as {@code aws_sqs_queue.readings.arn} points at. */
    public Optional<Block> referenced(Attr attr, String type) {
        Matcher m = Pattern.compile("\\b" + type + "\\.([\\w-]+)").matcher(attr.expr);
        if (!m.find()) return Optional.empty();
        String name = m.group(1);
        return resources(type).stream().filter(b -> b.label(1).equals(name)).findFirst();
    }

    public Optional<Attr> maxReceiveCount(Attr redrivePolicy) {
        StringBuilder code = new StringBuilder(redrivePolicy.expr);
        Matcher comment = COMMENT_OR_TEXT.matcher(redrivePolicy.expr);
        while (comment.find()) {
            if (comment.group().startsWith("\"")) continue;
            for (int i = comment.start(); i < comment.end(); i++) if (code.charAt(i) != '\n') code.setCharAt(i, ' ');
        }
        Matcher m = REDRIVE.matcher(code);
        if (!m.find()) return Optional.empty();
        String value = m.group(1).stripTrailing();
        int start = redrivePolicy.start + m.start(1);
        return Optional.of(new Attr("maxReceiveCount", value, start, start + value.length()));
    }

    public String string(Attr attr) {
        String v = resolve(attr.expr, attr, 0);
        if (v.length() >= 2 && v.startsWith("\"") && v.endsWith("\"") && !v.contains("${")) {
            return v.substring(1, v.length() - 1);
        }
        throw unreadable(attr.start, attr.name + " = " + attr.expr + " is not a plain text value this review can read.");
    }

    /** The expression with variables and locals of this file filled in. */
    String resolved(Attr attr) { return resolve(attr.expr, attr, 0); }

    public int integer(Attr attr) {
        long product = 1;
        for (String part : resolve(attr.expr, attr, 0).split("\\*", -1)) {
            String v = resolve(part.trim(), attr, 0).replace("\"", "");
            if (!v.matches("\\d{1,9}")) {
                throw unreadable(attr.start, attr.name + " = " + attr.expr
                        + " cannot be read. Use a number, a product of numbers, or a variable with a default.");
            }
            product *= Long.parseLong(v);
            if (product > Integer.MAX_VALUE) throw unreadable(attr.start, attr.name + " is too large.");
        }
        return (int) product;
    }

    private String resolve(String expr, Attr attr, int depth) {
        String e = expr.trim();
        if (depth > 8) throw unreadable(attr.start, attr.name + " refers to itself.");
        if (e.startsWith("var.")) {
            String name = e.substring(4);
            Attr def = root.blocks.stream()
                    .filter(b -> b.type.equals("variable") && b.label(0).equals(name))
                    .map(b -> b.attrs.get("default")).filter(a -> a != null).findFirst()
                    .orElseThrow(() -> unreadable(attr.start,
                            attr.name + " uses var." + name + ", which has no default in this file."));
            return resolve(def.expr, attr, depth + 1);
        }
        if (e.startsWith("local.")) {
            String name = e.substring(6);
            Attr def = root.blocks.stream().filter(b -> b.type.equals("locals"))
                    .map(b -> b.attrs.get(name)).filter(a -> a != null).findFirst()
                    .orElseThrow(() -> unreadable(attr.start,
                            attr.name + " uses local." + name + ", which is not set in this file."));
            return resolve(def.expr, attr, depth + 1);
        }
        return e;
    }

    UnreadableException unreadable(int offset, String message) {
        return new UnreadableException(Files3.TERRAFORM, line(offset), message);
    }

    private void body(Map<String, Attr> attrs, List<Block> blocks, boolean nested, int depth) {
        if (depth > 20) throw unreadable(pos, "Blocks are nested too deeply.");
        while (true) {
            skipSpace();
            if (pos >= text.length()) {
                if (nested) throw unreadable(pos, "A block is opened with { and never closed.");
                return;
            }
            if (text.charAt(pos) == '}') {
                if (!nested) throw unreadable(pos, "A } has no matching {.");
                return;
            }
            int start = pos;
            String name = identifier();
            skipInline();
            if (pos < text.length() && text.charAt(pos) == '=') {
                pos++;
                skipInline();
                int from = pos;
                int to = expression();
                if (to == from) throw unreadable(start, name + " has no value.");
                if (attrs.put(name, new Attr(name, text.substring(from, to), from, to)) != null) {
                    throw unreadable(start, name + " is set twice in one block.");
                }
                continue;
            }
            List<String> labels = new ArrayList<>();
            while (pos < text.length() && text.charAt(pos) != '{') {
                if (text.charAt(pos) == '"') {
                    int from = pos;
                    string();
                    labels.add(text.substring(from + 1, pos - 1));
                } else {
                    labels.add(identifier());
                }
                skipInline();
            }
            if (pos >= text.length()) throw unreadable(start, "Expected { or = after " + name + ".");
            int bodyStart = ++pos;
            Map<String, Attr> childAttrs = new LinkedHashMap<>();
            List<Block> children = new ArrayList<>();
            body(childAttrs, children, true, depth + 1);
            blocks.add(new Block(name, labels, childAttrs, children, start, bodyStart, pos));
            pos++;
        }
    }

    private String identifier() {
        int from = pos;
        while (pos < text.length() && (Character.isLetterOrDigit(text.charAt(pos)) || "_-".indexOf(text.charAt(pos)) >= 0)) pos++;
        if (pos == from) throw unreadable(pos, "Unexpected character " + text.charAt(pos) + ".");
        return text.substring(from, pos);
    }

    /** Moves past one expression and returns where its text ends, without trailing space or comment. */
    private int expression() {
        int depth = 0;
        int end = pos;
        int from = pos;
        while (pos < text.length()) {
            char c = text.charAt(pos);
            if (c == '"') {
                string();
                end = pos;
                continue;
            }
            if (text.startsWith("<<", pos)) {
                heredoc();
                return pos;
            }
            if (comment()) continue;
            if (c == '\n' && depth == 0) break;
            if ("([{".indexOf(c) >= 0) depth++;
            if (")]}".indexOf(c) >= 0) {
                if (depth == 0) break;
                depth--;
            }
            pos++;
            if (!Character.isWhitespace(c)) end = pos;
        }
        if (depth > 0) throw unreadable(from, "A bracket is opened and never closed.");
        return end;
    }

    private void string() {
        int from = pos++;
        int interpolation = 0;
        while (pos < text.length()) {
            char c = text.charAt(pos);
            if (c == '\\') pos++;
            else if (text.startsWith("${", pos)) { interpolation++; pos++; }
            else if (c == '}' && interpolation > 0) interpolation--;
            else if (c == '"' && interpolation == 0) { pos++; return; }
            else if (c == '\n') break;
            pos++;
        }
        throw unreadable(from, "A quoted text is never closed.");
    }

    private void heredoc() {
        Matcher m = Pattern.compile("<<-?(\\w+)[^\\n]*\\n(?s:.*?)\\n?[ \\t]*\\1(?=\\s|$)").matcher(text).region(pos, text.length());
        if (!m.lookingAt()) throw unreadable(pos, "A heredoc is never closed.");
        pos = m.end();
    }

    private boolean comment() {
        if (text.charAt(pos) == '#' || text.startsWith("//", pos)) {
            while (pos < text.length() && text.charAt(pos) != '\n') pos++;
            return true;
        }
        if (text.startsWith("/*", pos)) {
            int close = text.indexOf("*/", pos + 2);
            if (close < 0) throw unreadable(pos, "A comment is never closed.");
            pos = close + 2;
            return true;
        }
        return false;
    }

    private void skipSpace() {
        while (pos < text.length()) {
            if (Character.isWhitespace(text.charAt(pos))) pos++;
            else if (!comment()) return;
        }
    }

    private void skipInline() {
        while (pos < text.length() && (text.charAt(pos) == ' ' || text.charAt(pos) == '\t')) pos++;
    }
}
