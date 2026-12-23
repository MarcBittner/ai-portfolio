plugins {
    kotlin("jvm") version "1.9.25"
    application
}

repositories { mavenCentral() }

dependencies {
    implementation("com.fasterxml.jackson.module:jackson-module-kotlin:2.17.2")
    testImplementation(kotlin("test-junit5"))
}

kotlin { jvmToolchain(21) }
application { mainClass.set("clinicscreens.MainKt") }
tasks.test { useJUnitPlatform() }
