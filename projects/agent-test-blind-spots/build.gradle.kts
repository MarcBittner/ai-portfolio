subprojects {
    apply(plugin = "java")
    repositories { mavenCentral() }
    configure<JavaPluginExtension> { toolchain { languageVersion.set(JavaLanguageVersion.of(21)) } }
    tasks.withType<JavaCompile> { options.compilerArgs.add("-Xlint:all,-serial,-processing,-classfile") }
    tasks.withType<Test> {
        useJUnitPlatform()
        maxParallelForks = 3
        testLogging { events("failed"); exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL }
    }
}
