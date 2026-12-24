package blindspots.worker;

import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.objectweb.asm.AnnotationVisitor;
import org.objectweb.asm.ClassReader;
import org.objectweb.asm.ClassVisitor;
import org.objectweb.asm.ClassWriter;
import org.objectweb.asm.ConstantDynamic;
import org.objectweb.asm.FieldVisitor;
import org.objectweb.asm.Handle;
import org.objectweb.asm.Label;
import org.objectweb.asm.MethodVisitor;
import org.objectweb.asm.Opcodes;
import org.objectweb.asm.RecordComponentVisitor;
import org.objectweb.asm.Type;
import org.objectweb.asm.TypePath;
import org.objectweb.asm.commons.GeneratorAdapter;

/**
 * Lets a class in only if everything it names is on a list, and adds a step counter to every method and loop.
 * This is the first wall; the process limits set by the server are the second.
 */
final class Sandbox {
    private static final String METER = Type.getInternalName(Meter.class);
    private static final Set<String> TYPES = new HashSet<>(Set.of(
        "java/lang/Object", "java/lang/String", "java/lang/StringBuilder", "java/lang/CharSequence", "java/lang/Math",
        "java/lang/Integer", "java/lang/Long", "java/lang/Double", "java/lang/Float", "java/lang/Short", "java/lang/Byte",
        "java/lang/Character", "java/lang/Boolean", "java/lang/Number", "java/lang/Void", "java/lang/Enum", "java/lang/Record",
        "java/lang/Iterable", "java/lang/Comparable", "java/lang/Class", "java/lang/Throwable", "java/lang/Cloneable",
        "java/lang/AutoCloseable", "java/lang/Runnable",
        "java/lang/FunctionalInterface", "java/lang/Deprecated", "java/lang/SafeVarargs", "java/io/Serializable",
        "java/lang/annotation/Annotation", "java/util/concurrent/TimeUnit", "java/util/concurrent/Callable",
        "java/util/concurrent/atomic/AtomicInteger", "java/util/concurrent/atomic/AtomicLong",
        "java/util/concurrent/atomic/AtomicBoolean", "java/util/concurrent/atomic/AtomicReference",
        "java/util/concurrent/ConcurrentHashMap", "java/util/concurrent/ConcurrentMap",
        "java/util/concurrent/TimeoutException", "java/io/IOException", "java/io/UncheckedIOException"));
    private static final List<String> UTIL = List.of("ArrayDeque", "ArrayList", "Arrays", "BitSet", "Collection", "Collections",
        "Comparator", "Currency", "Deque", "EnumMap", "EnumSet", "HashMap", "HashSet", "Iterator", "LinkedHashMap", "LinkedHashSet",
        "LinkedList", "List", "ListIterator", "Locale", "Map", "Map$Entry", "NavigableMap", "NavigableSet", "Objects", "Optional",
        "OptionalDouble", "OptionalInt", "OptionalLong", "PriorityQueue", "Queue", "Set", "SortedMap", "SortedSet", "StringJoiner",
        "TreeMap", "TreeSet", "UUID", "AbstractMap$SimpleEntry", "AbstractMap$SimpleImmutableEntry", "IntSummaryStatistics",
        "LongSummaryStatistics", "DoubleSummaryStatistics");
    private static final Set<String> JUNIT = Set.of("org/junit/jupiter/api/Assertions", "org/junit/jupiter/api/Test",
        "org/junit/jupiter/api/DisplayName", "org/junit/jupiter/api/BeforeEach", "org/junit/jupiter/api/AfterEach",
        "org/junit/jupiter/api/BeforeAll", "org/junit/jupiter/api/AfterAll", "org/junit/jupiter/api/Nested",
        "org/junit/jupiter/api/Tag", "org/junit/jupiter/api/function/Executable",
        "org/junit/jupiter/api/function/ThrowingSupplier", "org/junit/jupiter/params/ParameterizedTest",
        "org/junit/jupiter/params/provider/CsvSource", "org/junit/jupiter/params/provider/ValueSource",
        "org/junit/jupiter/params/provider/EnumSource", "org/junit/jupiter/params/provider/EnumSource$Mode",
        "org/junit/jupiter/params/provider/NullSource", "org/junit/jupiter/params/provider/EmptySource",
        "org/junit/jupiter/params/provider/NullAndEmptySource");
    private static final Set<String> BOOTSTRAPS = Set.of("java/lang/invoke/StringConcatFactory",
        "java/lang/invoke/LambdaMetafactory", "java/lang/runtime/ObjectMethods", "java/lang/runtime/SwitchBootstraps");
    private static final Set<String> METHODS_DENIED = Set.of("java/lang/Integer.getInteger", "java/lang/Long.getLong",
        "java/lang/Boolean.getBoolean", "java/util/concurrent/TimeUnit.sleep", "java/util/concurrent/TimeUnit.timedJoin",
        "java/util/concurrent/TimeUnit.timedWait", "org/junit/jupiter/api/Assertions.assertTimeoutPreemptively");
    private static final Set<String> CLASS_METHODS = Set.of("getSimpleName", "getName", "isInstance", "desiredAssertionStatus");

    static {
        UTIL.forEach(n -> TYPES.add("java/util/" + n));
    }

    private Sandbox() {}

    static final class Refused extends RuntimeException {
        final int line;

        Refused(int line, String what) {
            super(what + " is not available here. The code under check may use values, strings, numbers, collections, "
                + "streams, dates and its own classes, but not files, network, threads, reflection or frameworks.");
            this.line = line;
        }
    }

    static final class Loader extends ClassLoader {
        private final Map<String, byte[]> classes;

        Loader(Map<String, byte[]> classes) {
            super(Sandbox.class.getClassLoader());
            this.classes = classes;
        }

        @Override
        protected Class<?> findClass(String name) throws ClassNotFoundException {
            byte[] bytes = classes.get(name);
            if (bytes == null) {
                throw new ClassNotFoundException(name);
            }
            return defineClass(name, bytes, 0, bytes.length);
        }

        Class<?> find(String name) {
            try {
                return loadClass(name);
            } catch (ClassNotFoundException e) {
                throw new IllegalStateException(e);
            }
        }
    }

    /** Checks and instruments. noteCalls adds the line and argument notes used by the first run. */
    static Map<String, byte[]> prepare(Map<String, byte[]> classes, Set<String> own, boolean noteCalls, Set<Integer> lines) {
        Map<String, byte[]> ready = new HashMap<>();
        classes.forEach((name, bytes) -> {
            if (name.startsWith("java.") || name.startsWith("org.junit.") || name.startsWith("blindspots.worker")) {
                throw new Refused(0, "The package of " + name);
            }
            ClassReader reader = new ClassReader(bytes);
            ClassWriter writer = new ClassWriter(reader, ClassWriter.COMPUTE_MAXS);
            reader.accept(new Guard(writer, own, noteCalls, lines), ClassReader.EXPAND_FRAMES);
            ready.put(name, writer.toByteArray());
        });
        return ready;
    }

    private static final class Guard extends ClassVisitor {
        private final Set<String> own;
        private final boolean noteCalls;
        private final Set<Integer> lines;
        private String name;
        private int line;

        Guard(ClassVisitor next, Set<String> own, boolean noteCalls, Set<Integer> lines) {
            super(Opcodes.ASM9, next);
            this.own = own;
            this.noteCalls = noteCalls;
            this.lines = lines;
        }

        private void type(String internal) {
            if (internal == null) {
                return;
            }
            if (internal.startsWith("[")) {
                type(Type.getType(internal));
                return;
            }
            boolean exception = internal.matches("java/(lang|util)/[A-Za-z]+(Exception|Error)");
            boolean library = internal.matches("java/(math|time|time/(format|temporal|chrono)|util/(function|stream|regex))/[A-Za-z$]+");
            if (!own.contains(internal.replace('/', '.')) && !TYPES.contains(internal) && !JUNIT.contains(internal)
                && !exception && !library) {
                throw new Refused(line, internal.replace('/', '.').replace('$', '.'));
            }
        }

        private void type(Type type) {
            switch (type.getSort()) {
                case Type.OBJECT -> type(type.getInternalName());
                case Type.ARRAY -> type(type.getElementType());
                case Type.METHOD -> {
                    type(type.getReturnType());
                    for (Type t : type.getArgumentTypes()) {
                        type(t);
                    }
                }
                default -> { }
            }
        }

        private void member(String owner, String method, String descriptor) {
            type(owner);
            type(Type.getType(descriptor));
            boolean classMethod = owner.equals("java/lang/Class") && !CLASS_METHODS.contains(method);
            if (classMethod || METHODS_DENIED.contains(owner + "." + method) || method.equals("parallel")
                || method.equals("parallelStream")) {
                throw new Refused(line, owner.replace('/', '.') + "." + method);
            }
        }

        private void constant(Object value) {
            if (value instanceof Type t) {
                type(t);
            } else if (value instanceof Handle h) {
                if (h.getDesc().startsWith("(")) {
                    member(h.getOwner(), h.getName(), h.getDesc());
                } else {
                    type(h.getOwner());
                }
            } else if (value instanceof ConstantDynamic) {
                throw new Refused(line, "A computed class constant");
            }
        }

        private AnnotationVisitor annotation(String descriptor, AnnotationVisitor next) {
            type(Type.getType(descriptor));
            return new AnnotationVisitor(Opcodes.ASM9, next) {
                @Override
                public void visit(String key, Object value) {
                    constant(value);
                    super.visit(key, value);
                }

                @Override
                public void visitEnum(String key, String type, String value) {
                    type(Type.getType(type));
                    super.visitEnum(key, type, value);
                }

                @Override
                public AnnotationVisitor visitAnnotation(String key, String type) {
                    return annotation(type, super.visitAnnotation(key, type));
                }

                @Override
                public AnnotationVisitor visitArray(String key) {
                    return annotation(descriptor, super.visitArray(key));
                }
            };
        }

        @Override
        public void visit(int version, int access, String name, String signature, String parent, String[] interfaces) {
            this.name = name;
            type(parent);
            for (String i : interfaces) {
                type(i);
            }
            super.visit(version, access, name, signature, parent, interfaces);
        }

        @Override
        public AnnotationVisitor visitAnnotation(String descriptor, boolean visible) {
            return annotation(descriptor, super.visitAnnotation(descriptor, visible));
        }

        @Override
        public AnnotationVisitor visitTypeAnnotation(int ref, TypePath path, String descriptor, boolean visible) {
            return annotation(descriptor, super.visitTypeAnnotation(ref, path, descriptor, visible));
        }

        @Override
        public RecordComponentVisitor visitRecordComponent(String name, String descriptor, String signature) {
            type(Type.getType(descriptor));
            return super.visitRecordComponent(name, descriptor, signature);
        }

        @Override
        public FieldVisitor visitField(int access, String field, String descriptor, String signature, Object value) {
            type(Type.getType(descriptor));
            return new FieldVisitor(Opcodes.ASM9, super.visitField(access, field, descriptor, signature, value)) {
                @Override
                public AnnotationVisitor visitAnnotation(String d, boolean visible) {
                    return annotation(d, super.visitAnnotation(d, visible));
                }
            };
        }

        @Override
        public MethodVisitor visitMethod(int access, String method, String descriptor, String signature, String[] exceptions) {
            if ((access & Opcodes.ACC_NATIVE) != 0) {
                throw new Refused(line, "A native method");
            }
            type(Type.getType(descriptor));
            for (String e : exceptions == null ? new String[0] : exceptions) {
                type(e);
            }
            MethodVisitor next = super.visitMethod(access, method, descriptor, signature, exceptions);
            return new Body(next, access, method, descriptor);
        }

        private final class Body extends GeneratorAdapter {
            private final Set<Label> seen = new HashSet<>();
            private final String key;
            private final boolean note;
            private int pendingLine;

            Body(MethodVisitor next, int access, String method, String descriptor) {
                super(Opcodes.ASM9, next, access, method, descriptor);
                this.key = name.replace('/', '.') + "." + method + descriptor;
                this.note = noteCalls && !method.equals("<clinit>") && (access & Opcodes.ACC_SYNTHETIC) == 0;
            }

            private void step() {
                super.visitMethodInsn(Opcodes.INVOKESTATIC, METER, "step", "()V", false);
            }

            @Override
            public AnnotationVisitor visitAnnotation(String d, boolean visible) {
                return annotation(d, super.visitAnnotation(d, visible));
            }

            @Override
            public AnnotationVisitor visitParameterAnnotation(int parameter, String d, boolean visible) {
                return annotation(d, super.visitParameterAnnotation(parameter, d, visible));
            }

            @Override
            public void visitCode() {
                super.visitCode();
                step();
                if (note) {
                    super.visitLdcInsn(key);
                    loadArgArray();
                    super.visitMethodInsn(Opcodes.INVOKESTATIC, METER, "call", "(Ljava/lang/String;[Ljava/lang/Object;)V", false);
                }
            }

            @Override
            public void visitLineNumber(int number, Label start) {
                super.visitLineNumber(number, start);
                line = number;
                if (noteCalls) {
                    lines.add(number);
                    pendingLine = number;
                }
            }

            // A stack frame may follow the line marker, so the call has to wait for the next instruction.
            private void noteLine() {
                if (pendingLine > 0) {
                    push(pendingLine);
                    super.visitMethodInsn(Opcodes.INVOKESTATIC, METER, "line", "(I)V", false);
                    pendingLine = 0;
                }
            }

            @Override
            public void visitInsn(int opcode) {
                noteLine();
                super.visitInsn(opcode);
            }

            @Override
            public void visitIntInsn(int opcode, int operand) {
                noteLine();
                super.visitIntInsn(opcode, operand);
            }

            @Override
            public void visitVarInsn(int opcode, int variable) {
                noteLine();
                super.visitVarInsn(opcode, variable);
            }

            @Override
            public void visitIincInsn(int variable, int increment) {
                noteLine();
                super.visitIincInsn(variable, increment);
            }

            @Override
            public void visitTableSwitchInsn(int min, int max, Label other, Label... labels) {
                noteLine();
                super.visitTableSwitchInsn(min, max, other, labels);
            }

            @Override
            public void visitLookupSwitchInsn(Label other, int[] keys, Label[] labels) {
                noteLine();
                super.visitLookupSwitchInsn(other, keys, labels);
            }

            @Override
            public void visitLabel(Label label) {
                seen.add(label);
                super.visitLabel(label);
            }

            @Override
            public void visitJumpInsn(int opcode, Label label) {
                noteLine();
                if (seen.contains(label)) {
                    step();
                }
                super.visitJumpInsn(opcode, label);
            }

            @Override
            public void visitTypeInsn(int opcode, String type) {
                noteLine();
                type(type);
                super.visitTypeInsn(opcode, type);
            }

            @Override
            public void visitMultiANewArrayInsn(String descriptor, int dimensions) {
                noteLine();
                type(Type.getType(descriptor));
                super.visitMultiANewArrayInsn(descriptor, dimensions);
            }

            @Override
            public void visitFieldInsn(int opcode, String owner, String field, String descriptor) {
                noteLine();
                type(owner);
                type(Type.getType(descriptor));
                super.visitFieldInsn(opcode, owner, field, descriptor);
            }

            @Override
            public void visitMethodInsn(int opcode, String owner, String method, String descriptor, boolean isInterface) {
                noteLine();
                member(owner, method, descriptor);
                super.visitMethodInsn(opcode, owner, method, descriptor, isInterface);
            }

            @Override
            public void visitInvokeDynamicInsn(String method, String descriptor, Handle bootstrap, Object... arguments) {
                noteLine();
                if (!BOOTSTRAPS.contains(bootstrap.getOwner())) {
                    throw new Refused(line, bootstrap.getOwner().replace('/', '.'));
                }
                type(Type.getType(descriptor));
                for (Object a : arguments) {
                    constant(a);
                }
                super.visitInvokeDynamicInsn(method, descriptor, bootstrap, arguments);
            }

            @Override
            public void visitLdcInsn(Object value) {
                noteLine();
                constant(value);
                super.visitLdcInsn(value);
            }

            @Override
            public void visitTryCatchBlock(Label start, Label end, Label handler, String type) {
                type(type);
                super.visitTryCatchBlock(start, end, handler, type);
            }
        }
    }
}
