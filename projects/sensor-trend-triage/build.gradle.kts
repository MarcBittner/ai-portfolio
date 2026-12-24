plugins {
    kotlin("jvm") version "1.9.25"
    application
}

repositories { mavenCentral() }

dependencies {
    implementation("org.postgresql:postgresql:42.7.4")
    testImplementation(kotlin("test-junit5"))
}

kotlin { jvmToolchain(21) }
application { mainClass.set("triage.AppKt") }
tasks.test { useJUnitPlatform() }
