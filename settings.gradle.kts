import org.gradle.api.artifacts.ResolutionStrategy

pluginManagement {
    repositories {
        gradlePluginPortal()
        google()
        mavenCentral()
    }
}
plugins {
    id("org.gradle.toolchains.foojay-resolver-convention") version("1.0.0")
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
        mavenLocal()
    }
}

// Keep transitive dependencies on patched releases reported by Dependabot.
val patchedVersions =
    mapOf(
        "com.fasterxml.jackson.core:jackson-annotations" to "2.23",
        "com.fasterxml.jackson.core:jackson-core" to "2.23.1",
        "com.fasterxml.jackson.core:jackson-databind" to "2.23.1",
        "com.google.guava:guava" to "33.8.0-jre",
        "com.google.protobuf:protobuf-java" to "3.25.9",
        "com.google.protobuf:protobuf-java-util" to "3.25.9",
        "com.google.protobuf:protobuf-javalite" to "3.25.9",
        "com.google.protobuf:protobuf-kotlin" to "3.25.9",
        "com.google.protobuf:protobuf-kotlin-lite" to "3.25.9",
        "commons-io:commons-io" to "2.22.0",
        "io.netty:netty-buffer" to "4.1.142.Final",
        "io.netty:netty-codec" to "4.1.142.Final",
        "io.netty:netty-codec-http" to "4.1.142.Final",
        "io.netty:netty-codec-http2" to "4.1.142.Final",
        "io.netty:netty-codec-socks" to "4.1.142.Final",
        "io.netty:netty-common" to "4.1.142.Final",
        "io.netty:netty-handler" to "4.1.142.Final",
        "io.netty:netty-handler-proxy" to "4.1.142.Final",
        "io.netty:netty-resolver" to "4.1.142.Final",
        "io.netty:netty-transport" to "4.1.142.Final",
        "io.netty:netty-transport-native-unix-common" to "4.1.142.Final",
        "org.apache.commons:commons-compress" to "1.28.0",
        "org.bitbucket.b_c:jose4j" to "0.9.7",
        "org.bouncycastle:bcpkix-jdk18on" to "1.87",
        "org.bouncycastle:bcprov-jdk18on" to "1.87",
        "org.bouncycastle:bcutil-jdk18on" to "1.87",
        "org.jdom:jdom2" to "2.0.6.1",
        "org.jetbrains.kotlin:kotlin-gradle-plugin" to "2.4.21",
    )

val applyPatchedVersions: (ResolutionStrategy) -> Unit = { strategy ->
    patchedVersions.forEach { (module, version) -> strategy.force("$module:$version") }
}

gradle.beforeProject {
    buildscript.configurations.configureEach {
        resolutionStrategy { applyPatchedVersions(this) }
    }
    configurations.configureEach { resolutionStrategy { applyPatchedVersions(this) } }
}

rootProject.name = "Seal"
include (":app")
include(":color")
