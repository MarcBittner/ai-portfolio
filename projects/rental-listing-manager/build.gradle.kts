plugins {
    kotlin("jvm") version "1.9.25"
    application
}

repositories { mavenCentral() }

dependencies {
    implementation("com.h2database:h2:2.2.224")
    implementation("com.fasterxml.jackson.module:jackson-module-kotlin:2.17.2")
    testImplementation(kotlin("test-junit5"))
}

kotlin { jvmToolchain(21) }
application { mainClass.set("lister.MainKt") }
tasks.test { useJUnitPlatform() }
