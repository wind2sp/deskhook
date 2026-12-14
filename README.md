# Deskhook

안드로이드 폰과 Windows PC를 같은 Wi-Fi 안에서 바로 연결해 알림, 문자, 클립보드, 파일을 주고받는 프로그램입니다.
계정과 인터넷 서버가 없고, 폰 하나에 PC 여러 대를 연결하면 모든 PC가 같은 알림·클립보드·보낸 문자·설정을 봅니다.

> 이름은 아직 정하는 중입니다(임시 이름 Deskhook). 후보와 조사: [docs/NAME_RESEARCH.md](docs/NAME_RESEARCH.md)

## 하는 일

| 기능 | 폰 → PC | PC → 폰 |
|---|---|---|
| 알림 | 폰 알림을 PC 목록과 Windows 알림으로 | PC에서 지우면 그룹의 모든 PC에서 지워짐(설정하면 폰에서도) |
| 문자 | — | PC에서 번호와 내용을 쓰면 폰이 보냄. 보낸 기록은 모든 PC에 같게 |
| 클립보드(글·사진) | 빠른 설정 타일·폰 알림의 'PC로 클립보드', 공유하기 | PC에서 복사하면 폰과 다른 PC에도(사진은 폰에만) |
| 파일 | 공유하기 → 지금 쓰는 PC·고른 PC·모든 PC | 창에 끌어다 놓기, '폰으로 파일 보내기' |

## 설치

- PC: [Releases](https://github.com/wind2sp/deskhook/releases)의 `Deskhook-win64-setup.exe`를 권합니다. 관리자 권한 없이 이 계정에 설치됩니다.
  `Deskhook-win64.zip`은 설치 없이 쓰는 판입니다. 폰에서 받은 파일은 `내려받기\Deskhook 받은 파일`에 저장되며,
  프로그램 폴더와 겹치면 Deskhook이 받는 폴더를 자동으로 옮깁니다.
- 폰: Releases의 `Deskhook-android.apk`. 그다음부터는 연결된 PC에서 자동 업데이트됩니다.

## 여러 PC

노트북 두 대가 같은 폰에 연결되어 있으면 둘은 같은 그룹입니다. 알림·클립보드·보낸 문자·설정이 모두 같고,
소리와 팝업은 지금 키보드·마우스를 쓰는 PC에서만 나옵니다. 나중에 켠 PC도 연결되자마자 같은 상태가 됩니다.
자세한 동작: [docs/MULTI_PC.md](docs/MULTI_PC.md) · 통신 규약: [docs/PROTOCOL.md](docs/PROTOCOL.md)

## 구성

- `deskhook_app/` — PC 앱 (Python, PySide6, aiohttp). 알림 영역에 머물며 포트 47800(TCP)·47801(UDP)에서 폰을 기다립니다.
- `android/` — 폰 앱 (Kotlin). 연결된 모든 PC와 동시에 연결을 유지하는 그룹의 중심입니다.
- `tests/test_multi_pc.py` — 가짜 폰과 PC 세 대로 그룹 동작을 확인하는 시험

## 만들기

```
python -m pip install -r requirements.txt
python deskhook_main.py --selftest
python tests/test_multi_pc.py
python build.py                      # dist/Deskhook/Deskhook.exe, dist/Deskhook-win64.zip
python packaging/installer/make_installer.py   # dist/Deskhook-win64-setup.exe (NSIS 3)
```

폰 앱은 `android/`에서 `gradlew assembleDebug`(JDK 17, Android SDK 36).

## 알아 둘 것

- 이 버전은 공유기 안 통신을 암호화하지 않습니다. 집이나 사무실처럼 믿을 수 있는 Wi-Fi에서 쓰세요. ([PRIVACY.md](PRIVACY.md))
- 문자 보내기는 직접 설치한 폰 앱(APK)에서 문자 권한을 허용해야 합니다. 안드로이드가 'SMS에 대한 앱의 액세스가 거부됨'으로 막으면
  폰 설정 → 애플리케이션 → Deskhook → 오른쪽 위 ⋮ → '제한된 설정 허용'을 누른 뒤 다시 허용하세요(삼성 '자동 차단'이 켜져 있으면 잠깐 끄기).
- 처음 실행하면 Windows 방화벽이 네트워크 접근을 물을 수 있습니다. '개인 네트워크'를 허용하세요.

## 라이선스

GPL-3.0-or-later · 개발 NINEROW partners (wind2sp) · 문의 wind2sp@9rowpar.com · 오픈소스 고지 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
