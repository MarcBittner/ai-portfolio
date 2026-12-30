# Agent Action Gate

[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Kotlin 1.9](https://img.shields.io/badge/Kotlin-1.9-7F52FF?logo=kotlin&logoColor=white)](https://kotlinlang.org/)

An assistant built into a phone's operating system can send, delete and pay with little
prompting. Before it does, somebody has to decide what it may do. Here you set a rule for
each action and three system-wide guards, run them against ten situations, and see which
limits are unsafe and which are too strict to be useful.

The phone, the people and the situations are made up. No real device is touched.

## Try it

1. Press **Guided tour**, or load **First draft: allow everything** and press **Run the situations**.
2. Load **Suggested limits** and run again.
3. Under **Follow one call**, pick an action, a caller and a reason, and read each check in order.
4. Under **What the platform team gets**, read the AIDL interface, permissions, service and SELinux lines drawn from your rules.

## What it is and is not

The decision is a Kotlin function ([Policy.kt](src/main/kotlin/gate/Policy.kt)) in the order a
system service would check: caller, rule, where the instruction came from, lock screen,
whether the owner asked. The generated Android files are sketches to argue over. They were not
compiled against an AOSP tree, and nothing here runs on a phone.

## Run it

JDK 21 and Gradle 8.10:

```
gradle test
gradle run
```

Then open http://localhost:8080.
