# 가상 폰 연동 테스트

안드로이드 에뮬레이터(가상 폰)와 시험용 PC 앱으로 폰↔PC 연동을 확인한다. 2026-12-13 처음 해 봤다.

## 준비 (한 번)
- AVD `deskhook_test`: `system-images;android-36;google_apis;x86_64`, 램 2GB. 하드웨어 가속은 WHPX.
- 에뮬레이터는 창 없이 띄운다: `emulator -avd deskhook_test -no-window -no-audio -no-boot-anim -gpu swiftshader_indirect -no-snapshot-save` (백그라운드).

## 순서
1. 시험용 PC를 띄운다: `python tools/sim/pc_harness.py PC-A 47810 47910` (백그라운드).
   - 임시 설정 폴더(`%TEMP%\deskhook-sim-<이름>`)를 써서 실제 설치본과 섞이지 않는다. 창은 화면 밖에서만 그린다.
   - 제어 주소 `http://127.0.0.1:<제어포트>/`: `state`, `sms?to=&body=`, `clip?text=`, `file?path=`, `dismiss?key=`,
     `setting?key=&value=1`, `presence?idle=0`, `shot?page=&out=`, `quit`.
2. APK를 설치하고 권한을 준다: `adb install -r -g android/dist/Deskhook.apk`,
   `adb shell cmd notification allow_listener com.ninerow.deskhook/com.ninerow.deskhook.NotifListener`.
3. 폰 앱에서 "IP로 추가" → `10.0.2.2:47810` → 코드(`state`의 code) 입력. `tap.sh "<글자>"`·`ui.sh`로 누른다.
   - 에뮬레이터 안에서 PC는 `10.0.2.2`다. UDP 자동 찾기는 에뮬레이터 NAT를 넘지 못한다.
4. 시험
   - 알림: `adb shell "cmd notification post -t '제목' tag '내용'"` (adb shell은 따옴표를 한 번 더 싸야 한다).
   - 받은 문자: `adb emu sms send 01023456789 "text"` → 기본 문자 앱 알림 → `sms_from`.
   - 폰→PC 파일: adb로 준 content URI는 권한이 없어 실패한다. 파일 앱(DocumentsUI)에서 길게 눌러 공유 → Deskhook.
   - PC 두 대: 두 번째 하네스를 다른 포트(47820/47920)로 띄우고 같은 폰에 연결.

## 확인 못 하는 것
실제 Wi-Fi 자동 찾기, 제조사 배터리 절약에 따른 끊김, 통신사로 실제 문자가 나가는지.
