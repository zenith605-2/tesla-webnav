plugins {
    id("com.android.application")
    kotlin("android")
}

android {
    namespace = "app.zenith.navrec"
    compileSdk = 36
    defaultConfig {
        applicationId = "app.zenith.navrec"
        minSdk = 29
        targetSdk = 35
        versionCode = 1
        versionName = "0.2.0"
        // 개발용 주행 기록 키: 커밋하지 않는 ../.log_token 에서 빌드할 때만 읽음
        val tok = rootProject.file("../.log_token").let { if (it.exists()) it.readText().trim() else "" }
        buildConfigField("String", "LOG_TOKEN", "\"" + tok + "\"")
    }
    buildFeatures { buildConfig = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

kotlin { compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) } }

dependencies {
    implementation("com.google.android.gms:play-services-mlkit-text-recognition-korean:16.0.1") // 모델은 Play 서비스가 받음 (앱 50MB → 작게, 원격으로 보낼 수 있게)
}
