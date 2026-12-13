# 컨셉 (가제 PhoneBridge → 추천 이름 Naran)

- 작성일: 2026-12-13. 별(★) 수는 같은 날 GitHub API로 확인한 값.
- 표시: (확인 필요) = 공식 문서로 최신 상태를 다시 봐야 하는 항목.

## 1. 비교 대상

| 제품 | 만든 곳 / 공개 | 하는 일 | 연결 방식 | 계정 | 좋은 점 | 아쉬운 점 |
|---|---|---|---|---|---|---|
| Microsoft 휴대폰과 연결(Phone Link) + Windows와 연결 앱 | Microsoft, 비공개 소스, 무료 | 문자 읽기·답장, 알림 확인·고정·닫기, 최근 사진 2,000장, 통화, (일부 기기) 앱 화면 | Microsoft 서비스 경유 + 근거리 연결 | **Microsoft 계정 필수**(PC·폰 같은 계정) | Windows에 기본 포함, 기능 폭이 넓음, 삼성 등 제조사 연동 | 계정 로그인 필요, 여러 안드로이드 프로필·회사 계정 미지원, 연결 과정이 무겁다는 사용자 의견이 있음 |
| KDE Connect | KDE, 오픈소스(GPL), 무료 | 알림 동기화·답장, 문자, 클립보드 공유, 파일 전송, 원격 입력, 배터리 표시 | 같은 네트워크 직접 연결(TLS) | 없음 | 계정 없음, 리눅스·Windows·macOS 지원, 기능 많음 | Windows판은 KDE 프레임워크 기반이라 설치가 큰 편(확인 필요), 기능이 많아 설정 항목이 많음 |
| Samsung Flow / 갤럭시 연동 | 삼성전자(국내 기업), 비공개 소스 | 파일 전송, 알림 동기화, 복사·붙여넣기, 화면 미러링 | Wi-Fi·블루투스·USB | 삼성 계정(기능별, 확인 필요) | 갤럭시 기기와 깊게 통합 | 갤럭시·특정 PC 위주. 삼성은 2025년 One UI 7부터 'DeX for Windows'를 종료하고 Windows와 연결을 권장(Flow 자체 종료 공지는 찾지 못함) |
| Pushbullet | Pushbullet, 비공개 소스 | 알림 미러링, 문자, 범용 복사·붙여넣기, 파일 푸시 | 클라우드 서버 경유 | 계정 필수 | 다른 네트워크에서도 동작, 브라우저 확장 | 2015년부터 Pro 유료(당시 월 4.99달러·연 39.99달러), 무료는 메시지 월 100건 제한 — 현재 가격은 확인 필요 |
| LocalSend | 오픈소스(Apache-2.0), **103,647★** | 근거리 파일·텍스트 보내기 | 같은 네트워크 직접 연결(HTTPS) | 없음 | 모든 OS 지원, 설치 즉시 사용, 매우 단순 | 파일 보내기 전용 — 알림·문자·자동 클립보드는 범위 밖 |
| scrcpy (참고) | Genymobile, 오픈소스(Apache-2.0), **157,279★** | 폰 화면을 PC에 띄우고 조작 | USB·ADB(무선 ADB 가능) | 없음 | 지연이 적고 가벼움, 폰에 앱 설치 불필요 | 화면 미러링 도구 — 알림 목록·문자 보내기 UI는 없음, 개발자 옵션(ADB) 필요 |
| (국내 독립 제품) | — | — | — | — | 이번 검색에서 삼성 외에 국내에서 만든 폰-PC 연동 독립 앱은 찾지 못함(확인 필요) | — |

GitHub 별 수 참고: KDE Connect는 개발이 invent.kde.org에서 이뤄지고 GitHub는 미러다(kdeconnect-kde 4,260★, kdeconnect-android 1,557★). 별 수로 다른 프로젝트와 바로 비교하기 어렵다.
Intel Unison(폰-PC 연동)은 Intel이 서비스를 종료했다.

## 2. 이 프로그램의 핵심 가치 3가지

1. **공유기 밖으로 나가지 않는다** — 계정·클라우드·서버가 없다. 폰과 PC가 같은 Wi-Fi에서 직접 주고받고, 짝짓기는 PC 화면의 6자리 코드로 끝난다.
2. **매일 쓰는 네 가지만, 가볍게** — 알림 보기, PC에서 문자 보내기, 클립보드, 파일·사진. 트레이에 상주하는 작은 exe 하나와 APK 하나.
3. **열어 보고 고칠 수 있다** — 코드 공개, 통신은 JSON 한 줄 메시지로 문서화. 무엇이 어디로 가는지 사용자가 확인할 수 있다.

## 3. 이 프로그램만의 특징

- **한국 문자 환경 고려**: PC에서 번호·내용을 입력해 폰으로 SMS 발송 → 결과 회신. 한국어 화면이 기본(4개 언어).
- **사이드로딩 APK 전제**: 스토어 심사 정책에 묶이지 않고 SEND_SMS 권한을 쓴다. PC 앱이 같은 Wi-Fi로 APK를 내려줘 설치가 쉽다(`/app.apk`).
- **안드로이드 제약을 정면으로 다룸**: Android 10+ 백그라운드 클립보드 제한 → 알림 버튼·공유하기로 보내기, Android 12+ 백그라운드 끊김 → Foreground Service와 자동 재연결.
- **Windows 사용 습관에 맞춤**: 트레이 상주, Windows 알림으로 폰 알림 표시, 창에 끌어 놓기로 파일 보내기, 받은 파일은 `다운로드\Naran`.
- **자동 업데이트 내장**(PC exe).
- 한계를 숨기지 않음: MVP는 공유기 안 평문 통신 → 공용 Wi-Fi 비권장, 다음 단계에서 TLS(인증서 지문 고정).

## 4. GitHub 별 전략 (짧게)

- **한 줄 가치**: README 맨 위에 "계정 없이, 같은 Wi-Fi 안에서만 — 안드로이드 폰 알림·문자·클립보드·파일을 Windows PC로." 한 문장.
- **첫 화면 스크린샷**: 트레이 창(알림 목록 + 문자 보내기)과 폰 화면을 나란히 놓은 한 장, 그 아래 짝짓기→알림→파일 끌어 놓기 10초 GIF.
- **사실 그대로 비교**: 위 표를 줄여 README에 "계정 필요 / 클라우드 경유 / 문자 보내기 / 설치 크기" 칸으로 넣는다. 다른 제품에 대한 평가 문장 없이 사실과 출처만.
- **번역·기여를 쉽게**: 화면 문구를 locales 파일 하나로 모으고 `CONTRIBUTING.md`에 "번역 파일 하나 추가하면 끝" 안내, `good first issue` 라벨, 프로토콜 문서(`docs/PROTOCOL.md`)로 다른 클라이언트(리눅스·macOS) 기여 유도.
- 배포: GitHub Releases에 exe·APK와 SHA-256, 첫 실행 짧은 안내.

## 출처
- Phone Link: https://support.microsoft.com/phone-link , https://support.microsoft.com/help/4531293
- KDE Connect Windows: https://itsfoss.com/kde-connect-windows , https://github.com/KDE/kdeconnect-kde/
- Samsung DeX for Windows 종료: https://www.windowscentral.com/software-apps/windows-11/samsung-is-killing-dex-for-windows-suggests-microsoft-phone-link-as-a-replacement , https://www.samsung.com/au/support/apps-services/changes-connecting-mobile-devices-to-pc/
- Samsung Flow: https://www.samsung.com/sec/apps/samsung-flow
- Pushbullet Pro: https://blog.pushbullet.com/2015/11/17/introducing-pushbullet-pro/
- Intel Unison 종료: https://www.tomshardware.com/software/intel-discontinues-unison-app-for-connecting-pcs-and-smartphones
- LocalSend: https://github.com/localsend/localsend , scrcpy: https://github.com/Genymobile/scrcpy
