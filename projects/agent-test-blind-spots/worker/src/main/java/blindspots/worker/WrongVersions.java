package blindspots.worker;

import com.sun.source.tree.AnnotationTree;
import com.sun.source.tree.BinaryTree;
import com.sun.source.tree.BlockTree;
import com.sun.source.tree.ClassTree;
import com.sun.source.tree.CompilationUnitTree;
import com.sun.source.tree.CompoundAssignmentTree;
import com.sun.source.tree.ExpressionStatementTree;
import com.sun.source.tree.ExpressionTree;
import com.sun.source.tree.IdentifierTree;
import com.sun.source.tree.IfTree;
import com.sun.source.tree.LiteralTree;
import com.sun.source.tree.MemberSelectTree;
import com.sun.source.tree.MethodInvocationTree;
import com.sun.source.tree.NewClassTree;
import com.sun.source.tree.ParenthesizedTree;
import com.sun.source.tree.StatementTree;
import com.sun.source.tree.Tree;
import com.sun.source.tree.UnaryTree;
import com.sun.source.tree.VariableTree;
import com.sun.source.util.JavacTask;
import com.sun.source.util.SourcePositions;
import com.sun.source.util.TreePath;
import com.sun.source.util.TreePathScanner;
import com.sun.source.util.Trees;
import java.io.IOException;
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;
import javax.lang.model.element.Modifier;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaFileObject;

/** Reads the source as a tree and lists the small mistakes that could be on each line. */
final class WrongVersions {
    /** One edit of the source. constant: other classes may hold a compiled-in copy of the value. */
    record Edit(int line, int start, int end, String original, String replacement, String kind, boolean constant) {
        String apply(String source) {
            return source.substring(0, start) + replacement + source.substring(end);
        }

        String lineAfter(String source) {
            int from = source.lastIndexOf('\n', start - 1) + 1;
            int to = source.indexOf('\n', end);
            return oneLine(source.substring(from, start) + replacement + source.substring(end, to < 0 ? source.length() : to));
        }
    }

    /** Every literal in a source: the values the input search tries first. */
    record Constants(Set<Long> numbers, Set<String> strings, Set<BigDecimal> decimals) {
        Constants() {
            this(new LinkedHashSet<>(), new LinkedHashSet<>(), new LinkedHashSet<>());
        }
    }

    record Reading(List<Edit> edits, Set<Integer> statementLines) {}

    private static final Map<Tree.Kind, String[]> SWAPS = Map.ofEntries(
        Map.entry(Tree.Kind.LESS_THAN, new String[] {"<", "<=", "boundary"}),
        Map.entry(Tree.Kind.LESS_THAN_EQUAL, new String[] {"<=", "<", "boundary"}),
        Map.entry(Tree.Kind.GREATER_THAN, new String[] {">", ">=", "boundary"}),
        Map.entry(Tree.Kind.GREATER_THAN_EQUAL, new String[] {">=", ">", "boundary"}),
        Map.entry(Tree.Kind.EQUAL_TO, new String[] {"==", "!=", "opposite"}),
        Map.entry(Tree.Kind.NOT_EQUAL_TO, new String[] {"!=", "==", "opposite"}),
        Map.entry(Tree.Kind.PLUS, new String[] {"+", "-", "sign"}),
        Map.entry(Tree.Kind.MINUS, new String[] {"-", "+", "sign"}),
        Map.entry(Tree.Kind.MULTIPLY, new String[] {"*", "/", "sign"}),
        Map.entry(Tree.Kind.DIVIDE, new String[] {"/", "*", "sign"}),
        Map.entry(Tree.Kind.PLUS_ASSIGNMENT, new String[] {"+=", "-=", "sign"}),
        Map.entry(Tree.Kind.MINUS_ASSIGNMENT, new String[] {"-=", "+=", "sign"}));
    private static final Map<String, String[]> METHODS = Map.of(
        "add", new String[] {"subtract", "sign"},
        "subtract", new String[] {"add", "sign"});
    private static final Map<String, String> ROUNDING = Map.of("HALF_UP", "HALF_EVEN", "HALF_EVEN", "HALF_UP",
        "HALF_DOWN", "HALF_UP", "DOWN", "UP", "UP", "DOWN", "FLOOR", "CEILING", "CEILING", "FLOOR");
    private static final Set<Tree.Kind> COMPARISONS = Set.of(Tree.Kind.LESS_THAN, Tree.Kind.LESS_THAN_EQUAL,
        Tree.Kind.GREATER_THAN, Tree.Kind.GREATER_THAN_EQUAL, Tree.Kind.EQUAL_TO, Tree.Kind.NOT_EQUAL_TO);

    private WrongVersions() {}

    static Reading read(String source, Set<Integer> lines) {
        Reading reading = new Reading(new ArrayList<>(), new TreeSet<>());
        scan(source, (unit, positions) -> new Scanner(source, unit, positions, lines, reading));
        return reading;
    }

    static void constants(String source, Constants into) {
        scan(source, (unit, positions) -> new TreePathScanner<>() {
            @Override
            public Void visitLiteral(LiteralTree node, Void none) {
                Object v = node.getValue();
                if (v instanceof Integer || v instanceof Long) {
                    into.numbers().add(((Number) v).longValue());
                    into.decimals().add(BigDecimal.valueOf(((Number) v).longValue()));
                } else if (v instanceof Double || v instanceof Float) {
                    into.decimals().add(new BigDecimal(v.toString()));
                } else if (v instanceof String s) {
                    into.strings().add(s);
                    for (String part : s.split(",")) {
                        BigDecimal d = decimal(part.strip());
                        if (d != null) {
                            into.decimals().add(d);
                        }
                    }
                }
                return null;
            }
        });
    }

    private interface Maker {
        TreePathScanner<Void, Void> make(CompilationUnitTree unit, SourcePositions positions);
    }

    private static void scan(String source, Maker maker) {
        JavacTask task = (JavacTask) Compiler.task(null, new DiagnosticCollector<JavaFileObject>(),
            List.of(new Compiler.Input(new Compiler.Source(Compiler.CODE, source))));
        try {
            CompilationUnitTree unit = task.parse().iterator().next();
            maker.make(unit, Trees.instance(task).getSourcePositions()).scan(new TreePath(unit), null);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    static String oneLine(String text) {
        return text.strip().replaceAll("\\s+", " ");
    }

    private static BigDecimal decimal(String text) {
        return text.matches("-?\\d{1,15}(\\.\\d{1,10})?") ? new BigDecimal(text) : null;
    }

    private static final class Scanner extends TreePathScanner<Void, Void> {
        private final String source;
        private final CompilationUnitTree unit;
        private final SourcePositions positions;
        private final Set<Integer> lines;
        private final Reading reading;

        Scanner(String source, CompilationUnitTree unit, SourcePositions positions, Set<Integer> lines, Reading reading) {
            this.source = source;
            this.unit = unit;
            this.positions = positions;
            this.lines = lines;
            this.reading = reading;
        }

        @Override
        public Void scan(Tree tree, Void none) {
            if (tree instanceof StatementTree && !(tree instanceof BlockTree) && !(tree instanceof ClassTree)
                && start(tree) >= 0 && !(tree instanceof VariableTree v && v.getInitializer() == null)) {
                reading.statementLines().add(line(start(tree)));
            }
            return super.scan(tree, none);
        }

        @Override
        public Void visitAnnotation(AnnotationTree node, Void none) {
            return null;
        }

        @Override
        public Void visitIf(IfTree node, Void none) {
            ExpressionTree condition = bare(node.getCondition());
            if (condition.getKind() != Tree.Kind.BOOLEAN_LITERAL) {
                edit(condition, "false", "never");
            }
            return super.visitIf(node, none);
        }

        @Override
        public Void visitBinary(BinaryTree node, Void none) {
            String[] swap = SWAPS.get(node.getKind());
            if (swap != null) {
                swapOperator(node, node.getLeftOperand(), node.getRightOperand(), swap);
            } else if (node.getKind() == Tree.Kind.CONDITIONAL_AND || node.getKind() == Tree.Kind.CONDITIONAL_OR) {
                edit(node, text(node.getLeftOperand()), "drop");
                // In a longer chain the left side is a chain itself; its parts are dropped one by one below.
                if (node.getLeftOperand().getKind() != node.getKind()) {
                    edit(node, text(node.getRightOperand()), "drop");
                }
            }
            return super.visitBinary(node, none);
        }

        @Override
        public Void visitCompoundAssignment(CompoundAssignmentTree node, Void none) {
            String[] swap = SWAPS.get(node.getKind());
            if (swap != null) {
                swapOperator(node, node.getVariable(), node.getExpression(), swap);
            }
            return super.visitCompoundAssignment(node, none);
        }

        @Override
        public Void visitUnary(UnaryTree node, Void none) {
            boolean wholeIf = parentSkippingBrackets() instanceof IfTree;
            if (node.getKind() == Tree.Kind.LOGICAL_COMPLEMENT && !wholeIf) {
                edit(node, text(node.getExpression()), "opposite");
            }
            return super.visitUnary(node, none);
        }

        @Override
        public Void visitLiteral(LiteralTree node, Void none) {
            Tree parent = parentSkippingBrackets();
            Object value = node.getValue();
            if (value instanceof Boolean b) {
                edit(node, String.valueOf(!b), "opposite");
            } else if ((value instanceof Integer || value instanceof Long) && !COMPARISONS.contains(parent.getKind())
                && text(node).matches("\\d[\\d_]*[lL]?")) {
                String suffix = value instanceof Long ? "L" : "";
                edit(node, (((Number) value).longValue() + 1) + suffix, "number");
            } else if (value instanceof String s && parent instanceof NewClassTree made
                && made.getIdentifier().toString().endsWith("BigDecimal") && decimal(s) != null) {
                BigDecimal d = decimal(s);
                edit(node, '"' + d.add(d.ulp()).toPlainString() + '"', "number");
            }
            return null;
        }

        @Override
        public Void visitMethodInvocation(MethodInvocationTree node, Void none) {
            if (node.getMethodSelect() instanceof MemberSelectTree select) {
                String name = select.getIdentifier().toString();
                String target = text(select.getExpression());
                String arguments = source.substring(end(select), end(node));
                boolean statement = getCurrentPath().getParentPath().getLeaf() instanceof ExpressionStatementTree;
                if (target.equals("Math") && (name.equals("min") || name.equals("max"))) {
                    edit(node, "Math." + (name.equals("min") ? "max" : "min") + arguments, "minmax");
                } else if (METHODS.containsKey(name) && !statement && node.getArguments().size() == 1) {
                    edit(node, target + "." + METHODS.get(name)[0] + arguments, METHODS.get(name)[1]);
                } else if (name.equals("isBefore") || name.equals("isAfter")) {
                    edit(node, "!" + target + (name.equals("isBefore") ? ".isAfter" : ".isBefore") + arguments, "boundary");
                }
            }
            return super.visitMethodInvocation(node, none);
        }

        @Override
        public Void visitMemberSelect(MemberSelectTree node, Void none) {
            String other = ROUNDING.get(node.getIdentifier().toString());
            if (other != null && node.getExpression().toString().endsWith("RoundingMode")) {
                edit(node, text(node.getExpression()) + "." + other, "rounding");
            }
            return super.visitMemberSelect(node, none);
        }

        @Override
        public Void visitExpressionStatement(ExpressionStatementTree node, Void none) {
            if (node.getExpression() instanceof MethodInvocationTree call
                && !(call.getMethodSelect() instanceof IdentifierTree id && id.getName().toString().matches("this|super"))) {
                edit(node, "{}", "skip");
            }
            return super.visitExpressionStatement(node, none);
        }

        private void swapOperator(Tree whole, Tree left, Tree right, String[] swap) {
            String between = source.substring(end(left), start(right));
            int at = between.indexOf(swap[0]);
            if (at >= 0) {
                edit(whole, text(left) + between.substring(0, at) + swap[1] + between.substring(at + swap[0].length())
                    + text(right), swap[2]);
            }
        }

        private void edit(Tree tree, String replacement, String kind) {
            int start = start(tree);
            int end = end(tree);
            if (start < 0 || end < 0 || !lines.contains(line(start))) {
                return;
            }
            reading.edits().add(new Edit(line(start), start, end, source.substring(start, end), replacement, kind, inConstant()));
        }

        private boolean inConstant() {
            for (TreePath p = getCurrentPath(); p != null; p = p.getParentPath()) {
                if (p.getLeaf() instanceof VariableTree v && p.getParentPath().getLeaf() instanceof ClassTree) {
                    return v.getModifiers().getFlags().contains(Modifier.FINAL);
                }
            }
            return false;
        }

        private Tree parentSkippingBrackets() {
            TreePath p = getCurrentPath().getParentPath();
            while (p.getLeaf() instanceof ParenthesizedTree) {
                p = p.getParentPath();
            }
            return p.getLeaf();
        }

        private static ExpressionTree bare(ExpressionTree tree) {
            return tree instanceof ParenthesizedTree p ? bare(p.getExpression()) : tree;
        }

        private int start(Tree tree) {
            return (int) positions.getStartPosition(unit, tree);
        }

        private int end(Tree tree) {
            return (int) positions.getEndPosition(unit, tree);
        }

        private int line(int position) {
            return (int) unit.getLineMap().getLineNumber(position);
        }

        private String text(Tree tree) {
            return source.substring(start(tree), end(tree));
        }
    }
}
