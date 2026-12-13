# Deskhook 화면 디자인 설계안

- 대상: `deskhook_app/ui/main_window.py`·`widgets.py`·`theme.py`·`icons.py`, `assets/make_icon.py`
- 근거: `docs/screens/before/`의 15장(ko 데이터 5, ko 첫 실행 5, en 5)과 코드
- 지킬 것: 종이색 바탕·먹색 글자·강조색 하나(#2A5B8C)·가는 선·글자 크기와 굵기로 위계. 그라데이션·글로우·그림자·유리 카드·장식 애니메이션·이모지·둥근 카드만의 배치·큰 진행 링은 쓰지 않는다.
- 기술 한계: PySide6 위젯 + QSS, 아이콘은 QPainter 경로(SVG·새 의존성 없음).

지금 화면은 색·글꼴·버튼 상태가 이미 차분하게 잡혀 있다. 고칠 것은 대부분 **배치(빈 공간, 첫 실행 화면이 흩어짐)**, **겹치는 정보**, **상태 표시의 구분**이다.

---

## ① 화면별 진단

| 화면 | 문제 | 근거(스크린샷·코드) | 심각도 |
|---|---|---|---|
| 공통 | **첫 실행(빈) 화면에서 위젯이 세로로 흩어진다.** 알림 화면은 제목이 창 가운데(y≈165)로 내려가고 안내 문구가 y≈470에 떨어져 있다. 문자·파일도 라벨과 입력칸 사이가 60~80px씩 벌어진다. | `ko-empty-notifs/sms/files.png`. 목록을 `setVisible(False)`로 숨기면 레이아웃에 늘어날 위젯이 없어 남은 높이가 라벨들 사이에 나뉜다(`_page()`에 끝 stretch 없음). | 높음 |
| 공통 | **목록 상자가 항목 2~3개여도 바닥까지 늘어나** 큰 흰 빈칸이 생긴다. | `ko-notifs`(아래 250px 빈칸), `ko-sms`, `ko-files`, `ko-link`(`setMaximumHeight(200)`에 행 2개 → 빈 상자 110px). | 높음 |
| 공통 | **페이지 제목이 이름뿐이다.** 왼쪽 메뉴에서 이미 굵게 선택된 "알림"을 20px로 한 번 더 쓴다. 정보가 없는 머리글이다. | 모든 화면 상단. | 중간 |
| 공통 | 창 제목 "Deskhook — 폰과 PC 연결"의 부제가 연결 화면 이름과 겹치고, 지금 어떤 폰과 연결됐는지는 알려 주지 않는다. | `app.window_title` | 낮음 |
| 공통 | 첫 실행 때 알림·문자·파일·클립보드가 각자 다른 방식으로 "연결 안 됨"을 처리한다. 알림은 회색 문장 하나, 문자·파일은 보내기 버튼만 흐려지고 이유가 없다. 클립보드는 체크 상자가 켜진 채로 눌리고 "이 PC에 복사"도 눌린다(빈 내용). | `ko-empty-*` | 높음 |
| 왼쪽 메뉴 | 아래쪽 "설정과 정보" 버튼은 가운데 정렬인데 그 위 폰 이름·상태는 왼쪽 정렬이라 줄이 어긋난다. | `ko-notifs` 하단, `en-*`에서 더 잘 보인다. `flat` 버튼은 text-align 기본(가운데). | 중간 |
| 왼쪽 메뉴 | 연결 상태가 글자색 하나로만 구분된다("연결됨" 파랑 굵게, "연결 끊김" 회색). 폭이 좁은 곳에서는 눈에 잘 안 띈다. 연결 안 됐을 때 "연결 메뉴에서 폰을 연결하세요"라고 쓰지만 누를 수 없다. | `ko-empty-*` 하단 | 중간 |
| 왼쪽 메뉴 | 알림이 몇 개 왔는지는 알림 화면에 들어가야 보인다. | — | 낮음 |
| 알림 | 문자 알림(답장 있는 행)만 줄 간격이 넓다. "답장" 버튼(높이 32)이 첫 줄 높이를 키워 앱 이름과 제목 사이가 벌어진다. | `ko-notifs` 2번째 행: 다른 행보다 18px 높다. | 중간 |
| 알림 | 제목 옆 개수 "3개"가 12px 회색이라 제목 기준선과 어긋나 보이고, en에서는 "3"만 남아 뜻이 약하다. | `en-notifs` | 낮음 |
| 문자 | 보내기 상태 색이 섞였다. "보냄"은 파랑 굵게, "보내는 중"은 회색, **"보내지 못함"도 회색**이라 실패가 묻힌다. | `_fill_sms`: `"ok" if state == "sent" else "off"` | 높음 |
| 문자 | 오른쪽 상태 글자의 위치가 행마다 다르다(글자 길이에 따라 왼쪽 끝이 달라짐). | `ko-sms` "보내는 중"·"보냄" | 낮음 |
| 문자 | 받는 사람·내용 라벨(13px 굵게)과 "보낸 문자"(15px 굵게) 위계는 맞지만, 글자 수 표시(`sms.chars`)가 보내기 버튼과 한 줄이라 처음엔 빈 줄로 보인다. | `ko-sms` | 낮음 |
| 파일 | 받은 폴더 경로가 아무 꾸밈 없는 글자로 떠 있고, 긴 경로면 그대로 넘친다. "폴더 열기"(테두리)와 "바꾸기"(납작)가 같은 줄에서 무게가 다르다. | `ko-files` | 중간 |
| 파일 | "이 창에 끌어다 놓으세요"라고 안내하지만 놓을 곳이 보이지 않고, 끌어 올 때 화면이 아무 반응도 하지 않는다. | `dragEnterEvent`에 표시 없음 | 중간 |
| 파일 | 주고받은 파일 행에 방향(폰으로/PC로)이 글자로만 있다. 받은 파일을 열 방법이 없다. | `ko-files` | 낮음 |
| 클립보드 | 체크 상자 두 개가 같은 들여쓰기라 "이 PC도 함께 쓰기"가 위 항목에 딸린 설정이라는 것이 안 보인다. "(무리 전체)"라는 괄호 설명이 라벨에 붙어 있다. | `ko-clip` | 중간 |
| 클립보드 | 미리보기 칸이 한 줄짜리 내용에도 340px 높이를 차지한다. 비어 있을 때는 큰 흰 상자만 있다. | `ko-clip`, `ko-empty-clip` | 중간 |
| 클립보드 | 클립보드 함께 쓰기가 켜져 있으면 이 PC 클립보드에 이미 같은 내용이 들어 있으므로 "이 PC에 복사" 버튼은 대부분 할 일이 없다(같은 일을 두 번). | `_copy_clip` | 낮음 |
| 연결(연결 전) | **안내 순서와 화면 순서가 다르다.** 1단계가 "앱 설치"인데 설치 주소는 맨 아래, 3단계의 코드는 가운데에 있다. | `ko-empty-link` | 높음 |
| 연결(연결 전) | **설치 주소가 3개 섞여 나온다.** `100.87.35.47`(Tailscale, 100.64.0.0/10 대역)이 정렬 때문에 맨 위에 오고, `192.168.75.103`(가상 어댑터로 보임)도 함께 나온다. 같은 Wi-Fi의 폰이 열 수 있는 주소는 보통 `192.168.0.254` 하나다. | `lan_ips()`가 문자열 정렬, 대역 구분 없음 | 높음 |
| 연결(연결 전) | 주소를 고르거나 복사하기 어렵다(본문 글자에 붙어 있음). | `apk_label` | 중간 |
| 연결(연결 후) | **"연결된 폰" 머리글 + "Galaxy S25 · 연결됨" 한 줄**은 왼쪽 아래 폰 이름·상태와 똑같다. 머리글이 이름뿐이다. | `ko-link` 위쪽, 사이드바 아래 | 중간 |
| 연결(연결 후) | PC 목록의 오른쪽 글자가 **줄마다 x 위치가 다르다**("연결됨"이 1행은 x≈903, 2행은 "빼기" 때문에 x≈857). "사용 중"과 "연결됨"이 둘 다 파랑 굵게라 무엇이 상태인지 구분이 안 된다. | `ko-link`, `en-link` | 높음 |
| 연결(연결 후) | "무리 설정"의 체크 상자가 폰이 끊기면 흐려지는데 이유가 없다. "무리"라는 말이 화면마다 나온다(무리 설정, 무리 전체, 이 무리에서). 일상어가 아니다. | `ko-link`, `ko-clip`, `sms.log_empty` | 중간 |
| 연결(연결 후) | "이 폰과 연결 끊기"(위험)가 PC 목록·설정 아래 오른쪽 끝에 떨어져 있어 무엇을 끊는지 위치로 알 수 없다. "다른 PC 추가"는 안내 창 하나만 띄운다(본문에 적으면 될 내용). | `ko-link` | 중간 |
| 영어 | 글자 넘침은 이번 스크린샷 폭(940)에서는 없다. 최소 폭 760에서 위험한 곳: PC 행(긴 이름 + In use + Connected + Remove), 문자 메타 줄(번호·시간·"sent from 긴 PC 이름"), 폴더 경로. 모두 자르기(…) 처리가 없다. | `en-link`, `en-sms` | 중간 |
| 영어 | "Dismissing on a PC also clears it on the phone"는 체크 상자 라벨로는 문장 구조가 어색하다. | `en-link` | 낮음 |

---

## ② 디자인 토큰

`theme.py`의 색 값은 대부분 그대로 둔다. 새로 넣는 것만 ★.

### 색

| 이름 | 값 | 쓰는 곳 |
|---|---|---|
| PAPER | #FAF8F2 | 창·페이지 바탕, **목록 바탕(새로)** |
| SURFACE | #FFFFFF | 입력칸, 미리보기, 선택된 메뉴 항목, 놓기 영역 |
| SUNK | #F3F1EA | 왼쪽 메뉴 바탕, 흐린 버튼 바탕 |
| HOVER_FILL / PRESS_FILL | #EFEDE6 / #E6E3DA | 납작·아이콘·메뉴 버튼 마우스 올림/누름 |
| ROW_HOVER | #F3F1EA ★(값 변경: 종이 바탕 위에서 보이게) | 목록 행 마우스 올림 |
| INK | #1F2421 | 제목·본문 |
| INK2 | #4A4F4B | 보조 본문, 아이콘 기본 |
| MUTED | #6C716D | 메타 줄(앱·시간), 꺼진 상태 |
| FAINT | #9A9E99 | 흐린 글자, 빈 화면 아이콘 |
| LINE / LINE_STRONG | #E2E0D8 / #CFCCC2 | 행 구분선 / 버튼·입력 테두리 |
| ACCENT | #2A5B8C | 주요 버튼, 연결됨 점, 선택 표시, 초점 테두리, 링크 |
| ACCENT_SOFT / ACCENT_LINE | #E6EEF5 / #C9DAEA | 놓기 영역 끌어 올 때, 메뉴 선택 |
| DANGER / DANGER_LINE | #B3261E / #EBCFCB | 보내지 못함, 연결 끊기, 빼기 |
| WARN / WARN_SOFT / WARN_LINE | #8A5A00 / #F6EEDC / #E8D9B5 | 중요 업데이트 배지만 |
| STATUS_ON ★ | = ACCENT | 상태 점(연결됨) |
| STATUS_OFF ★ | = FAINT | 상태 점(끊김·대기) |

상태 색 규칙(새로): **연결됨·보냄 = 파랑 점 + 먹색 글자**, **끊김·보내는 중 = 회색 점 + 회색 글자**, **실패 = 빨강 글자**, **사용 중 = 색 없음(보조 글자)**. 글자 자체를 파랑 굵게 쓰는 `QLabel#ok`는 상태 점으로 바꾼다. 강조색이 화면에 여기저기 흩어지지 않게 하기 위함이다.

### 글자

| 이름 | 크기/굵기 | 쓰는 곳 |
|---|---|---|
| title | 20 / 600 | 페이지 제목(한 화면에 하나) |
| h2 | 15 / 600 | 구역 머리글(보낸 문자, 함께 쓰는 PC) |
| h3 | 13 / 600 | 입력 라벨, 행의 제목, 사이드바 폰 이름 |
| body | 13 / 400, INK | 본문 |
| body2 | 13 / 400, INK2 | 설명 문장 |
| caption | 12 / 400, MUTED | 메타 줄, 보조 설명 |
| code | 34 / 600 MONO, 자간 6 | 연결 코드 |
| url ★ | 13 / 400 MONO, INK | 설치 주소(고르기 쉬움) |

### 간격 (4의 배수로 통일)

- 쓰는 값: 4 · 8 · 12 · 16 · 24 · 32. 지금 코드의 6·10·14·18·22는 아래처럼 바꾼다: 6→8, 10→12, 14→16, 18→16, 22→24.
- 페이지 여백: 좌우 32, 위 24, 아래 24 (지금 28/22/28/24).
- 제목 아래 16, 구역 사이 24, 라벨과 입력칸 사이 8, 체크 상자 사이 8.
- 행 안쪽: 좌우 16, 위아래 12. 행 안 줄 사이 2.

### 높이

| 이름 | 값 | 쓰는 곳 |
|---|---|---|
| H_BUTTON | 34 | 보통·주요 버튼, 입력칸 |
| H_FLAT | 32 | 납작 버튼 |
| H_ICON | 28 | 아이콘 버튼(행의 ✕) |
| H_ROWLINK ★ | 24 | 행 안의 글자 버튼("답장", "빼기", "열기") — 행 높이를 키우지 않게 |
| H_BADGE | 26 | 업데이트 배지 |
| H_NAV | 36 | 왼쪽 메뉴 항목 |
| ROW_MIN ★ | 48 | 한 줄 행(PC 목록), 두 줄 행은 내용대로 |
| DROP_H ★ | 88 | 파일 놓기 영역 |
| SIDEBAR_W | 208 | 왼쪽 메뉴 폭(그대로) |
| 모서리 | 4 / 6 | 작은 것 / 버튼·입력·놓기 영역. 10은 쓰지 않는다 |

---

## ③ 컨트롤 상태표

| 컨트롤 | 기본 | 마우스 올림 | 누름 | 키보드 초점(Tab) | 흐림 | 선택·켜짐 |
|---|---|---|---|---|---|---|
| 주요 버튼 `primary` | ACCENT 바탕, 흰 글자 600 | ACCENT_HOVER | ACCENT_PRESS | 2px INK 테두리(지금 그대로) | PRIMARY_DISABLED 바탕, FAINT 글자 + **아래에 이유 한 줄(④ 참고)** | — |
| 보통 버튼 | SURFACE, LINE_STRONG 1px | 테두리 LINE_HOVER | SUNK 바탕 | 2px ACCENT 테두리 | SUNK, LINE, FAINT | — |
| 위험 버튼 `danger` | SURFACE, DANGER 글자, DANGER_LINE | 테두리 DANGER | DANGER_SOFT 바탕 ★ | 2px DANGER 테두리 ★(지금은 파랑) | 보통 버튼 흐림과 같음 | — |
| 납작 버튼 `flat` | 투명, INK2 | HOVER_FILL, INK | PRESS_FILL | 2px ACCENT | 투명, FAINT | PRESS_FILL |
| 행 글자 버튼 `rowlink` ★ | 투명, ACCENT 13/600, 높이 24, 좌우 6 | 밑줄 | ACCENT_PRESS 글자 | 2px ACCENT 테두리, 모서리 4 | FAINT | — |
| 행 글자 버튼(위험) | 투명, MUTED ★(평소엔 조용히) | **DANGER 글자 + 밑줄** | DANGER | 2px DANGER | FAINT | — |
| 아이콘 버튼 `icon` | 투명, 아이콘 MUTED ★ | HOVER_FILL, 아이콘 INK | PRESS_FILL | 2px ACCENT | 아이콘 FAINT | — |
| 왼쪽 메뉴 `nav` | 투명, INK2, 아이콘 INK2 | HOVER_FILL, INK | PRESS_FILL ★ | 2px ACCENT | — | SURFACE 바탕, LINE 테두리, INK 600, **아이콘 ACCENT ★** |
| 입력칸·글 쓰는 칸 | SURFACE, LINE_STRONG | LINE_HOVER | — | 2px ACCENT(마우스 초점도) | SUNK, LINE, FAINT | — |
| 체크 상자 | 16px, CHECK_LINE 테두리 | 테두리 INK2 | — | 2px ACCENT 테두리 | SUNK, LINE / 켜진 채 흐림은 LINE_STRONG 채움 | ACCENT 채움 + 흰 체크 |
| 목록 행 | PAPER(목록이 바탕과 같은 색), 아래 LINE 1px | ROW_HOVER | — | (행은 초점 안 받음) | — | — |
| 놓기 영역 ★ | SURFACE, LINE_STRONG 1px 실선 | 테두리 LINE_HOVER | — | — | SUNK, LINE, 글자 FAINT(연결 안 됨) | 끌어 오는 중: ACCENT_SOFT 바탕 + ACCENT 1px 테두리 + 글자 "놓으면 폰으로 보내요" |
| 상태 점 ★ | 8px 원. 켜짐 ACCENT / 꺼짐 FAINT | — | — | — | — | — |
| 메뉴 항목 | 투명 | ACCENT_SOFT | — | ACCENT_SOFT | FAINT | 체크 표시 ACCENT |

QSS 보충:
```
QPushButton#danger:pressed { background: DANGER_SOFT; }
QPushButton#danger[kbd="true"] { border: 2px solid DANGER; padding: 0 13px; }
QPushButton#nav:pressed { background: PRESS_FILL; }
QPushButton#rowlink { background: transparent; border: 1px solid transparent; border-radius: 4px;
                      padding: 0 6px; min-width: 0; color: ACCENT; font-weight: 600; }
QPushButton#rowlink:hover { text-decoration: underline; }
QPushButton#rowlink[tone="danger"] { color: MUTED; font-weight: 400; }
QPushButton#rowlink[tone="danger"]:hover { color: DANGER; text-decoration: underline; }
QPushButton#rowlink[kbd="true"] { border: 2px solid ACCENT; padding: 0 5px; }
QFrame#drop { background: SURFACE; border: 1px solid LINE_STRONG; border-radius: 6px; }
QFrame#drop[over="true"] { background: ACCENT_SOFT; border-color: ACCENT; }
QFrame#drop:disabled { background: SUNK; border-color: LINE; }
QScrollArea#rows, QWidget#rowsbody { background: PAPER; border: none; }
QFrame#rows_top { background: LINE; max-height: 1px; min-height: 1px; }   /* 목록 위 선 하나 */
QLabel#url { font-family: MONO; font-size: 13px; color: INK; }
QLabel#state_fail { color: DANGER; font-size: 12px; }
```
`_KbdFocus`는 `QAbstractButton`만 보므로 `rowlink`도 자동 적용된다. 새 `QFrame#drop`은 초점을 받지 않는다(옆 버튼이 키보드 경로).

---

## ④ 화면별 바꿀 것

### 공통 뼈대

1. **목록을 `QListWidget` 상자에서 "선으로 나눈 행"으로 바꾼다.**
   - 새 도우미 `RowList(QScrollArea)`(widgets.py): `objectName="rows"`, 테두리 없음, 바탕 PAPER. 안쪽 `QWidget#rowsbody`에 `QVBoxLayout(spacing 0)`, 행마다 아래 LINE 1px(`QFrame#rowline`), **맨 끝에 `addStretch(1)`**. 맨 위에도 LINE 1px 하나.
   - 행이 적으면 남은 자리는 종이 바탕이라 빈 흰 상자가 생기지 않는다. 행이 많으면 스크롤.
   - `set_rows(widgets)`: 기존 행을 지우고 다시 채운다(지금의 `clear()` + `_add_row` 대체). 스크롤 위치는 유지.
   - 행 위젯 `QWidget#rowitem`은 바탕 투명, 마우스 올림 ROW_HOVER(`WA_StyledBackground` 켜기 + `WA_Hover`).
2. **빈 상태 블록 `EmptyState`**(widgets.py): 세로로 `아이콘 32px FAINT` → 8 → `h3 한 줄` → 4 → `caption 설명` → 16 → (있으면) 버튼. 왼쪽 정렬, 목록이 있던 자리 맨 위(위 여백 24)에 놓고 **그 아래 `addStretch(1)`**. 화면 가운데로 띄우지 않는다.
3. **`_page()` 끝에 항상 stretch가 오도록** 한다. 목록·미리보기처럼 늘어날 위젯이 없는 화면(연결 전, 문자·파일 빈 상태)은 마지막에 `v.addStretch(1)`. 이것만으로 첫 실행 화면의 흩어짐이 사라진다.
4. **연결 안 됨 알림 줄 `OfflineBar`**: 문자·파일·클립보드 화면 제목 바로 아래, 폰이 없거나 끊겼을 때만 보인다. 높이 40, 바탕 SUNK, 위아래 LINE 1px, 왼쪽에 상태 점(FAINT) + body2 글자 + 오른쪽 `flat` 버튼.
   - 폰 없음: "폰을 연결하면 쓸 수 있어요." [연결하기] → `go("link")`
   - 끊김: "Galaxy S25와 연결이 끊겼어요. 같은 Wi-Fi인지 확인하세요." (버튼 없음)
5. **페이지 제목에 의미를 붙인다.** 제목 줄 = `title` + 오른쪽에 그 화면의 동작 버튼. 제목 아래 caption 한 줄로 "무엇이 보이는지"를 쓴다(이름만 있는 머리글 해소).
   - 알림: "알림" + caption "Galaxy S25 · 3개" (개수는 제목 옆이 아니라 이 줄로 옮겨 기준선 어긋남도 없앤다)
   - 문자: "문자" + caption "Galaxy S25로 보내요"
   - 파일: "파일" + caption "받은 파일은 Downloads\Deskhook에 저장돼요"(경로는 폴더 이름까지만, 전체는 아래 폴더 줄)
   - 클립보드: "클립보드" + caption "켜져 있음 · PC 2대와 폰" / "꺼져 있음"
   - 연결: "연결" + caption "Galaxy S25 · PC 2대" / 연결 전 "폰과 이 PC를 처음 연결해요"
   - 폰이 없을 때 caption은 비운다(OfflineBar가 대신 말한다).
6. **창 제목**: 연결됐으면 `Deskhook · Galaxy S25`, 아니면 `Deskhook`. 새 키 `app.window_title_phone`. 부제 "폰과 PC 연결"은 뺀다.
7. **긴 글자 자르기**: PC 이름·폴더 경로·문자 메타 줄은 `ElideLabel`(이미 있음)로 바꾼다. PC 이름은 끝을 자르고(ElideRight), 경로는 가운데를 자른다.

### 왼쪽 메뉴

- 메뉴 항목 오른쪽에 **알림 개수**(caption, MUTED, 오른쪽 정렬, 0이면 숨김). `QPushButton` 안에 `QHBoxLayout`으로 `QLabel#navcount`를 넣거나, 버튼 텍스트 대신 아이콘+라벨+개수 라벨을 직접 배치한 `NavItem(QPushButton)`. 선택된 항목은 아이콘을 ACCENT로 다시 칠한다(`setIcon` 교체).
- 아래 폰 블록을 **누를 수 있는 한 덩어리**(`QPushButton#nav` 모양, 높이 52, 왼쪽 정렬)로 바꾼다:
  - 1줄: 폰 이름(h3) / 없으면 "연결된 폰 없음"
  - 2줄: 상태 점 8px + caption "연결됨" · "연결 끊김" · "눌러서 폰 연결"(`status.pair_hint` 바꿈)
  - 누르면 `go("link")`.
- "설정과 정보" 버튼은 **왼쪽 정렬**(`text-align: left; padding: 0 12px`), 폭 꽉 채움, 높이 32. 위 폰 블록과 글자 시작 x가 같게(좌 여백 12 + 안쪽 12).
- 업데이트 배지는 지금 위치 그대로. 같은 "새 버전 설치"가 배지·설정 메뉴·트레이 메뉴 세 곳에 있다. 배지가 보일 때는 설정 메뉴 항목을 빼고("업데이트 확인"만 남김) 두 곳으로 줄인다.

### 알림

- 행 구성(위→아래): `caption "앱 이름 · 19:50"` / `h3 제목` / `body2 본문(최대 3줄, 넘으면 …)`.
- 오른쪽 동작은 **행 오른쪽 위에 한 줄로**: [답장](rowlink, 높이 24, 문자 알림만) + [✕](icon 28). 둘을 `QHBoxLayout`으로 묶고 `Qt.AlignTop`, 위 여백 -2로 caption 줄과 맞춘다. 답장 버튼이 행 높이를 키우지 않는다.
- 제목 줄 오른쪽 "모두 닫기"는 그대로(flat). 알림이 0개면 숨김.
- 빈 상태:
  - 연결됨, 알림 없음: 아이콘 `bell` / "새 알림이 없어요" / "폰에 알림이 오면 여기에 보여요."
  - 폰 없음: 아이콘 `phone` / "아직 연결된 폰이 없어요" / "폰을 연결하면 폰 알림이 여기에 보여요." / [폰 연결하기](primary) → `go("link")`

### 문자

- 받는 사람 라벨 + 입력칸(34) — 8 — 내용 라벨 + 글 쓰는 칸(높이 96, 그대로) — 8 — 한 줄: 왼쪽 글자 수(caption, 0자면 "0자"로 항상 보여 빈 줄처럼 안 보이게) / 오른쪽 [보내기](primary).
- 연결 안 됐을 때: 입력칸·글 쓰는 칸은 쓸 수 있게 두고(미리 써 둘 수 있음) 보내기만 흐리게. 이유는 위 OfflineBar가 말한다.
- "보낸 문자"(h2) — 8 — RowList.
- 행: 왼쪽 열 `caption "010-9876-5432 · 20:49 · NINEROW-MAIN에서 보냄"`(ElideRight) / `body 본문`. 오른쪽 열은 **고정 폭 88px, 오른쪽 정렬**: 상태 점 + 상태 글자.
  - 보냄: 점 ACCENT + INK2 "보냄"
  - 보내는 중: 점 FAINT + MUTED "보내는 중"
  - 보내지 못함: DANGER "보내지 못함" + 그 아래 rowlink "다시 보내기"(받는 사람·내용을 위 칸에 채움). 새 키 `sms.retry`.
- 빈 상태(연결됨): 아이콘 `message` / "보낸 문자가 없어요" / "함께 쓰는 PC 어디서 보내도 여기에 쌓여요."

### 파일

- 제목 아래(설명 문장 `files.hint`는 놓기 영역 안으로 옮기고 삭제):
- **놓기 영역 `QFrame#drop`**(높이 88, 폭 꽉 채움): 가운데가 아니라 왼쪽 정렬 한 줄 배치 — 왼쪽에 아이콘 `to-phone` 24px INK2, 12, 글자 두 줄(h3 "여기에 파일을 끌어다 놓으세요" / caption "폰의 Download\Deskhook 폴더로 보내요"), 오른쪽에 [파일 고르기…](primary, 지금의 "폰으로 파일 보내기"). 
  - 창 어디에 끌어 와도(`dragEnterEvent`) 파일 화면으로 넘어가고 놓기 영역에 `over=true` → `repolish`. `dragLeaveEvent`·`dropEvent`에서 false. 의미 있는 상태 변화라 움직임 없이 색만 바뀐다.
  - 폰 연결 안 됨: 영역·버튼 흐림(`setEnabled(False)`).
  - 폰 쪽 저장 위치를 모르면 caption은 "폰으로 보내요"만.
- **받은 폴더 줄**(24 아래): h3 "받은 파일 폴더" — 8 — 한 줄: 폴더 아이콘 16 + 경로 `ElideLabel`(가운데 자르기, body2, 늘어남) + [열기](보통 버튼) + [바꾸기…](보통 버튼). 두 버튼을 같은 무게로. `files.open_folder`="열기", `files.change_folder`="바꾸기…".
- **주고받은 파일**(h2) — 8 — RowList. 행: 왼쪽 방향 아이콘 16(`to-phone` / `to-pc`, INK2) + 열: body 파일 이름(ElideMiddle) / caption "폰으로 보냄 · 20:35 · 410.2 KB". 오른쪽: 이 PC가 받은 파일이면 rowlink "폴더에서 보기"(새 키 `files.show`), 다른 PC가 받은 파일이면 없음.
- 빈 상태: 아이콘 `file` / "주고받은 파일이 없어요" / "보내거나 받은 파일이 여기에 쌓여요."

### 클립보드

- 설명 문장 `clip.hint`는 짧게: "한 곳에서 복사하면 폰과 함께 쓰는 PC에 같이 복사돼요. 폰에서는 공유 메뉴나 알림의 「PC로 클립보드」를 쓰세요."
- 체크 상자 위계:
  - "클립보드 함께 쓰기" (모든 PC 공통) — 아래에 caption "폰과 함께 쓰는 모든 PC에 적용돼요" (들여쓰기 24, 체크 상자 글자 시작과 맞춤)
  - 8
  - "이 PC도 함께 쓰기" — **들여쓰기 24**(부모에 딸린 설정임을 위치로 보여 줌). 부모가 꺼지면 흐림(지금 그대로).
  - 폰이 없으면 둘 다 흐림(OfflineBar가 이유).
- "마지막으로 함께 쓴 내용"(h2) — 4 — caption "노트북 (거실)에서 · 20:41"(시간 추가) — 8 — 미리보기 칸:
  - **높이는 내용에 맞추되 최소 64, 최대 200**(`document().size()`로 계산해 `setFixedHeight`), 그 아래 `addStretch(1)`. 한 줄짜리에 340px 상자가 생기지 않는다.
  - 미리보기 칸 바로 아래 오른쪽에 [이 PC에 다시 복사](보통 버튼, 아이콘 `copy`). 이 PC 클립보드 내용이 이미 같으면 흐리게 + 툴팁 "이 PC 클립보드에 이미 있어요". 비었으면 숨김.
- 빈 상태(내용 없음): 미리보기 칸·버튼 대신 EmptyState — 아이콘 `clipboard` / "아직 함께 쓴 내용이 없어요" / "어느 기기에서든 복사하면 여기에 보여요."

### 연결 — 연결 전(처음 실행)

번호 붙은 3단계를 **화면 순서 그대로** 배치한다. 단계마다 왼쪽에 번호 열(폭 28, h2 "1" MUTED), 오른쪽에 내용. 단계 사이 LINE 1px + 위아래 16.

1. **폰에 앱 설치** (h3)
   - body2 "폰 브라우저에서 이 주소를 열어 설치 파일을 받으세요."
   - 8
   - 주소 한 줄: `QLabel#url`(MONO 13, 고르기 가능) + [복사](flat, 아이콘 `copy`). **주소는 하나만**(아래 규칙).
   - 다른 주소가 있으면 caption 버튼 "다른 주소 보기 (2)" → 펼치면 나머지 주소를 caption으로, 각 주소 뒤에 종류 표시("VPN", "가상 어댑터일 수 있음"). 
   - 이미 설치했으면 건너뛰라는 caption은 넣지 않는다(단계 번호로 충분).
2. **같은 Wi-Fi에 연결** (h3)
   - body2 "폰과 이 PC가 같은 Wi-Fi에 있어야 해요. 이 PC: 192.168.0.254"
3. **폰 앱에서 이 PC 고르고 코드 입력** (h3)
   - body2 "폰 앱의 「PC 찾기」에서 NINEROW-MAIN을 고르고 아래 코드를 입력하세요." (PC 이름을 넣어 여러 PC 중 고르기 쉽게)
   - 8
   - 코드 `QLabel#code`(34/600, "258 391")
   - caption "4:58 뒤에 새 코드로 바뀌어요"
- 마지막 `addStretch(1)`.

**주소 고르기 규칙**(`bridge.lan_ips()`를 `lan_ips_ranked()`로 감싸 화면에서만 씀, 기존 함수는 유지):
- 1순위: 기본 경로 주소(지금 `connect(("10.255.255.255",1))`로 얻는 값)가 사설 대역(10/8, 172.16/12, 192.168/16)이면 그것.
- 2순위: 나머지 사설 대역 주소.
- 뒤로 보냄 + "VPN" 표시: 100.64.0.0/10(Tailscale·CGNAT), 그 밖의 공인 주소.
- `ipaddress.ip_address(ip) in ip_network("100.64.0.0/10")`로 판별(표준 라이브러리).
- 가상 어댑터는 socket만으로 확실히 구분할 수 없으므로 표시하지 않고 순서만 뒤로(1순위가 아니면 2순위 안에서 원래 순서).
- 주소가 없으면 지금 문구 `link.no_ip`.

### 연결 — 연결 후

- 제목 caption: "Galaxy S25 · PC 2대".
- **폰 줄**(머리글 "연결된 폰" 삭제): 한 행(RowList와 같은 모양, 위아래 LINE) — 아이콘 `phone` 16 / h3 "Galaxy S25" / 상태 점 + caption "연결됨 · 192.168.0.31"(폰 주소를 알면) / 오른쪽 [연결 끊기](danger, 보통 크기). 위험 버튼을 그것이 끊는 대상 옆으로 옮긴다. 사이드바 폰 블록과 겹치는 정보지만 이 행은 "끊기"라는 동작을 위한 자리라 남긴다.
- 24
- **함께 쓰는 PC**(h2) + 오른쪽에 [PC 추가](flat, 아이콘 `plus`) — 4 — caption `link.group_hint`(지금 문구 유지, "무리" 없음).
- 8 — RowList(최대 높이 제한 삭제, 행 수만큼). 행 높이 48, **열 고정**:
  - 아이콘 `laptop` 16 INK2 | 이름 ElideLabel(늘어남) + 이 PC면 뒤에 caption "이 PC" | **"사용 중" 열 폭 64**(caption INK2, 해당 PC만) | **상태 열 폭 88, 왼쪽 정렬**: 점 + caption "연결됨"/"연결 끊김" | **동작 열 폭 56, 오른쪽 정렬**: rowlink(위험) "빼기" (이 PC 행은 빈 자리 그대로 둬서 열이 어긋나지 않게).
  - 열 폭은 글자 폭으로 계산: `max(fontMetrics().horizontalAdvance(t) for t in (네 언어 문구)) + 8`을 한 번 구해 쓴다(영어 "Disconnected"가 가장 김).
- [PC 추가]를 누르면 안내 창 대신 **목록 바로 아래에 펼쳐지는 안내**(caption 3줄 + 이 PC가 아닌 다른 PC에서 할 일): "1. 다른 PC에 Deskhook을 설치하고 엽니다. 2. 폰 앱의 「PC 찾기」에서 그 PC를 고릅니다. 3. 그 PC 화면의 코드를 폰에 입력합니다." 다시 누르면 접힘. 안내 창(`notice`) 하나가 줄어든다.
- 24 — **모든 PC 공통 설정**(h2, "무리 설정" 바꿈) — 8 — 체크 상자 2개(사이 8). 폰이 끊겼으면 흐리게 + 아래 caption "폰과 연결되면 바꿀 수 있어요"(새 키 `link.settings_offline`).
- 마지막 `addStretch(1)`. 아래쪽 버튼 줄(다른 PC 추가 / 연결 끊기)은 없어진다(위로 옮김).

### 대화상자(알림 창·정보 창)

- 지금 모양 유지. 위험 확인 창(`link.forget_ask`, `link.remove_ask`)의 마지막(주요) 버튼은 `primary`가 아니라 **`danger` 채움**(새 objectName `dangerfill`: DANGER 바탕, 흰 글자, 누름 #8F1E18)으로. 위험한 동작에 파란 주요 버튼을 쓰지 않는다. `notice(..., danger=True)` 인자 추가.

---

## ⑤ 화면 속 아이콘

모두 24칸 격자, 선 굵기는 `default_stroke`(16px → 1.5) 그대로, 둥근 끝·둥근 이음. `icons.py`의 `_shape`에 추가하고 `NAMES`에 넣는다.

| 이름 | 쓰는 곳 | 그리는 법(24 격자) |
|---|---|---|
| bell, message, file, clipboard, phone | 메뉴, 빈 상태(32px FAINT) | 지금 것 유지 |
| laptop | PC 목록 | 지금 것 유지 |
| `to-phone` ★ | 파일: 폰으로 보냄, 놓기 영역 | 폰 `_rect(12.5, 3, 8, 15, 1.8)` + 화살표 `_line(3, 10.5, 10, 10.5)`, `_poly((7, 7.5), (10, 10.5), (7, 13.5))` + 바닥 점 없음 |
| `to-pc` ★ | 파일: PC로 받음 | 노트북 `_rect(9, 5, 12, 9, 1.5)`, `_line(7.5, 17.5, 22, 17.5)` + 화살표 `_line(2, 10, 7, 10)`, `_poly((4.5, 7.5), (7, 10), (4.5, 12.5))` |
| `reply` ★ | 알림 "답장" 앞(14px, 선택) | `_poly((10, 6), (4.5, 11), (10, 16))` + 곡선 `QPainterPath(4.5,11)` → `cubicTo(12,11, 19.5,11, 19.5,18.5)` |
| `wifi` ★ | 연결 전 2단계 앞(선택) | 원호 3개: `arcTo` 중심 (12, 19), 반지름 4·8·12, 시작각 45°, 길이 90° + 점 `(12, 19, 1.4)` |
| `copy` | 주소 복사, 클립보드 | 지금 것 유지 |
| `plus` | PC 추가 | 지금 것 유지 |
| `folder` | 받은 폴더 줄 | 지금 것 유지 |
| `status-dot` ★ | 상태 점 | 선 없이 채운 점 `(12, 12, 4)` — 8px로 그리면 지름 2.7이라 작으므로 **상태 점은 아이콘이 아니라 `QLabel#dot` 8×8에 `border-radius: 4px; background: …`** 로 그린다. 아이콘 목록에는 넣지 않는다 |
| `sliders` | 설정과 정보 | 지금은 14px에서 점이 선에 묻혀 햄버거(≡)처럼 보인다. 점 반지름 2 → **2.4**, 점 자리의 선을 끊어(`_line(4,7,6.6,7)`, `_line(11.4,7,20,7)` 식) 점이 보이게 |

색 규칙: 메뉴 아이콘 INK2(선택 시 ACCENT), 행 아이콘 INK2, 빈 상태 FAINT, 버튼 안 아이콘은 버튼 글자색. 아이콘에 채움 배경·원형 바탕은 두지 않는다.

---

## ⑥ 앱 아이콘 검토

`assets/preview.png` 기준.

**좋은 점**
- 상징 2개(폰 + 모니터, 양방향 화살표)로 하는 일이 드러난다. 대표 색 #2A5B8C가 화면 강조색과 같아 한 제품으로 읽힌다. 형제 앱(Zipsa 녹색, Hushpad 보라)과 겹치지 않는다.
- 40px 이하를 폰 + 굵은 화살표로 줄인 판이 따로 있다. 16·20·24·32·40·48·64·128·256 모두 들어 있다.
- 밝은·어두운 바탕 모두 파란 타일이 분명히 보인다.

**고칠 점**
1. **48·64px이 가장 약하다.** 큰 그림을 그대로 줄여 모니터 안 화살표가 3~4px 굵기, 폰 홈 점이 1px 남짓이 된다(미리보기 6·7번째). → 48·64용 **중간 판**을 하나 더 만든다: 모니터 화면 안 화살표를 빼고 **폰과 모니터 사이에 굵은 화살표 두 줄**(두께 64/1024), 폰 홈 점 삭제, 모니터 테두리 두께 46 → 60.
2. **16px에서 폰이 "속 빈 막대"로 뭉갠다.** 폰 안쪽 화면(BG 색)이 2px 남짓이라 테두리만 남아 흐릿하다. → 16·20용은 **폰을 꽉 찬 실루엣**(안쪽 화면 없음)으로, 화살표 두께 92 → 110, 화살표 머리 비율 1.6 → 1.4(머리가 서로 닿지 않게). 24~40은 지금 작은 판 유지.
3. **노란 화살표(#E8B24C)는 두 번째 색**이다. 아이콘에서는 "주고받음"을 보여 주는 상징이라 유지해도 좋다. 다만 어두운 바탕 16px에서 노랑과 파랑 사이 명도 차가 작아 보이면(미리보기 아래 줄 첫 칸) 16·20px만 화살표를 종이색(FG)으로 바꾸는 것을 권한다. 실제로 `pv` 확대 비교 후 결정.
4. **타일 모서리**: 1024 기준 반지름 210(20%)은 Windows 11 앱 아이콘보다 둥근 편이다. 작은 판(200)과 큰 판 차이를 없애고 **둘 다 184(18%)**로 맞추면 크기가 바뀔 때 윤곽이 튀지 않는다.
5. **큰 판의 폰 뒤 BG 테두리(겹침 표시)**: 폰이 모니터와 겹치지 않으므로(폰 x1+22=412 < 모니터 x0=470) 필요 없는 그림이다. 지워도 같다. 대신 폰을 모니터 쪽으로 40px 옮겨 겹치게 하면 "연결"이 더 읽힌다 — 선택 사항.
6. **트레이 상태**: 트레이 아이콘이 연결 여부와 상관없이 같다. 끊김일 때 16·20·24px **회색 타일 판**(BG를 #6C716D로)을 `app_off.ico`로 만들어 `tray.setIcon`에 쓰면 열어 보지 않아도 상태를 안다. 깜빡임은 쓰지 않는다.
7. 미리보기에 **16·20·24px의 2배 확대(가장 가까운 이웃)** 줄을 하나 더 넣어 픽셀 단위로 확인한다.

`make_icon.py` 구조 제안: `draw_full()`(≥128), `draw_mid()`(48·64), `draw_small()`(24~40), `draw_tiny()`(16·20), `draw_off(size)`(트레이 끊김). `frames`는 크기별로 고른다. 안드로이드 mipmap(48~192)은 48·72는 `draw_mid`, 나머지는 `draw_full`.

---

## ⑦ 새 번역 키 (ko / en)

`selftest`가 네 파일의 키가 같은지 검사하므로 ja·zh에도 같은 키를 넣는다(값은 영어로 먼저 넣고 번역은 나중에).

| 키 | ko | en |
|---|---|---|
| app.window_title | Deskhook | Deskhook |
| app.window_title_phone | Deskhook · {phone} | Deskhook · {phone} |
| page.notifs_sub | {phone} · {n}개 | {phone} · {n} |
| page.sms_sub | {phone}로 보내요 | Sent through {phone} |
| page.files_sub | 받은 파일은 {folder}에 저장돼요 | Received files go to {folder} |
| page.clip_on | 켜져 있음 · PC {n}대와 폰 | On · {n} PCs and the phone |
| page.clip_off | 꺼져 있음 | Off |
| page.link_sub | {phone} · PC {n}대 | {phone} · {n} PCs |
| page.link_first | 폰과 이 PC를 처음 연결해요 | Connect your phone to this PC |
| offline.no_phone | 폰을 연결하면 쓸 수 있어요. | Connect a phone to use this. |
| offline.lost | {phone}와 연결이 끊겼어요. 같은 Wi-Fi인지 확인하세요. | Lost connection to {phone}. Check that both are on the same Wi-Fi. |
| offline.connect | 연결하기 | Connect |
| status.pair_hint | 눌러서 폰 연결 | Click to connect a phone |
| empty.notifs_title | 새 알림이 없어요 | No new notifications |
| empty.notifs_text | 폰에 알림이 오면 여기에 보여요. | Notifications from the phone appear here. |
| empty.nophone_title | 아직 연결된 폰이 없어요 | No phone connected yet |
| empty.connect_btn | 폰 연결하기 | Connect a phone |
| empty.sms_title | 보낸 문자가 없어요 | No sent messages |
| empty.sms_text | 함께 쓰는 PC 어디서 보내도 여기에 쌓여요. | Messages sent from any PC in the group appear here. |
| empty.files_title | 주고받은 파일이 없어요 | No file transfers yet |
| empty.files_text | 보내거나 받은 파일이 여기에 쌓여요. | Files you send or receive appear here. |
| empty.clip_title | 아직 함께 쓴 내용이 없어요 | Nothing shared yet |
| empty.clip_text | 어느 기기에서든 복사하면 여기에 보여요. | Copy on any device and it appears here. |
| sms.retry | 다시 보내기 | Send again |
| files.drop_title | 여기에 파일을 끌어다 놓으세요 | Drop files here |
| files.drop_text | 폰으로 보내요 | They'll be sent to the phone |
| files.drop_over | 놓으면 폰으로 보내요 | Release to send to the phone |
| files.pick | 파일 고르기… | Choose files… |
| files.open_folder (바꿈) | 열기 | Open |
| files.change_folder (바꿈) | 바꾸기… | Change… |
| files.show | 폴더에서 보기 | Show in folder |
| clip.hint (바꿈) | 한 곳에서 복사하면 폰과 함께 쓰는 PC에 같이 복사돼요. 폰에서는 공유 메뉴나 알림의 「PC로 클립보드」를 쓰세요. | Copy on one device and it's copied to the phone and every PC in the group. On the phone, use Share or "Clipboard to PC" in the notification. |
| clip.share_group (바꿈) | 클립보드 함께 쓰기 | Share clipboard |
| clip.share_group_hint | 폰과 함께 쓰는 모든 PC에 적용돼요 | Applies to the phone and every PC in the group |
| clip.copy (바꿈) | 이 PC에 다시 복사 | Copy to this PC again |
| clip.same | 이 PC 클립보드에 이미 있어요 | Already on this PC's clipboard |
| clip.from (바꿈) | {who}에서 · {time} | From {who} · {time} |
| link.step_install | 폰에 앱 설치 | Install the phone app |
| link.step_install_text | 폰 브라우저에서 이 주소를 열어 설치 파일을 받으세요. | Open this address in the phone's browser to download the installer. |
| link.more_ips | 다른 주소 보기 ({n}) | Other addresses ({n}) |
| link.ip_vpn | VPN | VPN |
| link.step_wifi | 같은 Wi-Fi에 연결 | Join the same Wi-Fi |
| link.step_wifi_text | 폰과 이 PC가 같은 Wi-Fi에 있어야 해요. 이 PC: {ip} | The phone and this PC must be on the same Wi-Fi. This PC: {ip} |
| link.step_code | 폰 앱에서 이 PC 고르고 코드 입력 | Choose this PC in the phone app and enter the code |
| link.step_code_text | 폰 앱의 「PC 찾기」에서 {pc}를 고르고 아래 코드를 입력하세요. | In the phone app, tap "Find PCs", choose {pc} and enter this code. |
| link.copy | 복사 | Copy |
| link.copied | 복사했어요 | Copied |
| link.forget (바꿈) | 연결 끊기 | Disconnect |
| link.add_pc (바꿈) | PC 추가 | Add a PC |
| link.add_pc_steps | 1. 다른 PC에 Deskhook을 설치하고 엽니다.\n2. 폰 앱의 「PC 찾기」에서 그 PC를 고릅니다.\n3. 그 PC 화면의 코드를 폰에 입력합니다. | 1. Install and open Deskhook on the other PC.\n2. In the phone app, tap "Find PCs" and choose that PC.\n3. Enter the code shown on that PC. |
| link.group_settings (바꿈) | 모든 PC 공통 설정 | Settings for all PCs |
| link.opt_dismiss_phone (en만 바꿈) | (그대로) | Also clear it on the phone when dismissed on a PC |
| link.settings_offline | 폰과 연결되면 바꿀 수 있어요 | Available when the phone is connected |
| sms.log_empty (바꿈) | (empty.sms_text로 대체, 키 삭제 가능) | — |

없앨 수 있는 키: `link.phone`, `link.install`, `link.install_text`, `link.pair_steps`, `link.add_pc_text`, `notif.count`, `notif.empty`, `notif.need_pair`, `files.hint`, `files.send`(→ `files.pick`), `files.log_empty`, `sms.log_empty`. 지울 때 네 파일에서 함께 지운다.

"무리"라는 말은 화면에서 모두 뺀다(→ "함께 쓰는 PC", "모든 PC 공통"). `link.remove_ask`, `link.unpaired`의 "무리"도 "함께 쓰는 PC 목록"으로 바꾼다.

---

## ⑧ 적용 순서와 확인 방법

1. **뼈대(눈에 가장 큰 효과)** — `_page()` 끝 stretch, `RowList`, `EmptyState`. 첫 실행 화면 흩어짐과 큰 빈 상자가 여기서 해결된다.
   - 확인: 폰 없이 실행해 다섯 화면 캡처 → 제목이 맨 위(y≈24)에 있고, 안내가 제목 바로 아래 묶여 있는지. 데이터 있는 상태에서 행 2개 아래가 종이색인지.
2. **상태 표시** — `QLabel#dot`, 문자 상태 3색, PC 목록 고정 열, 사이드바 폰 블록 버튼화, "설정과 정보" 왼쪽 정렬.
   - 확인: PC 목록에서 "연결됨"의 x가 모든 행에서 같은지(캡처를 겹쳐 보거나 `widget.mapTo(page, QPoint()).x()` 출력). 실패 문자를 넣어(state="failed") 빨강인지.
3. **연결 화면** — 3단계 순서 재배치, `lan_ips_ranked()`, 주소 복사, 연결 후 폰 행·PC 추가 펼침·위험 버튼 이동.
   - 확인: Tailscale이 켜진 이 PC에서 첫 주소가 `192.168.0.x`인지, "다른 주소 보기 (2)"에 100.x가 "VPN"으로 붙는지. 단위 시험: `lan_ips_ranked(["100.87.35.47","192.168.75.103","192.168.0.254"], primary="192.168.0.254")` → `192.168.0.254`가 첫째, `100.87.35.47`이 마지막.
4. **파일·클립보드·문자 세부** — 놓기 영역과 끌어 오기 표시, 폴더 줄, 클립보드 들여쓰기·높이 맞춤, 다시 보내기.
   - 확인: 탐색기에서 파일을 끌어 다른 화면(알림)에 올리면 파일 화면으로 바뀌고 영역이 파랑 바탕이 되는지, 창 밖으로 빼면 돌아오는지.
5. **페이지 제목 caption·창 제목·번역 키** — ko/en 먼저, ja/zh는 같은 키에 en 값.
   - 확인: `--selftest`(키 일치 검사) 통과. 언어를 en으로 바꾸고 창을 최소 폭 760×520으로 줄여 다섯 화면 캡처 → 글자가 넘치거나 겹치지 않고 "…"로 잘리는지. 긴 PC 이름(30자)과 긴 경로로 시험.
6. **아이콘** — `icons.py` 새 모양, `sliders` 수정 / `make_icon.py` 중간·아주 작은 판, 끊김 트레이 판.
   - 확인: `python assets/make_icon.py` 후 `preview.png`(밝은·어두운 바탕 + 16·20·24 2배 확대 줄)를 눈으로 확인. 화면 아이콘은 16·24·32px로 한 장에 늘어놓은 시트를 만들어 확인(예: `icons.pixmap`으로 그려 저장하는 짧은 스크립트).
7. **상태 전부 확인** — 각 화면에서 마우스 올림·누름·Tab 초점(2px 테두리, 자리 흔들림 없음)·흐림을 직접 확인. 위험 버튼 Tab 초점이 빨강인지, 확인 창의 마지막 버튼이 빨강 채움인지.
8. **전후 비교** — `docs/screens/after/`에 같은 이름으로 15장을 다시 찍어 `before`와 나란히 놓고 점검 목록(그라데이션·그림자·장식 움직임·이모지·카드만의 배치 없음, 강조색 하나)을 확인.
