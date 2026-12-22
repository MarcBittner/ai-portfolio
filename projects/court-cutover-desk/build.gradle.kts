plugins { java }

repositories { mavenCentral() }

dependencies {
    implementation("com.h2database:h2:2.3.232")
    implementation("org.apache.velocity:velocity-engine-core:2.4.1")
    implementation("org.apache.groovy:groovy:4.0.23")
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
    runtimeOnly("org.slf4j:slf4j-nop:2.0.16")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.3")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

java { toolchain { languageVersion = JavaLanguageVersion.of(21) } }
tasks.test { useJUnitPlatform() }

tasks.jar {
    archiveFileName.set("app.jar")
    manifest { attributes["Main-Class"] = "courtcutover.Web" }
    duplicatesStrategy = DuplicatesStrategy.EXCLUDE
    from(configurations.runtimeClasspath.get().map { if (it.isDirectory) it else zipTree(it) })
    exclude("META-INF/*.SF", "META-INF/*.DSA", "META-INF/*.RSA", "module-info.class")
}
