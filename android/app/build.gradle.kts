// 앱 모듈 빌드 파일
// 이름을 바꿀 때: 앱 id는 아래 APP_ID 한 곳, 화면에 보이는 이름은 res/values*/strings.xml 의 app_name 한 곳만 고친다.
val APP_ID = "com.ninerow.deskhook"

plugins {
    id("com.android.application")
}

android {
    namespace = "com.ninerow.deskhook"   // 코드 패키지(앱 id와 따로 둔다. 앱 id를 바꿔도 그대로 둔다)
    compileSdk = 36

    defaultConfig {
        applicationId = APP_ID
        minSdk = 29
        targetSdk = 36
        versionCode = 11
        versionName = "0.1.11"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        buildConfig = true
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

dependencies {
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
}
