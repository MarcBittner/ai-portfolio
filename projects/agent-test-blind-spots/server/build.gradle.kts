plugins { application }

dependencies {
    implementation(platform("org.springframework.boot:spring-boot-dependencies:3.3.5"))
    implementation("org.springframework.boot:spring-boot-starter-web")
    testImplementation("org.springframework.boot:spring-boot-test-autoconfigure")
    testImplementation("org.springframework:spring-test")
    testImplementation("org.junit.jupiter:junit-jupiter")
    testImplementation("org.assertj:assertj-core")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

application { mainClass.set("blindspots.server.App") }

tasks.compileJava { options.compilerArgs.add("-parameters") }

// The server starts the worker as its own process, so its tests need the worker's jars on disk.
tasks.test {
    dependsOn(":worker:installDist")
    inputs.dir(rootProject.file("worker/build/install/worker/lib"))
    systemProperty("worker.lib", rootProject.file("worker/build/install/worker/lib").path)
}
