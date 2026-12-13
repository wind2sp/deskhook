# Deskhook 기획서

## 한 줄 목적
Windows '휴대폰과 연결'보다 가볍고 빠르게, **같은 Wi-Fi 안에서만** 안드로이드 폰과 PC를 잇는 개인용 브릿지.
클라우드·계정 없이 공유기 안에서 직접 통신한다.

## 사용자
본인(개인용). 폰 앱은 직접 빌드한 APK를 설치(사이드로딩)한다 → 문자 발송 권한을 플레이스토어 심사 없이 쓴다.

## MVP 기능
| 기능 | 폰 → PC | PC → 폰 |
|---|---|---|
| 알림 확인 | 폰에 오는 알림(앱 이름·제목·내용)을 PC 목록과 Windows 알림으로 | — |
| 문자 발송 | — | PC에서 번호·내용 입력 → 폰이 SMS 발송, 결과 회신 |
| 클립보드 | 공유하기 메뉴 / 상단 고정 알림의 「PC로 클립보드」 | PC에서 복사하면 자동으로 폰 클립보드에(켜고 끄기) |
| 파일·사진 | 공유하기 메뉴 → PC `다운로드\Deskhook` | PC 창에 끌어 놓기·「파일 보내기」 → 폰 `Download/Deskhook` |

뒤로 미룸: 문자 받기·대화 목록, 알림에서 바로 답장, 연락처 검색, 통화 알림, 암호화(TLS), 여러 폰 동시 연결, iOS.

## 구조
```
[Android 앱 (Kotlin)]                         [PC 앱 (Python, 트레이 상주)]
  BridgeService (Foreground, connectedDevice) ── WebSocket /ws ──  aiohttp 서버 :47800
  NotifListener (NotificationListenerService)    실시간 이벤트       tkinter 창 + pystray 트레이
  ShareActivity (공유하기 받기)                 ── HTTP POST /upload ─ 파일 받기
  ClipActivity (투명, 클립보드 읽기용)          ── HTTP GET /files/<id> 파일 내려받기
  자동 찾기: UDP 브로드캐스트 47801 "PB?" → PC가 이름·포트 회신
```
- 메시지는 JSON 한 줄: `{"t": "notif"|"clip"|"sms_send"|"sms_result"|"file_offer"|"hello"|"ping", ...}`
- 저장: PC `%APPDATA%\Deskhook\config.json`(기기 토큰), 받은 파일 `%USERPROFILE%\Downloads\Deskhook`.

## 짝짓기·보안
- PC 창에 6자리 코드(5분마다 바뀜) → 폰에서 PC를 고르고 코드 입력 → PC가 긴 토큰 발급, 이후 모든 요청에 토큰.
- 코드 5번 틀리면 1분 잠금. PC에서 기기 「연결 끊기·삭제」 가능.
- 한계(MVP): 공유기 안 평문 통신. 공용 Wi-Fi에서는 쓰지 말 것 → 다음 단계에서 TLS(자체 인증서 지문 고정).

## 안드로이드 제약 반영
- Android 12+ 백그라운드 네트워크 끊김 → Foreground Service + 고정 알림, 끊기면 2→30초 간격 재연결.
- Android 10+ 백그라운드 클립보드 읽기 금지 → 알림 버튼이 투명 Activity를 잠깐 띄워 읽고 닫는다 / 공유하기.
- 알림 읽기는 사용자가 설정에서 「알림 접근 허용」, 문자는 SEND_SMS 런타임 권한.
- minSdk 29(Android 10), targetSdk 36.

## 배포
- PC: PyInstaller onefile `Deskhook.exe`, 자동 업데이트 `https://gdra.mycafe24.com/deskhook/release/` (업로드는 확인 후).
- 폰: `Deskhook.apk`(디버그 서명으로 시작) — PC 앱 「폰 앱 설치」가 같은 Wi-Fi로 APK를 내려줄 수 있게 `/app.apk` 제공.

## 완료 기준
1. PC `--selftest` 통과, exe 빌드, 창·트레이 화면 확인
2. APK 빌드 성공
3. 가짜 폰 클라이언트(파이썬 시험 스크립트)로 짝짓기 → 알림 → 클립보드 → 파일 양방향 → 문자 명령 왕복 자동 시험 통과
4. 실제 폰 설치·확인은 사용자와 함께
