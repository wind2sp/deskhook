# Deskhook 화면 디자인 설계안 v2 — "밋밋함"을 구조로 푼다

- 대상: `deskhook_app/ui/main_window.py`·`widgets.py`·`theme.py`·`icons.py`, 로케일 4개, (선택) `android/…/Hub.kt` 메시지 1개
- 근거: `docs/screens/v2-before/` 15장(ko 데이터 5, ko 첫 실행 5, en 5)과 코드, 앱 아이콘 `assets/app_512.png`
- 전제: `docs/design-plan.md`(1차)는 적용됨. 1차가 고친 것(흩어진 배치, 큰 흰 상자, 상태 점, 고정 열, 3단계 순서, 주소 고르기, OfflineBar, 놓기 영역)은 다시 다루지 않는다.
- 지킬 것(대표님 규칙, 벤치마크보다 우선): 네온·보라/청록/핑크 그라데이션, 글로우, 무거운 그림자, 유리 카드, 그라데이션 글자, 반짝임·맥박·장식 애니메이션, 이모지 아이콘, 둥근 카드만 늘어놓은 배치, 큰 진행 링 — 모두 쓰지 않는다. 종이 #FAF8F2 / 숯색 바탕, 먹색 글자, 강조색 하나(#2A5B8C). 아이콘의 호박색 #E8B24C는 "새 것" 신호로만 아껴 쓴다.
- 기술 한계: PySide6 QWidgets + QSS + QPainter. 새 의존성·QtSvg·웹뷰 없음.

> **먼저 할 다섯 가지(★1~★5)** 는 ③에서 정의하고 ⑤·⑨에서 같은 번호로 표시한다.
> ★1 폰 카드(사이드바 맨 위) · ★2 알림 앱 타일과 날짜 묶음 · ★3 문자를 대화로 · ★4 연결 화면의 폰-PC 나무 · ★5 처음 연결 화면의 코드 패널과 그림

---

## ① 벤치마크에서 가져올 것

| 제품 | 같은 일을 어떻게 보여 주나 | Deskhook에 가져올 것 | 가져오지 않을 것 |
|---|---|---|---|
| **Microsoft Phone Link** | 2022 개편 때 왼쪽 고정 칸 맨 위에 **폰 이름·배터리·연결 상태**를 두고 바로 아래에 알림 목록, 메시지·사진·통화는 위쪽 탭. 알림 행은 **앱 아이콘 + 앱 이름 + 시간 + 제목/본문**. 메시지는 왼쪽 대화 목록 + 오른쪽 말풍선 + 아래 입력칸. 첫 실행은 그림 + 큰 QR/코드 한 덩어리. | 폰을 "물건"으로 보여 주는 상단 기기 영역(배터리 포함). 알림 행 왼쪽의 앱 정체성. 문자는 양식(form)이 아니라 대화. 첫 실행에서 코드를 주인공으로. | Windows 11 장식 그림체, 아크릴·Mica 반투명, 폰 화면 미러링 같은 큰 기능. |
| **KDE Connect / GSConnect** | 기기 목록 행에 **기기 종류 아이콘 + 이름 + 배터리 %**. GSConnect는 셸 메뉴 한 줄에 폰 이름과 배터리 아이콘, 그 아래 동작 버튼 줄. KDE는 폰 배터리를 Plasma 전원 팝업에 무선 마우스처럼 넣음(2026-04). | 배터리를 "아이콘 + 숫자" 한 쌍으로 작게. 기기 = 상태를 가진 물건이라는 관점. | 플러그인 목록을 그대로 늘어놓는 설정형 화면(밋밋함의 원인과 같음). |
| **Intel Unison** | 왼쪽 탭(파일·사진·메시지·통화·알림), 파일은 **기기별 "놓는 곳(transfer zone)"** 에 끌어다 놓기, 주고받은 파일은 시간순 목록에 진행 상태. 알림 센터는 필터 가능. | 파일 행에 진행 상태를 행 안에 얇게. 알림을 앱별로 거르는 가벼운 필터. | 큰 원형 진행 표시, 탭마다 다른 색. |
| **Pushbullet** | 2015 데스크톱: **왼쪽 대화(스레드) 목록, 오른쪽 대화 기록, 아래 입력칸에서 Enter로 보내기.** 연락처 권한이 있으면 번호 대신 이름. | 문자 화면을 스레드 두 칸 구조로. 번호보다 이름(알림 제목에서 얻을 수 있음). | 채팅 머리(chat head) 팝업. |
| **AirDroid (개인용 PC 클라이언트)** | 기기 개요에 저장공간·배터리 같은 **수치 블록**, 기능을 큰 타일 격자로. | 수치는 한 줄 캡션으로만(배터리 %, PC 수). | 큰 기능 타일 격자(둥근 카드 나열) — 금지 목록과 같다. |
| **LocalSend** | 같은 네트워크 기기를 **기기 종류 아이콘 + 기기 이름**으로 보여 줌. 받기 화면은 "이 기기"를 크게, 파일 받기 전 확인. 전송은 파일별 가는 진행 막대. 커뮤니티 개편안은 보내기/받기를 한 화면으로 합침. | "이 PC"를 다른 PC와 분명히 구분(나무 구조에서 굵게). 파일 행 진행선은 2px. | 무작위 기기 별명, Material 3의 큰 둥근 버튼. |
| **Samsung Flow / Multi Control** | Multi Control은 **기기 배치를 그림으로 보여 주고 끌어서 위치를 정함.** Flow PC 앱은 알림 목록 + 스마트 뷰. 알림 앱 선택은 폰에서. | **연결 화면을 그림(관계도)으로**: 폰이 가운데(허브), PC가 가지로. 알림 앱 선택은 폰 쪽에 맡기고 PC는 보여 주기만. | 기기 실물 사진·3D 렌더. |
| **차분한 도구의 기준** — Linear, Things, Raycast 설정, Arc | Linear: 촘촘한 행, 오른쪽 정렬 시간, 회색 메타, 날짜 묶음 머리. Things: 글자 크기·굵기만으로 위계, 강조색 한 개, 큰 여백 대신 정확한 정렬. Raycast 설정: 왼쪽 목록 + 오른쪽 상세 두 칸, 머리글 대신 현재 상태 한 줄. Arc: 사이드바 맨 위에 "지금 무엇과 함께 있는지"를 보여 주는 정체성 영역. | 날짜 묶음 머리(오늘/어제), 시간 오른쪽 정렬, 숫자는 고정폭. 사이드바 윗부분을 정체성 영역으로. 두 칸 구조(문자). | 키보드 명령 팔레트 등 기능 추가는 이번 범위 밖. |

출처(조사에 쓴 글): [Engadget — Phone Link 개편](https://www.engadget.com/windows-11-phone-link-your-phone-175356621.html), [Neowin — Phone Link 새 알림 칸](https://www.neowin.net/amp/microsofts-phone-link-app-gets-a-new-notification-pane-and-more-with-latest-update/), [Microsoft 지원 — Phone Link 소개](https://support.microsoft.com/help/5013652), [KDE 블로그 2026-04 — 폰 배터리를 전원 팝업에](https://planet.kde.org/kai-uwe-broulik-2026-04-10-tighter-kde-connect-integration/), [KDE Connect userbase](https://userbase.kde.org/KDEConnect), [Intel Unison 개요](https://www.intel.com/content/www/us/en/products/docs/unison/overview.html), [Intel Unison 사용 설명서 PDF](https://community.intel.com/cipcp26785/attachments/cipcp26785/unison-app/461/1/Intel_Unison_UserGuide.pdf), [Pushbullet 블로그 — PC에서 문자 대화](https://blog.pushbullet.com/2015/07/15/sms-converstations-on-your-computer/), [LocalSend GitHub](https://github.com/localsend/localsend), [LocalSend 개편안(비공식)](https://thisisayush.vercel.app/projects/localsend-redesign.html), [Samsung — Multi Control 배치](https://www.samsung.com/nz/support/tv-audio-video/how-to-use-multi-control-on-a-2025-samsung-smart-monitor-or-tv/), [Samsung — Flow 사용법](https://www.samsung.com/uk/support/samsung-flow/). AirDroid의 PC 클라이언트 배치는 공개 자료를 찾지 못해 제품을 써 본 일반적 인상으로 적었다(확인 필요).

**한 줄 요약:** 잘 만든 경쟁 제품은 모두 **폰을 화면 위의 "물건"으로 먼저 보여 주고**, 목록 행에 **누가 보냈는지(앱·사람)를 왼쪽 시각 요소로** 붙이고, 문자는 **대화**로, 연결은 **관계도**로 보여 준다. Deskhook은 지금 이 넷이 모두 글자 한 줄로만 되어 있다.

---

## ② 화면별 진단 — 왜 밋밋한가

### 공통(가설 검증)

| 가설 | 확인 결과 | 근거 |
|---|---|---|
| 시선이 머물 기준점(앵커)이 없다 | **맞음.** 모든 화면의 가장 큰 글자가 20px 페이지 제목인데, 그 제목은 왼쪽 메뉴에서 이미 선택된 이름의 반복이다. 첫 실행 연결 화면만 코드(34px)가 기준점 역할을 한다. | 5개 화면 상단 |
| 모든 것이 종이 위 회색 글자 | **맞음.** 화면 면적의 95% 이상이 PAPER + INK/MUTED 글자. 색이 있는 것은 파란 주요 버튼, 8px 상태 점, "답장" 글자뿐. 글자 크기도 12·13 두 가지가 대부분. | `ko-notifs`, `ko-sms` |
| 기기의 존재감이 없다 | **맞음, 가장 큰 원인.** 폰은 사이드바 맨 아래 "Galaxy S25 · 연결됨" 두 줄 글자뿐, 그림·배터리·몇 대의 PC와 함께인지가 없다. 연결 화면에서도 16px 선 아이콘 한 개. | 사이드바 하단, `ko-link` |
| 목록에 앱 정체성이 없다 | **맞음.** 알림 행은 "캘린더 · 21:09"라는 12px 회색 글자로만 앱을 구분한다. 세 행이 모두 같은 모양이라 훑어볼 때 걸리는 것이 없다. 파일 행도 PDF·JPG가 같은 16px 화살표 아이콘. | `ko-notifs`, `ko-files` |
| 오른쪽이 크게 빈다 | **부분적으로 맞음.** 가로는 꽉 차 있다(행이 908px까지). 빈 것은 **아래쪽**(알림 화면 y 330~640, 연결 화면 y 440~640)과 **행 안의 오른쪽**(제목·본문이 왼쪽 300px 안에 끝나고 나머지 550px는 비어 있음). 즉 "빈 공간"보다 "행이 너무 얇고 가로를 쓰지 않음"이 문제다. | `ko-notifs` 행 오른쪽, `ko-sms` |
| 위계가 약하다 | **맞음.** 페이지 제목 20/600 → 구역 머리 15/600 → 행 제목 13/600 → 본문 13/400 → 캡션 12/400. 13과 12 사이 차이가 너무 작고, 행 제목(13/600)과 본문(13/400)의 차이는 굵기 하나뿐이다. 숫자(시간·크기·개수)는 일반 글꼴이라 줄이 맞지 않는다. | 모든 화면 |
| 사이드바에 성격이 없다 | **맞음.** 제품 이름·마크가 어디에도 없다(창 제목에만). 위쪽 18px부터 바로 메뉴, 아래쪽에 폰 두 줄. 선택 항목은 흰 둥근 상자 + 파란 아이콘 — 일반 설정 앱과 구별되지 않는다. | 모든 화면 왼쪽 |

### 추가로 찾은 것

- **같은 정보가 여러 번 나온다(중복).**
  - 폰 이름 "Galaxy S25"가 연결 화면에서 **4번**: 창 제목, 페이지 설명 줄("Galaxy S25 · PC 2대"), 폰 행, 사이드바. 알림 화면에서 3번(창 제목, 설명 줄, 사이드바).
  - 알림 개수 "3"이 사이드바 메뉴 숫자와 설명 줄 "3개"에 **2번**.
  - "연결됨"이 연결 화면에서 사이드바·폰 행·PC 행 2개, 모두 **4번** 같은 모양으로.
  - 파일 화면 설명 줄 "받은 파일은 Deskhook 폴더에 저장돼요"와 바로 아래 "받은 파일 폴더 C:\…\Deskhook" — **같은 말 2번**.
  - 클립보드 설명 줄 "켜져 있음 · PC 2대와 폰"과 체크 상자 "클립보드 함께 쓰기 ☑" — 켜짐 상태 **2번**.
  - 연결 화면 "함께 쓰는 PC" 아래 두 줄짜리 설명(`link.group_hint`)은 매번 같은 문장을 보여 준다. 처음 한 번 알면 되는 설명이 늘 화면을 차지.
- **문자 화면이 "양식"이다.** 받는 사람·내용 라벨 + 입력칸이 맨 위에서 화면의 40%를 차지하고, 실제 대화(보낸 문자)는 아래로 밀려 있다. 받은 문자는 알림 화면에만 있고 보낸 문자는 문자 화면에만 있어 **같은 사람과의 대화가 두 화면에 쪼개져 있다.** "010-2345-6789"에서 온 택배 알림의 "답장"을 누르면 그 문자가 보이지 않는 화면으로 간다.
- **알림 행이 시간순인데 시간이 왼쪽 회색 작은 글자 안에 묻혀 있다.** 21:09, 21:59, 22:08이 왼쪽 메타 줄 가운데 있어 세로로 훑을 수 없다. 날짜 구분(오늘/어제)이 없다.
- **보낸 상태 "보내는 중"·"보냄"이 행 오른쪽에 떠 있어** 어느 줄과 짝인지 멀어 보인다(본문 x≈256, 상태 x≈850).
- **연결 화면의 PC 목록이 관계를 보여 주지 않는다.** "폰이 중심이고 PC들이 거기에 매달린다"는 이 앱의 핵심 구조(그리고 아이콘의 "고리에 매달린 h")가 화면 어디에도 없다. 행은 평평한 표.
- **처음 연결 화면의 코드가 본문 흐름 안에 있다.** 가장 중요한 "806 669"가 3단계 본문 아래 왼쪽에 있고 남은 시간은 12px 회색 글자. 화면 오른쪽 절반이 비어 있다.
- **빈 상태가 모두 같은 32px 회색 선 아이콘 + 두 줄.** 첫 실행의 다섯 화면이 거의 같아 보이고 "무엇을 하는 앱인지"를 그림으로 말하지 않는다.
- **호박색(아이콘의 두 번째 색)이 앱 안에 한 번도 없다.** 아이콘의 호박색 점은 "새 알림 점"으로 읽히는데, 앱 안의 새 알림 표시는 회색 숫자 "3".
- **파일 화면 위쪽 놓기 영역(흰 둥근 상자)과 "받은 파일 폴더" 줄이 목록보다 먼저 와서**, 정작 주고받은 파일은 y≈290부터 시작한다. 폴더 설정은 자주 바꾸지 않는 설정이다.
- **클립보드 화면은 설정(체크 상자 2개)이 내용보다 먼저다.** 이 화면을 여는 이유는 대개 "방금 무엇이 복사됐나"인데 그것이 아래에 있다. 그리고 내용은 **마지막 하나뿐**이라 화면이 비어 보인다.

### 화면별 정리

| 화면 | 밋밋한 이유(핵심) | v2에서 바꾸는 것 |
|---|---|---|
| 사이드바 | 브랜드·기기 존재감 없음, 폰이 아래 글자 두 줄 | ★1 맨 위 폰 카드(그림 + 배터리 + PC 수), 작은 마크 |
| 알림 | 세 행이 똑같은 회색 글, 시간 묻힘, 날짜 없음 | ★2 앱 타일, 오른쪽 시간 열, 날짜 묶음, 호박색 새 점, 앱 거르기 줄 |
| 문자 | 양식이 위, 대화가 아래, 받은 문자 없음 | ★3 스레드 목록 + 말풍선 + 아래 입력칸 |
| 파일 | 같은 아이콘, 진행 상태 없음, 설정이 목록보다 위 | 파일 종류 타일·사진 미리보기, 2px 진행선, 폴더 줄은 아래로 |
| 클립보드 | 설정이 위, 내용 하나뿐 | 내용이 위(최근 5개), 설정은 아래 |
| 연결(연결 후) | 평평한 표, 중복 4번 | ★4 폰 머리 + 폰-PC 나무(선으로 이은 행) |
| 연결(처음) | 코드가 본문에 묻힘, 오른쪽 빔 | ★5 오른쪽 코드 패널 + 폰-PC 그림 + 남은 시간 가는 선 |
| 빈 상태 | 다섯 화면이 같은 회색 아이콘 | 화면마다 QPainter 장면 그림(96×64) |

---

## ③ 디자인 방향

**방향 — "책상 위의 폰".** Deskhook 화면은 종이 위에 놓인 하나의 폰과, 그 폰에 고리로 매달린 여러 PC를 보여 준다. 장식은 더하지 않는다. 대신 (1) 폰을 그려서 늘 보이게 하고, (2) 목록의 각 줄에 "누가"를 왼쪽 작은 색 타일로 붙이고, (3) 문자·연결처럼 원래 구조가 있는 것은 그 구조(대화, 나무) 그대로 그린다. 색은 종이·먹 바탕에 잉크 파랑 하나, 아이콘에서 가져온 호박색은 "새로 온 것" 점 하나에만 쓴다. 위계는 22·15·13·12 네 단계 글자 크기와 숫자 고정폭 정렬로 만든다. 움직임은 진행선이 차오르는 것과 남은 시간 선이 줄어드는 것 두 가지뿐이다.

### 시그니처 요소 5개

1. **★1 폰 카드** — 사이드바 맨 위. QPainter로 그린 작은 폰 실루엣(24×40)과 이름·배터리·"PC 2대 · 이 PC 사용 중". 새 알림이 있으면 그 폰 그림의 화면 오른쪽 위에 **호박색 점**(아이콘의 점과 같은 뜻). 앱 어디서나 "지금 어떤 폰과 함께인지"가 보인다. 아래쪽 폰 블록과 페이지 설명 줄의 폰 이름은 지운다(중복 제거).
2. **★2 앱 정체성 타일** — 알림 행 왼쪽 32×32, 모서리 6, 패키지 이름에서 정해지는 차분한 색 8개 중 하나 + 앱 이름 첫 글자(흰색 14/600). 같은 앱은 늘 같은 색이라 훑어볼 때 걸린다. 파일 행은 같은 자리에 **파일 종류 타일**(문서 모양 + "PDF"), 사진은 실제 미리보기.
3. **★3 대화형 문자** — 스레드 목록(220px) + 말풍선 대화 + 아래 입력칸. 받은 문자(문자 앱 알림)와 보낸 문자를 한 대화로 합친다. 말풍선은 그림자 없는 평면, 보낸 것은 ACCENT_SOFT, 받은 것은 SURFACE + LINE 1px.
4. **★4 폰-PC 나무** — 연결 화면에서 폰(머리, 22px 이름)에서 내려오는 1px 세로 줄기와 PC 행마다 들어가는 가지. 지금 쓰는 PC의 가지는 ACCENT 1.5px, 끊긴 PC는 점선. 목록 자체가 관계도라 그림과 목록이 중복되지 않는다. 아이콘의 "고리에 매달린 h"와 같은 이야기.
5. **★5 처음 연결 코드 패널** — 연결 전 화면 오른쪽(좁으면 아래)에 폰과 PC를 그린 작은 그림 + 40px 고정폭 코드 + 코드 수명을 보여 주는 2px 가는 선(줄어듦). 다섯 화면의 빈 상태는 같은 그림체(선 1.5, 먹/회색 + 파랑 한 획)의 장면 그림으로 통일.

(★ 밖이지만 같은 차수에 넣으면 좋은 것: 파일 진행선, 클립보드 최근 5개, 날짜 묶음 머리.)

---

## ④ 토큰 (바뀌는 것만)

### 색 — 기존 유지 + 추가 ★

| 이름 | 값 | 쓰는 곳 |
|---|---|---|
| NEW ★ | #E8B24C (아이콘 호박색) | **새 것 점만**: 폰 카드의 새 알림 점, 새 알림 행 왼쪽 점(6px), 사이드바 알림 숫자 앞 점, 읽지 않은 스레드 점. 글자색·바탕·테두리로 쓰지 않는다(종이 위 대비 1.9:1이라 글자 불가). |
| NEW_EDGE ★ | #C9922F | NEW 점에 1px 테두리(종이 위에서 점 윤곽이 흐려지지 않게, 8px 이상일 때만) |
| BUBBLE_OUT ★ | = ACCENT_SOFT #E6EEF5 | 보낸 말풍선 바탕 |
| BUBBLE_IN ★ | = SURFACE #FFFFFF + LINE 1px | 받은 말풍선 |
| TREE ★ | = LINE_STRONG #CFCCC2 | 나무 줄기·가지(기본) |
| TREE_ACTIVE ★ | = ACCENT | 지금 쓰는 PC로 가는 가지 |
| TILE_FG ★ | #FFFFFF | 앱 타일 글자 |
| **앱 타일 색 8개 ★** | `#4F6D8A` 회청 · `#6E7F5A` 올리브 · `#8A6A4F` 흙갈 · `#5E7A70` 이끼(청록 아님, 회색 섞음) · `#8C5A4E` 벽돌 · `#6B6478` 쥐색(보라기 거의 없음) · `#7A7466` 돌 · `#556270` 슬레이트 | 알림 앱 타일, 파일 종류 타일 바탕. 모두 채도 25% 이하, 흰 글자 대비 4.5:1 이상(확인: `python -c` 대비 계산을 selftest에 넣는다). |
| FILE_KIND ★ | 사진→올리브, 문서(pdf·doc·hwp·txt)→회청, 압축→흙갈, 소리·영상→벽돌, 그 밖→돌 | 파일 종류 타일 |

강조색 사용 규칙(새로): ACCENT는 ① 주요 버튼 ② 선택된 메뉴 아이콘 ③ 연결됨 점 ④ 지금 쓰는 PC 가지 ⑤ 보낸 말풍선 바탕(SOFT) ⑥ 진행선 — 여섯 곳만. NEW는 점만.

**숯색(어두운) 판 — 3차, 선택.** 같은 이름으로 값만 바꾼다: PAPER #1E201F, SURFACE #262827, SUNK #1A1C1B, INK #ECEAE3, INK2 #C4C2BA, MUTED #9A9891, FAINT #6E706B, LINE #34363A→#333532, LINE_STRONG #45474A, ACCENT #6E9CCB(파랑을 밝혀 대비 유지), ACCENT_SOFT #24313D, NEW #E8B24C(그대로). 타일 색은 그대로. Windows 다크 모드(`QStyleHints.colorScheme()`)를 따르는 것은 이번 범위 밖으로 두고 토큰만 이 구조로 정리해 둔다.

### 글자 단계 (4단계로 단순화 + 특수 2개)

| 이름 | 크기/굵기/행간 | 쓰는 곳 | 바뀜 |
|---|---|---|---|
| display ★ | 22 / 600 / 28 | 연결 화면 폰 이름(머리) | 새로 |
| title | 17 / 600 / 24 | 페이지 제목 | 20 → **17**(제목은 메뉴 반복이므로 작게, 대신 옆에 상태 요약) |
| h2 | 15 / 600 / 20 | 구역 머리, 날짜 묶음 머리는 아님 | 유지 |
| h3 | 13 / 600 / 18 | 행 제목, 사람 이름, 폰 카드 이름 | 유지 |
| body | 13 / 400 / 19 | 본문, 말풍선 | 행간 명시 |
| caption | 12 / 400 / 16 | 메타 | 유지 |
| overline ★ | 11 / 600 / 14, MUTED, 자간 0.4 | 날짜 묶음 머리("오늘", "어제", "12월 11일"), 사이드바 구역 이름 | 새로. 대문자 변환 없음(한국어) |
| num ★ | 12 / 400, **고정폭 숫자** | 시간·크기·배터리 % 열 | `QFont.setFeature("tnum", 1)`(Qt 6.7+) 또는 실패 시 MONO 12 |
| code | 40 / 600 MONO, 자간 8 | 연결 코드 | 34 → 40 |
| tile ★ | 14 / 600, TILE_FG | 앱 타일 글자 | 새로 |

### 간격 — 1차 값 유지, 추가만

- 행 높이: 알림 행 최소 **64**(타일 32 + 위아래 16), 스레드 행 56, 파일 행 56, PC 나무 행 48, 폰 카드 76.
- 타일과 글자 사이 12. 오른쪽 시간 열 폭 = `num` 글꼴로 "00:00" 폭 + 8 (약 44).
- 날짜 묶음 머리: 위 16, 아래 6, 왼쪽은 행 글자 시작과 같은 x(타일 왼쪽).
- 말풍선: 안쪽 8/12, 같은 쪽 연속 말풍선 사이 4, 방향 바뀔 때 12, 최대 폭 = 대화 칸 폭 × 0.72.

### 모서리

- 4: 작은 것(타일 글자 칩, 진행선 끝은 0).
- 6: 버튼·입력·앱 타일·파일 타일·코드 패널.
- 10: **말풍선만**(대화 관용 표현). 꼬리 없음.
- 원: 상태 점, NEW 점, 폰 그림의 화면 모서리(4).

### 높이(새로)

| 이름 | 값 |
|---|---|
| H_PHONECARD | 76 |
| TILE | 32 (알림), 파일 타일 28×32 |
| H_COMPOSER | 최소 40, 최대 120(글 줄 수에 따라) |
| PROGRESS_LINE | 2 |
| TIMER_LINE | 2 |

### 그림자(elevation)

- 없음. 층 구분은 바탕색(PAPER < SURFACE)과 1px 선으로만. QMenu·QToolTip만 OS 기본 그림자 허용(지금 그대로).

---

## ⑤ 화면별 배치 명세

공통 위젯 구조는 지금 그대로(`Page`, `RowList`, `EmptyState`, `OfflineBar`). 새 위젯은 모두 `widgets.py`에, 그림 함수는 `icons.py`(작은 아이콘)와 새 파일 **`deskhook_app/ui/art.py`**(폰 그림·장면 그림·나무 선) 에 둔다. `art.py`는 QPainter만 쓴다.

### 0. 페이지 머리 (공통, 1차 `Page` 수정)

- 지금: 제목 20 / 아래 caption 한 줄 / 16.
- v2: **한 줄**: `title 17` + 8 + `caption` 요약(같은 기준선, `Qt.AlignBaseline`) + stretch + 화면 동작 버튼. 아래 16.
  - 요약에서 **폰 이름을 뺀다**(폰 카드가 늘 보여 준다): 알림 "3개 · 마지막 22:08", 문자 "대화 2개", 파일 "오늘 2개", 클립보드 "켜짐 · PC 2대", 연결 "PC 2대".
  - 사이드바 메뉴 숫자와 같은 개수가 겹치지 않게, 알림 요약은 개수 대신 **"마지막 22:08"만**: `page.notifs_sub2`. (중복 제거)
- 높이 절약 약 30px.

### ★1 사이드바

```
QFrame#sidebar (208, SUNK, 오른쪽 LINE 1px)
├─ 위 여백 14
├─ BrandRow (높이 24, 좌우 12)        : app_small.png 16px + 8 + "Deskhook" 13/600 INK2
├─ 12
├─ PhoneCard(QPushButton#phonecard, 184×76)   ← 지금 아래쪽 phone_btn을 위로 옮겨 새로 그림
│    paintEvent 직접 그림:
│    ├ 왼쪽 12: art.draw_phone(rect=12,14,24,40, state, has_new)
│    ├ x=48부터 글자 3줄(세로 가운데):
│    │   1) h3 폰 이름(ElideRight)                     예: Galaxy S25
│    │   2) num caption: 배터리 아이콘 18×9 + 4 + "82%"  (배터리 정보 없으면 줄 생략)
│    │      + 10 + 상태 점 6 + 4 + "연결됨"/"연결 끊김"
│    │   3) caption: "PC 2대 · 이 PC 사용 중" / "PC 2대"
│    └ 폰 없음: 점선 폰 그림 + h3 "폰 연결하기" + caption "6자리 코드로 연결해요"
├─ 12, LINE 1px(좌우 12 안쪽), 12
├─ 메뉴 5개 (지금 그대로, H_NAV 36). 알림 숫자 앞에 NEW 점 6px(새 알림이 있을 때만).
├─ stretch
├─ 업데이트 배지(지금 그대로)
└─ "설정과 정보" navflat(지금 그대로)
```

- 아래쪽 phone_btn(이름 + 상태)은 **삭제**(위로 옮김). 선 하나도 삭제.
- PhoneCard 상태: 기본 투명 / 마우스 올림 HOVER_FILL / 누름 PRESS_FILL / Tab 초점 2px ACCENT / 지금 연결 화면이면 SURFACE + LINE 1px(메뉴 선택과 같은 모양 — 폰 카드가 연결 메뉴의 다른 입구임을 보여 줌).
- 누르면 `go("link")`.
- 메뉴의 "연결" 항목은 남긴다(키보드 순서·익숙함). 단, 메뉴 아이콘 `phone` → `link`(고리 모양, ⑦)로 바꿔 폰 카드와 같은 그림 두 개가 위아래로 겹쳐 보이지 않게.
- "새 알림" 정의: 알림 화면을 마지막으로 본 뒤 들어온 알림(`self._notifs_seen_at` 시각과 비교, PC마다 따로, 저장 안 함). 알림 화면을 열면 1.5초 뒤 지운다(바로 지우면 어떤 것이 새것이었는지 볼 틈이 없다).

### ★2 알림

```
Page 머리: "알림"  "마지막 22:08"                              [모두 지우기](flat)
AppFilter (높이 32, 아래 LINE 1px)  — 앱이 2개 이상일 때만
   [전체 3] [카카오톡 1] [메시지 1] [캘린더 1]      ← QPushButton#tab, checkable, 글자 + num caption
   선택: INK 600 + 아래 2px ACCENT 선(탭 밑줄, QSS border-bottom). 둥근 알약 모양 쓰지 않음.
8
RowList
  overline "오늘"                       (날짜 묶음 머리, 행 아님, 위 16 아래 6)
  NotifRow (최소 64)
  NotifRow
  overline "어제"
  NotifRow …
```

NotifRow(`QWidget#rowitem`, 여백 좌 8 / 우 8 / 위아래 12):

| 열 | 폭 | 내용 |
|---|---|---|
| 새 점 | 12 | NEW 점 6px(세로: 타일 가운데). 새 것 아니면 빈칸(열 유지) |
| 타일 | 32 | `AppTile(pkg, app)` — art.draw_app_tile. 문자 알림(sms_from 있음)은 ACCENT 바탕 + 흰 `message` 아이콘 16 |
| 12 | | |
| 글 | 늘어남 | 1줄: h3 제목(ElideRight) + 8 + caption 앱 이름 / 2줄: body2 본문 최대 2줄(넘으면 …, 지금 3줄 → 2줄로 밀도) |
| 시간 | 44 | num caption "22:08", 위 정렬, 오른쪽 정렬 |
| 동작 | 64 | 위 정렬. [답장](rowlink, 문자 알림만) [✕](icon 28). **마우스 올림·키보드 초점일 때만 ✕ 보임**, 평소엔 자리만 차지(열 고정). 답장은 늘 보임 |

- 순서: 지금은 오래된 것이 위(21:09, 21:59, 22:08). **최신이 위**로 바꾼다(Phone Link·Linear 모두 최신 위).
- 앱 이름은 지금 1줄 맨 앞 → 제목 뒤 caption으로 옮긴다. 타일이 앱을 말하므로 앱 이름은 보조.
- 같은 앱의 알림이 연속 3개 넘으면 묶음(3차, 선택): 첫 행 아래 "카카오톡 알림 4개 더 보기" rowlink.
- "답장"은 ★3의 해당 스레드를 연다(`go("sms")` + 스레드 선택 + 입력칸 초점).
- 빈 상태: ⑦의 `scene_notifs` 그림 96×64 + "새 알림이 없어요" + 설명. 폰 없음은 `scene_nophone` + [폰 연결하기].

### ★3 문자

```
Page 머리: "문자"  "대화 2개"                                     [새 문자](flat, icon plus)
OfflineBar (필요할 때)
QSplitter 없이 고정 두 칸 QHBoxLayout(spacing 0), 위아래 LINE 1px로 한 판:
├─ ThreadList (폭 220, 창 폭 < 860이면 184)  — 오른쪽 LINE 1px
│   ThreadRow (56): [이름 타일 28] 12 [h3 이름 또는 번호 ElideRight / caption 마지막 내용 ElideRight] [num caption 시간 / NEW 점]
│   선택된 행: SURFACE 바탕 + 왼쪽 2px ACCENT 선
└─ ThreadView (늘어남)
    ├ 머리 (48, 아래 LINE): h3 "김지수" + 8 + caption "010-2345-6789"      (번호만 있으면 번호만)
    ├ BubbleScroll (QScrollArea, PAPER, 늘어남)
    │   overline "오늘" (가운데 정렬)
    │   Bubble(in)  왼쪽, SURFACE + LINE, 모서리 10, 안쪽 8/12, body 13
    │      아래 caption "22:08"
    │   Bubble(out) 오른쪽, BUBBLE_OUT, 모서리 10
    │      아래 caption "22:09 · 노트북 (거실)에서 · 보냄"  (상태 점 6 포함, 실패면 DANGER "보내지 못함 · 다시 보내기")
    │   맨 위(한 번): caption FAINT "Deskhook이 켜져 있을 때 받은 문자만 보여요."
    └ Composer (아래 LINE 위, 여백 12):
        QPlainTextEdit#compose (높이 40~120 자동) + 8 + [보내기](primary, icon send)
        아래 caption 왼쪽 "{n}자" 오른쪽 "Enter로 보내기 · Shift+Enter 줄바꿈"
```

- **새 문자**: ThreadView 머리를 받는 사람 입력칸(field, "전화번호")으로 바꾼 빈 대화. 보내면 그 번호 스레드가 생긴다.
- 지금의 받는 사람/내용 양식은 **삭제**(입력칸이 대화 아래로).
- 데이터(코드 변경):
  - 받은 문자: `state.notifs` 중 `sms_from`이 있는 것을 `state.sms_in`(PC 자기 저장, 최근 200개, `key`로 중복 제거)에 쌓는다. 알림을 지워도 대화에는 남는다. 이름은 알림 `title`.
  - 보낸 문자: 지금 `sms_log`(무리 공유) 그대로.
  - 스레드 키 = 번호 정규화(숫자만, 국가번호 `+82`→`0`). 스레드 이름 = 가장 최근 받은 문자 알림의 title, 없으면 번호.
  - 정렬 = 마지막 메시지 시각 내림차순. 읽지 않음 = 마지막 받은 메시지가 그 스레드를 마지막으로 연 시각보다 뒤.
- 첫 진입 시 가장 최근 스레드를 선택. 스레드가 없으면 ThreadList 자리 없이 `scene_sms` 빈 상태 + [새 문자].
- 최소 창 폭(760)에서: 내용 폭 552 = 목록 184 + 대화 368. 말풍선 최대 265px.
- 이름 타일은 앱 타일과 같은 그림 함수(번호의 해시로 색, 이름 첫 글자; 이름 없으면 `phone` 아이콘 흰색 14).

### 파일

```
Page 머리: "파일"  "오늘 2개"                                [파일 보내기…](primary)
DropArea (높이 64로 줄임, 1차 그대로의 상태들). 안: to-phone 아이콘 20 + h3 "여기에 끌어다 놓으면 폰으로 보내요" + caption 폰 위치
16
RowList  (날짜 묶음 머리 overline 포함)
  FileRow (56)
16
FolderLine (높이 32, 위 LINE 1px): folder 아이콘 16 + caption "받은 파일 폴더" + 8 + ElideLabel 경로(MIDDLE, body2) + [열기](flat) [바꾸기…](flat)
```

- 받은 폴더 줄을 **목록 아래 한 줄**로 내린다(자주 안 바꿈). 머리 설명 줄의 폴더 이름은 삭제(중복).
- 놓기 영역 안의 [파일 고르기…] 버튼은 머리의 [파일 보내기…]로 옮긴다(한 곳에만).
- FileRow:

| 열 | 폭 | 내용 |
|---|---|---|
| 종류 타일 | 28×32 | 이 PC에 받은 사진(jpg/png/webp, 20MB 이하): 실제 미리보기 32×32 가운데 자르기, 모서리 6(`QPainterPath` clip). 그 밖: `art.draw_file_tile(ext)` — 문서 모양 + 확장자 3글자 |
| 12 | | |
| 글 | 늘어남 | 1줄 body 파일 이름(ElideMiddle) / 2줄 caption 방향 아이콘 12(to-phone/to-pc) + "폰으로 보냄" · num "410.2 KB" |
| 시간 | 44 | num caption 오른쪽 정렬 |
| 동작 | 자동 | [열기](rowlink) [폴더](icon folder 28) — 이 PC가 받은 파일만 |
| 진행선 | 행 아래 2px, 행 전체 폭 | 보내는 중·받는 중에만: 바탕 PROGRESS_TRACK 없이 **채워진 부분만** ACCENT 2px(행 구분선 위에 겹침). 2줄 caption은 "보내는 중 · 1.2 / 3.1 MB". 끝나면 선 사라짐(250ms 이내 그냥 사라짐, 애니메이션 없음) |

- 진행 데이터(코드 변경): `bridge.h_file`(폰이 PC 파일을 받아 감)에서 보낸 바이트를, `h_upload`(폰→PC)에서 받은 바이트를 세어 `on_event("file_progress", id, done, total)`을 0.2초마다 한 번. 무리의 다른 PC가 주고받는 것은 진행 없이 완료 행만.

### 클립보드

```
Page 머리: "클립보드"  "켜짐 · PC 2대"
OfflineBar
RowList "최근 함께 쓴 내용" — 최대 5개(PC 메모리, 저장 안 함)
  ClipRow (최소 56): [출처 타일 28: 폰=ACCENT+phone 아이콘 / PC=슬레이트+laptop 아이콘]
                     [본문 MONO 12, 최대 3줄 …] [num caption 시간] [복사(icon copy 28)]
  첫 행(가장 최근)은 3줄, 나머지는 1줄 ElideRight
24
h2 "설정"
체크 상자 2개(1차 들여쓰기 그대로)
```

- 내용이 위, 설정이 아래로 순서를 바꾼다.
- 머리 요약 "켜짐"과 체크 상자 중복: 요약을 **"PC 2대와 함께"** 처럼 켜짐일 때 대상만, 꺼짐일 때만 "꺼짐"으로. 체크 상자는 남긴다(조작 수단).
- 지금의 큰 미리보기 칸 + [이 PC에 다시 복사] 버튼은 행 안 복사 아이콘으로 대체(이미 같은 내용이면 아이콘 흐림 + 툴팁 `clip.same`).
- 데이터: `state._take_clip`·`mark_sent_clip`에서 `self.clip_recent`(deque maxlen 5)에 넣는다. 비밀번호처럼 민감할 수 있으므로 **디스크에 저장하지 않는다**(caption FAINT로 "최근 5개는 이 PC를 끄면 지워져요" 한 번).

### ★4 연결 — 연결 후

```
Page 머리: "연결"  "PC 2대"                                     
PhoneHead (높이 96, 아래 LINE 없음)
  art.draw_phone(40×68) | 16 | display 22 "Galaxy S25"
                               caption  "SM-S931N · 앱 1.2.0 · 192.168.0.31"
                               num caption 배터리 아이콘 + "82% · 충전 중"  · 점 + "연결됨"
                                                                       [연결 해제](danger, 오른쪽 위 정렬)
PeerTree  — 왼쪽 거터 40px에 선을 그림, 행은 거터 오른쪽부터
  │  (줄기: 폰 그림 아래 가운데 x=20에서 시작해 마지막 행 가운데까지 1px TREE)
  ├─ PeerRow 48: laptop 16 | h3 "NINEROW-MAIN" + caption "이 PC" | "사용 중"(body2) | 점 연결됨 | (빈 동작 열)
  └─ PeerRow 48: laptop 16 | 이름 | | 점 연결됨 | [빼기](rowlink danger)
  └─ [+ PC 추가](flat, 가지 끝에 점선 가지로 이어진 "빈 자리" 행 40)  → 누르면 1차의 3줄 안내가 그 자리에 펼쳐짐
24
h2 "모든 PC 공통 설정"  + 체크 상자 2개 (1차 그대로)
```

- 가지: 줄기에서 행 세로 가운데로 수평 16px. **지금 쓰는 PC 가지와 그 위 줄기 구간**은 TREE_ACTIVE 1.5px(폰→사용 중 PC 경로가 파랗게 읽힘). 끊긴 PC 가지는 FAINT 1px 점선(`Qt.DashLine`, 대시 2-3). PC 추가 자리 가지도 점선.
- 마지막 가지에서 줄기가 끝남(└). 행이 1개면 └ 하나.
- `link.group_hint` 두 줄 설명은 **삭제**하고, "사용 중" 글자에 툴팁으로 옮긴다: "소리와 팝업은 지금 쓰는 PC에서만 나와요(2분 넘게 아무 PC도 쓰지 않으면 모든 PC에서)". 함께 쓰는 범위는 PC 추가 안내 첫 줄로.
- 중복 정리: 폰 이름은 PhoneHead에서만 크게(사이드바 카드는 다른 화면용), 머리 요약에서는 뺌. 폰 상태 "연결됨"은 PhoneHead 한 번, PC 행은 PC 각각의 상태라 유지.
- 구현: `PeerTree(QWidget)` 안에 `QVBoxLayout(left margin 40)`으로 행 위젯들, `paintEvent`에서 자식 행의 `geometry().center().y()`를 읽어 줄기·가지를 그린다. 행 추가·삭제 뒤 `update()`.

### ★5 연결 — 처음(연결 전)

```
Page 머리: "연결"  "폰과 이 PC를 처음 연결해요"
QHBoxLayout (내용 폭 ≥ 640이면 가로, 아니면 세로 — resizeEvent에서 QBoxLayout.setDirection)
├─ 왼쪽(늘어남): 1차의 3단계 그대로. 단 3단계의 코드·남은 시간은 여기서 빼고 "오른쪽 코드를 입력하세요"로.
│                 단계 번호는 stepnum 15/600 → 원 안 숫자(art.draw_step_badge 20px, 1px LINE_STRONG 원 + 12/600 숫자)
└─ 24 + CodePanel(QFrame#codepanel, 폭 260, SURFACE, LINE 1px, 모서리 6, 안쪽 20)
     art.scene_pair (220×96): 왼쪽 폰, 오른쪽 노트북, 사이 점선 호(같은 Wi-Fi), 폰 화면 안 6칸 상자
     16
     overline "연결 코드"
     4
     code 40 MONO "806 669"  (가운데 정렬, 선택 가능)
     8
     TimerLine 2px: 폭 = 남은 시간 비율, ACCENT. 1초마다 길이만 바뀜(움직임 = 실제 상태 변화)
     4
     num caption "4:58 뒤에 새 코드"  · [새 코드](rowlink)  ← 바로 새 코드 받기(bridge.new_code)
     12, LINE
     caption "이 PC: NINEROW-MAIN"  (폰 앱 목록에서 고를 이름을 코드 옆에 다시)
```

- 남은 시간 30초 이하에서 TimerLine 색 MUTED로(경고색 쓰지 않음 — 새 코드로 저절로 바뀌므로 위험이 아님).
- 연결되는 순간: 코드 패널이 0.2초 안에 PhoneHead 화면으로 바뀌고(애니메이션 없이 전환) 토스트 `link.paired`(지금 그대로).

### 빈 상태 (공통)

- `EmptyState`의 32px 아이콘 → `art.scene_*` 96×64 장면 그림(⑦). 글자 위계 그대로(h3 + caption + 버튼). 왼쪽 정렬·위쪽 배치(1차 규칙) 유지.
- 첫 실행(폰 없음)일 때 알림·문자·파일·클립보드 네 화면은 같은 `scene_nophone` 대신 **각자의 장면**을 흐리게(FAINT) 보여 주고 아래 h3만 공통 "폰을 연결하면 여기에 {무엇}이 보여요". 네 화면이 서로 달라 보이면서 무엇을 하는 앱인지 그림으로 말한다.

---

## ⑥ 컨트롤 상태표 (새 컨트롤만, 기존은 1차 표 그대로)

| 컨트롤 | 기본 | 마우스 올림 | 누름 | 키보드 초점 | 흐림/없음 | 선택·켜짐 |
|---|---|---|---|---|---|---|
| 폰 카드 `phonecard` | 투명, 폰 그림 INK2 선 | HOVER_FILL | PRESS_FILL | 2px ACCENT 테두리(안쪽 여백 1 줄여 흔들림 없음) | 폰 없음: 점선 폰 그림 FAINT, 글자 "폰 연결하기" INK | 연결 화면일 때 SURFACE + LINE 1px |
| 폰 그림 화면 | 연결됨: ACCENT_SOFT 채움 / 끊김: SUNK 채움 + 선 FAINT | — | — | — | 폰 없음: 채움 없음 + 점선 | 새 알림: 화면 오른쪽 위 NEW 점 5px |
| 배터리 그림 | 선 INK2, 채움 INK2(비율) | — | — | — | 정보 없음: 줄 자체 숨김 | ≤15%: 채움 DANGER, 글자 DANGER / 충전 중: 채움 위에 PAPER 번개 |
| 앱 거르기 탭 `tab` | 투명, INK2 13, 숫자 num MUTED | 글자 INK, 아래 1px LINE_STRONG | 글자 INK | 2px ACCENT 테두리 모서리 4 | — | INK 600 + 아래 2px ACCENT |
| 알림 행 | 투명, ✕ 숨김(자리 유지) | ROW_HOVER, ✕ 보임(MUTED → 올리면 INK) | — | 행 안 버튼에 초점 오면 행도 ROW_HOVER(`:focus-within` 없음 → 이벤트 필터로 `focus=true` 속성) | — | 새 것: 왼쪽 NEW 점 |
| 앱 타일 | 색 바탕 + 흰 글자 | 변화 없음 | — | — | 끊김 상태에서도 그대로(내용은 유효) | — |
| 스레드 행 | 투명 | ROW_HOVER | PRESS_FILL | 2px ACCENT 안쪽 테두리 | — | SURFACE 바탕 + 왼쪽 2px ACCENT, 이름 INK |
| 스레드 행(읽지 않음) | 이름 h3, 마지막 내용 INK2(평소 MUTED) + 오른쪽 NEW 점 | 위와 같음 | | | | |
| 말풍선 | out: BUBBLE_OUT / in: SURFACE + LINE | 변화 없음 | — | 글자 선택 가능(마우스), 초점 없음 | 보내는 중: 글자 INK2 | 실패: 아래 caption DANGER + rowlink "다시 보내기" |
| 입력칸 `compose` | SURFACE, LINE_STRONG | LINE_HOVER | — | 2px ACCENT | 폰 끊김: 쓸 수 있음(보내기만 흐림) | — |
| 진행선 | 보이지 않음 | — | — | — | — | 진행 중: ACCENT 2px, 폭 = 비율 |
| 나무 줄기·가지 | TREE 1px | — | — | — | 끊긴 PC: FAINT 점선 | 사용 중 PC 경로: ACCENT 1.5px |
| PC 추가 자리 행 | 점선 가지 + flat 버튼 | flat 규칙 | flat 규칙 | 2px ACCENT | 폰 끊김: 흐림 | 펼침: 버튼 PRESS_FILL(checked) |
| 코드 패널 | SURFACE, LINE 1px | 변화 없음 | — | 코드 글자 선택 가능 | — | — |
| 남은 시간 선 | ACCENT 2px | — | — | — | — | ≤30초: MUTED |
| 단계 번호 원 | LINE_STRONG 1px 원, 숫자 INK2 | — | — | — | — | (3차 선택) 끝낸 단계: ACCENT 원 + 흰 체크 |
| 클립 행 복사 아이콘 | MUTED | HOVER_FILL, INK | PRESS_FILL | 2px ACCENT | 이미 같은 내용: FAINT + 툴팁 | 누른 뒤 1.5초 `check` 아이콘 ACCENT |

QSS 보충(새 objectName):
```
QPushButton#phonecard { background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 0; min-width: 0; text-align: left; }
QPushButton#phonecard:hover   { background: HOVER_FILL; }
QPushButton#phonecard:pressed { background: PRESS_FILL; }
QPushButton#phonecard:checked { background: SURFACE; border-color: LINE; }
QPushButton#phonecard[kbd="true"] { border: 2px solid ACCENT; }
QPushButton#tab { background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0;
                  padding: 0 4px; min-width: 0; color: INK2; }
QPushButton#tab:hover   { color: INK; border-bottom-color: LINE_STRONG; }
QPushButton#tab:checked { color: INK; font-weight: 600; border-bottom-color: ACCENT; }
QPushButton#tab[kbd="true"] { border: 2px solid ACCENT; border-radius: 4px; padding: 0 2px; }
QWidget#threadrow { background: transparent; border-left: 2px solid transparent; }
QWidget#threadrow:hover { background: ROW_HOVER; }
QWidget#threadrow[selected="true"] { background: SURFACE; border-left-color: ACCENT; }
QLabel#bubble_out { background: ACCENT_SOFT; border-radius: 10px; padding: 8px 12px; }
QLabel#bubble_in  { background: SURFACE; border: 1px solid LINE; border-radius: 10px; padding: 7px 11px; }
QLabel#overline { color: MUTED; font-size: 11px; font-weight: 600; letter-spacing: 0.4px; }
QLabel#display  { font-size: 22px; font-weight: 600; }
QFrame#codepanel { background: SURFACE; border: 1px solid LINE; border-radius: 6px; }
QLabel#code { font-size: 40px; letter-spacing: 8px; }   /* 기존 규칙 덮어씀 */
QLabel#title { font-size: 17px; }                         /* 20 → 17 */
```
알림 행의 ✕ 보이기/숨기기는 QSS로 못 하므로 `NotifRow.enterEvent/leaveEvent`와 자식 FocusIn/Out에서 `x.setVisible()` 대신 **`x.setProperty("hidden_soft", …)` + 아이콘을 투명 픽스맵으로 교체**(자리·초점 순서 유지).

---

## ⑦ 새 아이콘과 그림 (QPainter)

### 작은 아이콘 (`icons.py` `_shape`, 24 격자, 기존 선 규칙)

| 이름 | 쓰는 곳 | 그리는 법 |
|---|---|---|
| `link` | 메뉴 "연결"(폰 카드와 겹침 피하기) | 아이콘 마크를 줄인 것: 고리 `QPainterPath` — `moveTo(7,12)`, `arcTo(QRectF(7,4,10,10),180,-180)`, `lineTo(17,12)` + 매달린 막대 `_line(17,12,17,20)` + 받침 점 `(12, 9, 1.2)` (아이콘의 볼트) |
| `battery` | 폰 카드·PhoneHead | 아이콘 목록 아님 — `art.draw_battery(p, rect 18×9, pct, charging, color)`: 몸통 `_rect(0,0,16,9,2)` 선 1, 꼭지 `QRectF(16.5,2.5,1.5,4)` 채움, 안쪽 채움 `QRectF(1.5,1.5,13*pct,6)` 모서리 1. 충전 중: 채움 위에 PAPER 번개 `_closed((9,1),(6,5),(8.5,5),(7,8),(11,3.8),(8.5,3.8))` |
| `reply` | 답장 rowlink 앞(14px) | 1차 정의 그대로 |
| `filter` | (선택) | 넣지 않는다 — 탭 글자로 충분 |
| `enter` | composer 안내(선택) | `_poly((19,6),(19,13),(6,13))` + `_poly((9,10),(6,13),(9,16))` |

### 그림 (`art.py` — 새 파일, 모든 함수 `(p: QPainter, rect: QRectF, ...)`)

공통 규칙: 선 1.5px(화면 px 기준, `QPen(cosmetic=True)`), 둥근 끝·이음, 색은 INK2 선 + 한 획만 ACCENT, 채움은 SURFACE/SUNK/ACCENT_SOFT만. 그라데이션·그림자 없음. 모든 그림은 `QPixmap` 2배로 그려 `lru_cache`.

1. **`draw_phone(p, r, state, has_new)`** — 폰 카드(24×40)·PhoneHead(40×68)·장면 그림에서 같이 씀.
   - 몸통: `addRoundedRect(r, w*0.18, w*0.18)` 선 INK2(폰 없음은 `Qt.DashLine` FAINT), 채움 SURFACE.
   - 화면: 몸통 안쪽 `r.adjusted(w*0.12, h*0.1, -w*0.12, -h*0.14)`, 모서리 w*0.06, 채움 `ACCENT_SOFT`(연결됨) / `SUNK`(끊김) / 없음(폰 없음). 선 없음.
   - 아래 홈 막대: 가운데 폭 w*0.3, y = r.bottom - h*0.07, 선 1.
   - 화면 안 내용(40px 이상일 때만): 가로줄 3개(폭 60%·80%·45%, 굵기 1.5, 색 ACCENT_LINE) — "알림이 있는 화면".
   - `has_new`: 화면 오른쪽 위 안쪽에 NEW 원 반지름 w*0.11(24폭 → 2.6, 즉 지름 5.3px).
2. **`draw_app_tile(p, r, key, label, icon=None)`** — 32×32 모서리 6, 바탕 `TILE_COLORS[zlib.crc32(key.encode()) % 8]`, 가운데 글자: `label`의 첫 "글자"(한글 음절·영문 대문자·숫자; 이모지·기호면 `?` 대신 `icon="bell"`). 글꼴 FONT_FAMILIES 14px 600, 흰색. `icon`이 있으면 흰 아이콘 16.
   - 알려진 패키지 고정(색 충돌 방지·자연스러움): 문자 앱(`com.samsung.android.messaging`, `com.google.android.apps.messaging`, `com.android.mms`) → ACCENT + `message` 아이콘. 전화(`…dialer`, `…incallui`) → 회청 + `phone`. 그 밖은 해시. **실제 앱 로고는 쓰지 않는다.**
3. **`draw_file_tile(p, r, ext)`** — 28×32. 문서 모양 `_closed((0,0),(20,0),(28,8),(28,32),(0,32))` 채움 = FILE_KIND 색, 접힌 모서리 `_closed((20,0),(20,8),(28,8))` 채움 = 같은 색 25% 밝게(`QColor.lighter(125)`), 아래쪽에 확장자 대문자 최대 4자 흰 9px 600(`setPixelSize(9)`), 4자 넘으면 앞 3자.
4. **`draw_tree(p, gutter_rect, rows: list[(cy, state)], top_y)`** — ★4. 줄기 x = gutter.center.x, `top_y`~마지막 cy. 각 행: `drawLine(x, cy, x+16, cy)`. 사용 중 행이 있으면 `top_y`~그 cy 줄기와 그 가지를 ACCENT 1.5로 다시 그림. 끊김: `QPen.setDashPattern([2,3])` FAINT. 가지 끝에 작은 원 반지름 2(채움 = 선 색) — 고리에 매다는 점.
5. **`draw_step_badge(p, r, n, done=False)`** — 20px 원 LINE_STRONG 1px, 숫자 12/600 INK2.
6. **장면 그림 `scene_*` (96×64, 빈 상태)** — 모두 같은 바닥선(y=58, LINE_STRONG 1px, 폭 80)을 깔고 그 위에 물건:
   - `scene_notifs`: 폰(24×40, x=16) + 오른쪽에 알림 줄 세 개(폭 40, 높이 8 둥근 4, 선 INK2, 맨 위 것만 왼쪽에 NEW 점 4). 폰 화면에서 줄로 이어지는 점선 하나.
   - `scene_sms`: 말풍선 두 개 — 왼쪽 SURFACE+선(36×16), 오른쪽 ACCENT_SOFT(30×16), 위아래로 엇갈림.
   - `scene_files`: 문서(20×26) → 화살표(선 ACCENT 한 획) → 폰(22×36).
   - `scene_clip`: 노트북(36×24) 과 폰(18×30) 위에 같은 짧은 가로줄 2개(같은 내용) — 둘 사이 점선.
   - `scene_nophone`: 점선 폰 + 노트북, 사이 끊긴 점선.
   - `scene_pair`(220×96, ★5): 왼쪽 폰(36×62), 오른쪽 노트북(80×52 + 받침 96×1.5), 사이 점선 호 3개(Wi-Fi, ACCENT 한 개 + LINE_STRONG 둘). 폰 화면 안 6칸 상자(각 4×6, LINE_STRONG 선), 노트북 화면 안 같은 6칸에 짧은 INK2 막대(코드 자리). 진짜 숫자는 쓰지 않는다(옆에 큰 코드가 있으므로 중복 방지).
7. **크기별 확인**: 폰 그림 24·40, 타일 32, 파일 타일 28, 장면 96·220을 1배·2배로 한 장에 늘어놓는 `tools/art_sheet.py`(밝은 바탕 PAPER + 숯색 #1E201F 두 줄)를 만들어 눈으로 확인한다.

### 앱 아이콘

1차 검토에서 정한 크기별 판이 적용돼 있다. v2에서 바꿀 것은 없고, **앱 안의 호박색 점(NEW)이 아이콘의 호박색 점과 같은 뜻**이 되도록 맞춘 것이 이번 연결 고리다. 트레이 아이콘(`app_off.ico` 이미 있음)에 새 알림이 있을 때 **호박색 점이 있는 판 / 없는 판**을 나누는 것은 선택(16px에서 점 지름 5px 이상 확보 가능할 때만).

---

## ⑧ 새 번역 키 (ko / en — ja·zh에도 같은 키, 값은 en으로 먼저)

| 키 | ko | en |
|---|---|---|
| device.connect | 폰 연결하기 | Connect a phone |
| device.connect_hint | 6자리 코드로 연결해요 | Pair with a 6-digit code |
| device.battery | {pct}% | {pct}% |
| device.charging | 충전 중 | Charging |
| device.pcs | PC {n}대 | {n} PCs |
| device.pcs_one | PC 1대 | 1 PC |
| device.pcs_in_use | PC {n}대 · 이 PC 사용 중 | {n} PCs · using this PC |
| device.detail | {model} · 앱 {ver} · {ip} | {model} · app {ver} · {ip} |
| page.notifs_sub2 | 마지막 {time} | Latest {time} |
| page.sms_threads | 대화 {n}개 | {n} conversations |
| page.files_today | 오늘 {n}개 | {n} today |
| page.clip_with | PC {n}대와 함께 | Shared with {n} PCs |
| page.link_pcs | PC {n}대 | {n} PCs |
| date.today | 오늘 | Today |
| date.yesterday | 어제 | Yesterday |
| date.day | {m}월 {d}일 | {mon} {d} |
| notif.filter_all | 전체 | All |
| notif.more_from | {app} 알림 {n}개 더 보기 | {n} more from {app} |
| sms.new | 새 문자 | New message |
| sms.to_placeholder | 받는 사람 전화번호 | Recipient's phone number |
| sms.compose_hint | 문자 입력 | Type a message |
| sms.enter_hint | Enter로 보내기 · Shift+Enter 줄바꿈 | Enter to send · Shift+Enter for a new line |
| sms.only_while_on | Deskhook이 켜져 있을 때 받은 문자만 보여요. | Only messages received while Deskhook was running are shown. |
| sms.meta_out | {time} · {pc}에서 · {state} | {time} · from {pc} · {state} |
| empty.sms_threads_title | 아직 대화가 없어요 | No conversations yet |
| empty.sms_threads_text | 문자를 보내거나 받으면 사람별로 모여요. | Messages you send or receive are grouped by contact. |
| files.send_btn | 파일 보내기… | Send files… |
| files.drop_one | 여기에 끌어다 놓으면 폰으로 보내요 | Drop files here to send them to the phone |
| files.progress_out | 보내는 중 · {done} / {total} | Sending · {done} / {total} |
| files.progress_in | 받는 중 · {done} / {total} | Receiving · {done} / {total} |
| files.open | 열기 | Open |
| files.folder_line | 받은 파일 폴더 | Download folder |
| clip.recent | 최근 함께 쓴 내용 | Recently shared |
| clip.recent_note | 최근 5개는 이 PC를 끄면 지워져요. | The last 5 items are cleared when this PC shuts down. |
| clip.settings | 설정 | Settings |
| clip.copied | 복사했어요 | Copied |
| link.this_pc_name | 이 PC: {pc} | This PC: {pc} |
| link.code_label | 연결 코드 | Pairing code |
| link.code_left_short | {m}:{s} 뒤에 새 코드 | New code in {m}:{s} |
| link.new_code | 새 코드 | New code |
| link.enter_code_right | 폰 앱의 'PC 찾기'에서 {pc}를 고르고 오른쪽 코드를 입력하세요. | In the phone app, tap "Find PCs", choose {pc} and enter the code shown here. |
| link.in_use_tip | 소리와 팝업은 지금 쓰는 PC에서만 나와요(2분 넘게 아무 PC도 쓰지 않으면 모든 PC에서). | Sounds and pop-ups appear only on the PC in use (on all PCs if none has been used for 2 minutes). |
| link.disconnect | 연결 해제 | Unpair |
| empty.nophone_notifs | 폰을 연결하면 여기에 알림이 보여요 | Connect a phone to see its notifications here |
| empty.nophone_sms | 폰을 연결하면 여기서 문자를 보내요 | Connect a phone to send messages from here |
| empty.nophone_files | 폰을 연결하면 파일을 주고받아요 | Connect a phone to send and receive files |
| empty.nophone_clip | 폰을 연결하면 클립보드를 함께 써요 | Connect a phone to share the clipboard |

없앨 키(네 파일에서 함께): `link.group_hint`(→ `link.in_use_tip`), `page.notifs_sub`, `page.sms_sub`, `page.files_sub`, `page.link_sub`, `page.clip_on`, `sms.to`, `sms.body`, `sms.to_hint`, `sms.log`, `files.pick`(→ `files.send_btn`), `files.folder`, `files.drop_title`, `files.drop_text`, `clip.latest`, `clip.copy`, `link.step_code_text`(→ `link.enter_code_right`). 남은 키를 쓰는 곳이 없는지 `grep`으로 확인 후 삭제.

`date.day`는 en에서 `{mon}`(Jan…Dec 약어)을 코드에서 채운다(`QLocale(i18n.current()).monthName(m, QLocale.ShortFormat)`가 ja·zh도 처리).

---

## ⑨ 적용 순서와 확인

각 단계 끝에 `python tools/screens.py ko docs/screens/v2-after/ko`, `… --empty`, `en`으로 15장을 찍어 `v2-before`와 나란히 본다. `tools/screens.py`의 가짜 상태에 다음을 추가한다: `phone_status`(battery 82, charging false, ip), 받은 문자 알림 2개(같은 번호 하나는 보낸 문자와 짝), 사진 파일 하나(실제 작은 jpg를 임시 폴더에 만들어 미리보기 확인), 진행 중 파일 하나(done 1.2MB/total 3.1MB), 클립 최근 3개, 어제 날짜 알림 하나(날짜 묶음 확인), 끊긴 PC 하나(점선 가지 확인).

| 순서 | 할 일 | 확인 |
|---|---|---|
| 0 | 토큰·QSS 추가(④·⑥), `art.py` 뼈대, `tools/art_sheet.py` | 그림 시트를 PAPER·숯색 바탕에서 1·2배로 보고, 24px 폰 그림의 NEW 점이 뭉개지지 않는지. 타일 8색 흰 글자 대비 ≥ 4.5 (selftest에 계산 추가). |
| **1 ★1** | 폰 카드 + 브랜드 줄, 아래 폰 블록 삭제, 메뉴 `link` 아이콘, NEW 점 | 다섯 화면 모두 왼쪽 위에 폰 그림이 보이는지. 폰 없음/끊김/연결 3상태 캡처. Tab으로 폰 카드에 초점 → 2px 테두리, 자리 안 흔들림. 배터리 정보가 없을 때 2줄 레이아웃이 비지 않는지. |
| **2 ★2** | 알림 행(타일·시간 열·최신 위·날짜 묶음·✕ 올렸을 때만), 앱 거르기 탭, 머리 한 줄화 | 같은 앱 알림이 같은 색인지(다시 실행해도 같은지 — crc32라 고정). 최소 폭 760에서 제목이 …로 잘리고 시간 열이 같은 x인지(`mapTo` 출력). Tab 순서: 탭 → 각 행의 답장 → ✕. |
| **3 ★3** | `state.sms_in`, 스레드 묶기, ThreadList/ThreadView/Composer, 답장 연결 | 알림의 [답장] → 그 번호 스레드가 선택되고 입력칸에 초점. Enter 보내기, Shift+Enter 줄바꿈. 보낸 직후 "보내는 중" → "보냄" 상태가 말풍선 아래에서 바뀌는지. 실패(state=failed) 빨강 + 다시 보내기. 760 폭에서 말풍선 줄바꿈 정상. |
| **4 ★4** | PhoneHead, PeerTree, PC 추가 자리 행, group_hint 삭제·툴팁 | 사용 중 PC 경로가 파랑, 끊긴 PC 점선. PC 1대/3대/6대에서 줄기 끝이 마지막 행 가운데서 멈추는지. 긴 PC 이름(30자) 잘림. |
| **5 ★5** | 처음 연결 두 칸, CodePanel, scene_pair, TimerLine, 새 코드 | 940 폭: 가로 두 칸 / 760 폭: 세로로 바뀌는지. 남은 시간 선이 1초마다 줄고 0에서 새 코드로 다시 꽉 차는지. [새 코드]로 즉시 바뀌는지. |
| 6 | 장면 빈 상태 5개 + 폰 없음 문구 | `--empty` 5장이 서로 다른 그림인지, 그림이 FAINT라 글보다 튀지 않는지. |
| 7 | 파일 행(타일·미리보기·진행선), 폴더 줄 아래로, 머리 버튼 | 진행 이벤트 0.2초 간격, 끝나면 선 사라짐. 손상된 jpg에서 미리보기 대신 종류 타일로 떨어지는지. |
| 8 | 클립보드 최근 5개(메모리만)·순서 바꿈 | 앱을 다시 켜면 최근 목록이 비는지(디스크에 남지 않음 확인: `%APPDATA%\Deskhook` 안 grep). |
| 9 | (선택, 폰 앱) `phone_status` 메시지 | 안드로이드 `Hub.kt`: 연결 직후와 `ACTION_BATTERY_CHANGED`(권한 불필요, sticky)에서 5% 단위 바뀔 때만 `{"t":"phone_status","battery":82,"charging":false,"ip":"…"}`. PC `bridge.PHONE_MESSAGES`·`state`에 추가. **보내지 않는 옛 폰 앱과도 화면이 깨지지 않아야 한다**(배터리 줄 숨김). |
| 10 | 번역 키 정리(⑧), ja·zh 같은 키 | `--selftest` 키 일치 통과. en으로 760×520 캡처 5장, "Shared with 2 PCs"·"using this PC" 등 긴 문구 잘림 확인. |
| 11 | 전체 상태 점검 | 각 화면에서 마우스 올림·누름·Tab 초점·흐림. 금지 목록 점검: 그라데이션·그림자·글로우·장식 움직임·이모지·둥근 카드 나열·큰 진행 링 없음, ACCENT 사용처가 ④의 여섯 곳뿐인지, NEW 호박색이 점에만 쓰였는지. |

### 빼거나 미룬 것(의도적으로)

- 연락처 이름 읽기(READ_CONTACTS): 권한 추가·개인정보 부담. 대신 문자 알림 제목의 이름을 쓴다.
- 휴대폰 신호 세기: 의미가 약하고(같은 Wi-Fi가 중요) 권한·전력 부담. 배터리만.
- 알림 상세 오른쪽 칸(Raycast식 두 칸): 알림 본문이 짧아 가로를 쓸 이득이 적다. 문자만 두 칸.
- 숯색 판 적용: 토큰 구조만 이번에 정리, 전환은 다음 차수.
