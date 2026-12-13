# 통신 규약 v1 (폰 ↔ PC, 같은 Wi-Fi)

폰이 허브. 폰은 무리(group) 안의 모든 PC에 동시에 연결한다. PC끼리는 직접 연결하지 않는다. 설계 배경: [MULTI_PC.md](MULTI_PC.md).

## 포트
- PC TCP 47800: HTTP + WebSocket (PC가 서버, 폰이 클라이언트)
- PC UDP 47801: 찾기. 폰이 브로드캐스트 `PB?` → PC가 `{"pb":1,"name":"<PC 이름>","port":47800,"id":"<pc_id>"}` 회신

## HTTP
| 요청 | 인증 | 내용 |
|---|---|---|
| `POST /pair` `{"code","name","phone_id","group"}` | 6자리 코드 | → `{"token","pc_name","pc_id"}`. 5번 틀리면 60초 잠금(429). 코드는 PC 화면에, 5분마다·짝짓기 성공 때 바뀜 |
| `GET /ws?token=` | 토큰 | WebSocket |
| `POST /upload?token=&name=&id=` | 토큰 | 본문 = 파일 바이트 그대로. PC가 받은 파일 폴더에 저장 → `{"ok","name","size"}` |
| `GET /files/<fid>?token=` | 토큰 | PC가 `file_offer`로 알린 파일 내려받기 |
| `GET /app.apk` | 없음 | 폰 앱 설치 파일(PC 앱에 들어 있을 때) |
| `GET /` | 없음 | `{"pb":1,"name","id"}` |

토큰은 헤더 `X-PB-Token`으로도 된다. 토큰이 틀리면 401 → 폰은 그 PC를 "다시 짝짓기 필요"로 표시.

## WebSocket 메시지
JSON 한 줄. 모든 메시지에 `t`(종류). 폰이 만든 메시지에는 `from`(기기 id: 폰은 `phone_id`, PC는 `pc_id`)과 `seq`(보낸 쪽의 순번)를 붙인다.

### 폰 → PC
| t | 필드 | 뜻 |
|---|---|---|
| `snapshot` | `notifs[]`, `clip`, `sms_log[]`, `settings`, `peers[]`, `active_pc`, `files_log[]` | 연결 직후 한 번. PC는 자기 상태를 이것으로 **덮어씀** |
| `hello` | `name`, `model`, `app_version` | 폰 정보 |
| `notif` | `key`, `app`, `pkg`, `title`, `text`, `time`(ms), `sms_from`?(문자 알림이면 번호) | 알림 추가·갱신(같은 key면 갱신) |
| `notif_removed` | `key` | 폰에서 지워졌거나 어느 PC에서 닫음 → 모든 PC에서 지움 |
| `clip` | `id`, `text`, `origin` | 공유 클립보드 새 값. `origin`=처음 복사한 기기 id. PC는 자기가 origin이면 무시 |
| `sms_log` | `entry{id,to,body,time,state,by}` | 보낸 문자 기록 추가·갱신(state: queued·sent·failed, by: 보낸 PC id) |
| `settings` | `settings{…}`, `ver` | 무리 설정 새 값(ver가 더 클 때만 적용) |
| `peers` | `peers[{id,name,online,last_seen}]` | 무리 PC 목록 |
| `active_pc` | `id` | 지금 쓰는 PC(소리·팝업은 이 PC만. 비어 있으면 모두) |
| `file_log` | `entry{id,name,size,dir,pc,time}` | 파일 주고받은 기록 |
| `unpaired` | — | 이 PC가 무리에서 빠짐 → PC는 토큰 지우고 짝짓기 화면 |
| `pong` | | |

### PC → 폰
| t | 필드 | 뜻 |
|---|---|---|
| `clip` | `id`, `text` | 이 PC에서 복사함 → 폰이 폰 클립보드에 넣고 다른 PC에 `clip`(origin=이 PC)으로 전달 |
| `notif_dismiss` | `key` | 이 PC에서 알림을 닫음 → 폰이 모든 PC에 `notif_removed`. 설정 `dismiss_on_phone`이면 폰 알림도 지움 |
| `sms_send` | `id`, `to`, `body` | 문자 보내기 → 폰이 줄 세워 발송, `sms_log`로 모든 PC에 알림 |
| `file_offer` | `id`(fid), `name`, `size` | 폰이 `GET /files/<fid>`로 받아 `Download/<앱 이름>`에 저장 |
| `settings_set` | `settings{…}`, `base_ver` | 설정 바꿈 → 폰이 ver+1로 저장하고 모든 PC에 `settings` |
| `presence` | `idle_ms`, `locked` | 사용자 활동. 입력이 있을 때 최대 10초에 한 번, 잠김·풀림 때 바로 |
| `unpair_pc` | `id` | 다른 PC를 무리에서 빼기 |
| `ping` | | 25초마다(연결 유지) |

## 무리 설정 (settings) 기본값
```json
{"clip_share": true, "toast": true, "dismiss_on_phone": false,
 "muted_pkgs": [], "sms_log_days": 30}
```
PC별 설정(무리와 무관): `clip_share_this_pc`(이 PC 클립보드 함께 쓰기), 받은 파일 폴더, 언어, 시작 시 자동 실행.

## 지금 쓰는 PC 정하기 (폰)
- presence가 온 PC 중 `locked=false`이고 `idle_ms`가 가장 작은 PC. 그 값이 120초를 넘으면 `active_pc=""`(모두).
- 바뀔 때만 `active_pc`를 보낸다.

## 클립보드 되돌기 막기
- id = `<기기 id>-<seq>`. 각 기기는 마지막 본 id 50개와 마지막 내용 해시를 기억해 같은 것은 버린다.
- PC가 폰에서 받은 글자를 자기 클립보드에 넣은 직후 생기는 '변경'은 보내지 않는다(해시 비교).
- 길이 1MB 넘는 글자는 보내지 않는다.
