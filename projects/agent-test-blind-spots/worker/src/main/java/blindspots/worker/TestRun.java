package blindspots.worker;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.engine.JupiterTestEngine;
import org.junit.platform.engine.TestExecutionResult;
import org.junit.platform.engine.discovery.DiscoverySelectors;
import org.junit.platform.engine.support.descriptor.MethodSource;
import org.junit.platform.launcher.Launcher;
import org.junit.platform.launcher.TestExecutionListener;
import org.junit.platform.launcher.TestIdentifier;
import org.junit.platform.launcher.core.LauncherConfig;
import org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder;
import org.junit.platform.launcher.core.LauncherFactory;

/** Runs the test classes with JUnit itself. Result: test method name to failure text, null when it passed. */
final class TestRun {
    private static final Launcher LAUNCHER = LauncherFactory.create(LauncherConfig.builder()
        .enableTestEngineAutoRegistration(false).enableLauncherSessionListenerAutoRegistration(false)
        .enableLauncherDiscoveryListenerAutoRegistration(false).enablePostDiscoveryFilterAutoRegistration(false)
        .enableTestExecutionListenerAutoRegistration(false).addTestEngines(new JupiterTestEngine()).build());

    private TestRun() {}

    static Map<String, String> run(Sandbox.Loader loader, Iterable<String> testClasses) {
        List<Class<?>> classes = new ArrayList<>();
        testClasses.forEach(n -> classes.add(loader.find(n)));
        Map<String, String> results = new LinkedHashMap<>();
        Meter.allow(Meter.TEST_STEPS);
        LAUNCHER.execute(LauncherDiscoveryRequestBuilder.request()
            .selectors(classes.stream().map(DiscoverySelectors::selectClass).toList()).build(), new TestExecutionListener() {
                @Override
                public void executionStarted(TestIdentifier id) {
                    // Each test has its own allowance, so one endless loop does not fail the tests after it.
                    Meter.allow(Meter.TEST_STEPS);
                }

                @Override
                public void executionFinished(TestIdentifier id, TestExecutionResult result) {
                    MethodSource source = id.getSource().filter(MethodSource.class::isInstance).map(MethodSource.class::cast).orElse(null);
                    boolean failed = result.getStatus() != TestExecutionResult.Status.SUCCESSFUL;
                    if (source == null && !failed) {
                        return;
                    }
                    String name = source == null ? id.getDisplayName() : source.getMethodName();
                    results.putIfAbsent(name, null);
                    if (failed && results.get(name) == null) {
                        results.put(name, text(result.getThrowable().orElse(null)));
                    }
                }
            });
        return results;
    }

    private static String text(Throwable t) {
        if (t == null) {
            return "failed";
        }
        String message = t.getMessage() == null ? "" : t.getMessage();
        String text = t instanceof AssertionError || t instanceof Meter.StepLimit ? message : t.getClass().getSimpleName() + ": " + message;
        return text.length() > 300 ? text.substring(0, 300) + "..." : text;
    }
}
