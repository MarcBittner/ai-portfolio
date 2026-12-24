plugins { application }

dependencies {
    implementation("org.ow2.asm:asm-commons:9.7.1")
    implementation("org.junit.jupiter:junit-jupiter:5.11.3")
    implementation("org.junit.jupiter:junit-jupiter-engine:5.11.3")
    implementation("org.junit.platform:junit-platform-launcher:1.11.3")
}

application { mainClass.set("blindspots.worker.Main") }
