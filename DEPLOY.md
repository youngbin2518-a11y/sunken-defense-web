# 배포 절차 (GitHub → Render 무료) — 개인 물량막기

# 배포 절차 (GitHub → Render 무료) — 개인 물량막기

> **2026-12-18 21:07 KST 최종 배포(🏛️ 개물막 5.0 3구역 개편 — ⚔️ 방어 전장 / 💠 유닛 선택 비콘(1→2→3→4 4회 편성) / 🏛️ 업그레이드 건물 구역(건물 4동·8업글) + 3패널 미니맵(380×250) + 무한 소환 제거·전투 보상만·라운드 돌파 부활·세이브 v9)**: GitHub 웹 업로드 커밋 `da3c534`(sim.py·README) → `329300e`(static/index.html·style.css) → `7f448b9`(static/js art·render·hud·main·save) → `ae5baaf`(tests test_sim·test_ui·balance) · Render Manual Deploy 21:04:03 KST 시작(46.9s, **Deploy succeeded | Live**, source `ae5baaf`, deploy `dep-dcii2con74is738cupbg`, service `srv-dci7db2vcj2c73ekcnv0`) · 로컬 `test_sim.py` **12개 0실패**(맵·세트/건물·편성 순서/중복/4회 완성·무한소환 제거·전투/부활·업글 8종·세이브 v9·RTS/관전/채팅·15라운드·승패·JS 동기·밸런스) · `balance.py` **25/25 승리**(A·C·D·G·H 5편성 × seed 0~4, 4회 편성+업글만으로 Final 15 완주) · `test_ui.py` 통과(JS 오류 0, 스크린샷 29장 `01_lobby`~`29_mobile_portrait_rot`: 로비·3구역 전환(탭/키보드/Tab/미니맵)·1→2→3→4 비콘 편성(순서 위반·중복·5번째 거부)·업글 건물 4동 클릭 구매·RTS 드래그/우클릭 이동·일점사·전체선택·Round 1 돌파 후 v9 이어하기·실시간 채팅 양방향/XSS 방지·TOP10/돌파 공지·접속자·관전 잠금/복귀·BGM/음소거 토글·모바일 가로(레일 구역 탭·비콘 탭 선택·건물 탭 업글·💬 드로어)·세로 90도 회전 폴백) · 라이브 검증(`https://sunken-defense.onrender.com/healthz` 200 · index `개인 물량막기 5.0`/`id="formBar"`/`height="250"`/`data-zone="select"` · art.js `WGX = 82`/`upgrade: { x: 42, y: 4, w: 12, h: 12`/`select:  { x: 57, y: 0, w: 24, h: 24`/`function drawBeacon` · save.js `sd_solo_v9`/`v: 9`): **데스크톱 1440×900** 타이틀 `개인 물량막기 5.0 · 3구역 MASS DEFENSE` · 입장 `Round 1 / Final 15`·`pk [-1,-1,-1,-1]`·`sup 0/20`·`HP 1000`·세트 4×4·건물 4동 · 미니맵 선택 패널 클릭 → `zone=select`(cam 2208) · 2구역 먼저 비콘 클릭 거부 → 1구역 비콘(질럿 선봉대) 클릭 → 5기·섹터 1 배치 → 카드로 2·3·4구역(기계화·시즈·스톰) → `pk [1,1,1,0]`·20기·섹터 `[5,5,5,5]` · 키보드 `3` → 업그레이드 구역 · 건물(테란 아머리) 캔버스 클릭 → 카드 `공격력·화력·← 건물 목록` · 자원 0 구매 거부 `부족` · ⚔️ 전장 `1` → `[▶ ROUND 1 시작]`(3x) → 저글링 60기 → **R1 돌파**: 킬 60·미네랄 **410**·생명 1000·유닛 20기 유지(전사 병력 복귀)·Round 2 · 아머리 공격력 Lv.1 구매 `410 → 290` · `sd_solo_v9.picks = 1,1,1,0` · **실시간 4종**: 접속자 `영빈·친구`(onlineCount 2) · 채팅 `라이브 5.0 3구역 ㅋㅋ`↔`좋아 ㅋㅋ` 양방향 수신 · TOP10 `영빈 1라운드`·돌파 공지 `영빈님이 Round 1 돌파!` · 친구 클릭 관전 `specMe=친구`·specBar 표시·`speed` 명령 거부(관전 중 조작 잠금)·복귀 · BGM ON→OFF→ON · JS 오류 0 · **모바일 가로 844×390** `land=true·rotated=false`·레일 구역 탭 → 유닛 선택 구역 → 비콘 탭 1구역(화염 방화 소대) 5기 배치 · 💬 드로어 열림 → `모바일 라이브 채팅 ㅋㅋ` 전송 수신 · JS 오류 0 · 스크린샷 `live_42_lobby_5_0`~`live_54_mobile_chat`
> **2026-12-18 19:44 KST 최종 배포(스타1 감성 Web Audio 루프 BGM + 실시간 멀티 플레이 채팅)**: GitHub 웹 업로드 커밋 `6166b78`(static/index.html·style.css) → `7cd1a3d`(static/js audio·hud·main·net) → `f0070e2`(tests test_sim·test_ui + README) → `927c501`(app.py·sim.py·README) → `fdb0d65`(screenshots 28장) → `live_38~41` 4장 → `DEPLOY.md` · Render Manual Deploy `dep-dcigsuou01pc73cs0tog` 19:44:12 KST 시작(43s, **Deploy succeeded | Live**, source `fdb0d65`) · 로컬 `test_sim.py` **24개 0실패**(chat 테스트 추가: 120자·빈 메시지 무시·로비/관전 중 가능·60줄 보관/최근 40줄 전송·XSS 원문 보관) · `test_ui.py` 통과(JS 오류 0, 스크린샷 28장: 기존 25장 갱신 + `26_chat_desktop`·`27_mobile_chat`·`28_bgm_toggle`) · 라이브 검증(`https://sunken-defense.onrender.com/healthz` 200 · style.css `#chatPanel`/`#btnChat`/`body.mobile-land #chatPanel`/`.chatBadge` · index `btnBgm`·`btnChat`·`chatPanel`·`chatInput`·`chatSend`·`chatList` · audio.js `const BGM_VOL = 0.14`/`toggleBgm`/`bgmStatus` · net.js `function sendChat` · hud.js `function initChat`/`function renderChat`/`tx.textContent` · main.js `function applyChat`/`SFX.play('chat')` · `/api/state` `chat`·`chat_seq`): **BGM** 입장 직후 `on=true·playing=true·ctx=running·vol=0.14·level=0.140` · 🎵 토글 OFF `on=false·playing=false·sd_bgm=0` → ON `level=0.140` · **PC 채팅** 하단 콘솔 `#chatPanel [861,738,300,150]`(selPanel 안, `btnChat` display none) · Enter 전송 `라이브 채팅 테스트 — 영빈 ㅋㅋ` 수신 · 입력 중 `qwe1` 단축키 미간섭(buildMode null·유닛 0·미네랄 702→702) · 친구(`라이브친구`) 메시지 수신 + `SFX.play('chat')` 1회 · 답장 → 친구 화면 수신 · 일반 뽑기 1기 → Round 1 시작(적 13기·남은 적 60·채팅 3줄) · **모바일 가로 844×390**: `land=true·rotated=false`, `btnChat [808,2,28,21]` 표시·드로어 기본 닫힘(display none) · 친구 메시지 → 새 메시지 배지 `1` · 💬 탭 → 드로어 `[8,33,308,349]`(스테이지 `[0,27,596,363]` 안)·unread 0·배지 숨김 · 전송 버튼 탭 → 친구 수신 · ✕ 닫기 → display none · JS 오류 0·HTTP 실패 0 · 스크린샷 `live_38_live_lobby_bgm`·`live_39_live_chat_desktop`·`live_40_live_mobile_chat_closed`·`live_41_live_mobile_chat_open`
> **2026-12-18 18:56 KST 최종 배포(PC 우측 상태창·미니맵 확대 — 우측 사이드바 310px: 상단 큰 상태창+TOP10/돌파 소식 / 하단 큰 미니맵 288×182+자동진행 토글)**: GitHub 웹 업로드 커밋 `59efb25`(static/index.html·style.css) → `4a2335f`(static/js/render.js) → `aaf6d00`(tests/test_ui.py) → `6096106`(README.md) → `56c9830`(screenshots 25장) · Render Manual Deploy 18:55:46 KST 시작(56s, **Deploy succeeded | Live**, source `56c9830`, deploy `dep-dcig68ks728c7382r8u0`) · 로컬 `test_sim.py` 23개 0실패 · `test_ui.py` 통과(JS 오류 0, 스크린샷 25장 재생성) · 라이브 검증(`https://sunken-defense.onrender.com/healthz` 200 · style.css `#sideCol` 310px/`aspect-ratio:38/24`/`display:contents` 2회 · index `id="sideCol"`/`width="380" height="240"`/btnAuto in sideCol · render.js `W / 216`): **PC 1440×900** 우측 사이드바 `[1130,38,310,686]` · 상태창 `[1136,43,300,184]`(숫자 17px 2×2 카드) · TOP10/돌파 소식 `[1136,232,300,230]` · 미니맵 `[1136,467,300,216]`·캔버스 **288×182**(녹색 패드 10661px) · 자동진행 OFF `[1136,688,300,31]`(미니맵 하단) · 전장 캔버스 1130×686·맵 [89,75]~[1041,675]·타일 25px · 뽑기 일반(1섹터 하이템플러)·영웅(3섹터 케리건) → Round 1 시작 · 적 13기·남은 적 60·HP 1000 · **모바일 가로 844×390**: `land=true·rotated=false`, 레일 248px, 맵 596×363·타일 13px, resHud `[375,29,216,29]`(맵 오른쪽 위), 미니맵 숨김, 자동진행 fixed `[518,364,70,18]`(맵 오른쪽 아래), JS 오류 0·HTTP 실패 0 · 스크린샷 `live_34`~`live_37`
> **2026-12-18 18:10 KST 최종 배포(5칸 통로·5×5 코너 4섹터 대형맵(38×24) + 패널 슬림화·fitView)**: GitHub 웹 업로드 커밋 `11d46cc`(sim.py+README) → `95960bc`(static index/style) → `4e6e44a`(static/js art·render·save) → `e5cfc96`(tests) · Render Manual Deploy 18:10:42 KST(44.8s, **Deploy succeeded|Live**, source `e5cfc96`, deploy `dep-dcifh4jl550s738pmamg`) · 로컬 `test_sim.py` 23개 0실패 · `balance.py` 5/5(seed 0~4) 승리(생명 68·1000·411·1000·752) + 추가 5/5(seed 5~9) 승리 · `test_ui.py` 통과(JS 오류 0, 스크린샷 25장) · 라이브 검증(`https://sunken-defense.onrender.com/healthz` 200 · art.js `GX = 38, GY = 24` · render.js `hudTopInset` · save.js `sd_solo_v8` · style.css `--rail-w:248px`/`208px` · index `5×5 = 25칸씩`): 맵 38×24 `SPAWN [0,0]` `EXIT [20,11]` · 5칸 통로·5×5 섹터 4곳(100칸) · 배치 100 / 바닥 575 · PC fitView 타일 25px(상단 HUD 아래 배치: hudB 75, 맵 [146,82]~[1086,675]) · **패널 슬림** PC 우측 208px·하단 콘솔 176px·미니맵 190×120, 모바일 가로 레일 248px(29%) · 라이브 데스크톱(1920×896): 로비→입장→뽑기 4기(1섹터 1/5 벌쳐 → 4섹터 2/5 가디언·다크템플러) → Round 1 시작 → 42킬·남은 적 18·HP 1000·길막 교전 1 · 라이브 모바일 가로(844×390): `land`·타일 13px·맵 [48,38]~[548,355] 캔버스 596×363 안·hudB 34 아래 · JS 오류 0 · 스크린샷 `live_30`~`live_33` (참고: GitHub 저장소의 `screenshots/` 테스트 스크린샷은 웹 업로드 목록 오류로 이전 맵 그대로이며 최신 25장은 워크스페이스에만 있다 — 앱 동작과 무관)
> **2026-12-18 17:13 KST 배포(코너 정사각형 4섹터 지형 개편 — 통로 유지 · 4개 코너 3×3 패드(1~4) · 섹터 한도 min(9,ceil(인구/4)) · BLOCK_R 1.25 · 세이브 v7)**: GitHub 웹 업로드 커밋 `0ec9521`(sim.py+README) → `c04598b`(static index/style) → `ee7a524`(static/js art·hud·main·render·save) → `54734ec`(tests) → `aa9a519`·`e5b6a2d`(screenshots 25장) · Render Manual Deploy 17:13 KST(36.7s, **Deploy succeeded|Live**, source `e5b6a2d`, deploy `dep-dciem64s728c73fu573g`) · 로컬 `test_sim.py` 23개 0실패 · `balance.py` 5/5(seed 0~4)·추가 5/5(seed 5~9) 승리(전 시드 생명 1000/1000) · `test_ui.py` 통과(JS 오류 0) · 라이브 검증(`https://sunken-defense.onrender.com/healthz` 200 · art.js `MAP_SECTOR_ROWS`/`9ccf6a`/코너 패드 8회 · save.js `sd_solo_v7`·`v: 7` · index `코너의 정사각형 섹터`/`정사각형 패드`): 맵 24×15 `SPAWN [0,0]` `EXIT [12,6]` · 배치 **36칸**(3×3×4) / 바닥 219 · 섹터 그리드 art==client (`000…0111`/`33300000444…`/`222000…`) · 패드 번호 1~4 · 미니맵 녹색 패드 3244px · 뽑기: 1섹터 질럿 `(22.5,2.5)` → 2섹터 파이어뱃 `(1.5,11.5)` · 섹터 바 `[1,1,0,0]` · 일반 통로 `(15,2)` 클릭 배치 거부 토스트 `유닛은 1~4번 코너 섹터(녹색 정사각형)에만 배치할 수 있습니다` · Round 1 개전(적 14기·HP 1000·리미터 60) · JS 오류 0·HTTP 실패 0 · 스크린샷 `live_26`~`live_29`
> **2026-12-18 16:11 KST 배포(사각 소용돌이 4섹터 개편 — 섹터 1/2/3/4 분산 방어 · 섹터별 배치 한도 · 섹터 선택 바 · 섹터 가득 시 자동 선택)**: GitHub 웹 업로드 커밋 `da2ff8a`(sim.py+README) → `94e1bc7`(static index/style) → `ac84bdd`(static/js art·hud·main·render) → `48907e3`(tests) → `53442ea`(screenshots 25장) · Render Manual Deploy 16:11:46 KST(34.9s, **Deploy succeeded|Live**, source `53442ea`) · 로컬 `test_sim.py` 23개 0실패 · `balance.py` 5/5(seed 0~4)·추가 5/5(seed 5~9) 승리 · `test_ui.py` 통과(JS 오류 0) · 라이브 검증(`/healthz` 200 · hud.js `secBar` 4회 · art.js `SECTOR 1` 2회 서빙): 타이틀 `개인 물량막기 · MASS DEFENSE`·로비 `15 ROUND MASS DEFENSE · 사각 소용돌이 4섹터 · 실시간 TOP10` · 맵 24×15 `SPAWN [0,0]` `EXIT [12,6]`·배치 202/바닥 219·섹터 그리드 art==client · 섹터 바 `1섹터 0/5*`…`4섹터 0/5`(기본 선택 1섹터) · 뽑기 701→612 vulture `(20.5,1.5)` 1섹터 배치 `1/5` · 2섹터 선택 후 5회 뽑기 → `2섹터 5/5*!` · 한 번 더 뽑기 → 토스트 `섹터 2: 가득 찼습니다 (5/5) → 섹터 3 자동 선택` `3섹터 1/5*` · 상점 질럿 `(12,1)` 1섹터 배치 → 섹터 `[2,5,1,0]` 8기 · Round 1 길막 교전 최대 3·킬 60·생명 1000·돌파 → Round 2(`마린`)·일점사 5기 focus=1 일치 · 관전 친구(3섹터 2기·한도 5) `sec [0,0,2,0]`·`👁 친구`·조작 잠금·복귀 · 이어하기(Round 2·6기·섹터 `[0,5,1,0]`·`sd_solo_v6`/`sd_best_v5`) · 모바일 가로(844×390 land·rotated=false·섹터 바 4버튼 표시·미니맵 숨김·전체 선택) · JS 오류 0·HTTP 실패 0 · 스크린샷 `live_18`~`live_24` · 지형 평균 채도 10.7(회색)
> **2026-12-18 14:09 KST 배포(스테이지별 단일 유닛 물량 · 모바일 겹침 수정 · 대형 유닛 배율 상한)**(스테이지별 단일 유닛 물량 · 모바일 겹침 수정 · 대형 유닛 배율 상한)**: GitHub 웹 업로드 `0b30c48` 대응 커밋들(`458c568` sim+README → `static/js` → `style.css` → `tests` = `a41a007`) · Render Manual Deploy 14:08:55 KST(33.7s, **Deploy succeeded|Live**) · 라이브 검증: 예고 `저글링 x50`(단일 유닛) · 통로 (11,2)(15,2)(19,2) 질럿 + 플랫폼 마린 배치 → 교전·길막 발생(blocked 1) · 모바일 가로 상단 `#speedBar`(236~309px) ↔ `#onlineBar`(318~527px) **겹침 없음** · JS 오류 0 · 스크린샷 `live_15~17`
> **2026-12-18 13:51 KST 배포(진짜 개인물량막기 1차)**: 커밋 `bec41f4`→`38c3746` · Manual Deploy 34.2s Live · 업글 5종·관리 5종·배속 3x·저글링 리틴트(크림 0%)·길막 교전·강제정리/중복정리·세이브 v5 이어하기 검증 · JS 오류 0
> **2026-12-18 13:51 KST 배포 완료(진짜 개인물량막기 — 통로 직접 배치·길막 몸빵 · 200기 대물량 · 1x/2x/3x 배속)**: GitHub 웹 업로드 커밋 `bec41f4`(sim.py·app.py·README) → `c4845cb`(static) → `static/js` → `static/sprites/zergling_anim.png` → `tests` → `tools` → `38c3746`(screenshots) · Render Manual Deploy 13:51:18 KST(34.2s, **Deploy succeeded|Live**) · 라이브 `https://sunken-defense.onrender.com` 검증: `#speedBar`/`#spd3` 서빙 · 업글 탭 5종(공격력·방어력·공속·**치명타·뽑기확률**) · 관리 탭 5종(판매·재배치·**중복정리·강제정리**·자동진행) · 배속 3x 반영(`G.me.sp=3`) · 다음 웨이브 예고 `저글링 total 45` · 배치 가능 타일 198(통로)+76(플랫폼) · 세이브 키 `sd_solo_v5` · 저글링 SCR 시트 크림 픽셀 **0%**·적색 33.6%(리틴트 라이브 확인) · 실제 플레이: 통로 (11,2)(15,2)(19,2) 질럿 길막 + 플랫폼 마린 → 교전·킬 19·길막 교전 발생 · 강제정리 15기 재배치 · 중복정리 3기(+111) · 새로고침 후 **이어하기** 복원(stage 1·유닛 4) · JS 오류 0 · FPS 60(스테이지 1) · 스크린샷 `live_09~14`
> **2026-12-18 배포 완료(실제 리마스터 SCR 다프레임 모션)**: GitHub 웹 업로드 커밋 `d43fa31` (`art.js` `ANIM_SHEET`/`SHEET_FACE`/`usesSheet` · `static/sprites/{zergling,goliath,darktemplar,ultralisk,torrasque}_anim.png` · `tools/scr_frames.py` · `tests/_sheet_shot.py`·`test_ui` 시트 검증) · Render Manual Deploy 12:59 KST(34.3s, **Deploy succeeded|Live**) · 라이브 `/static/sprites/{key}_anim.png` 5종 200 서빙(75~288KB) · 라이브 세션 `ART.sheetReady()=true`·`usesSheet` 5키 true·`faceOf`(goliath·darktemplar=1, zergling=-1) 확인 · 정지 아군 유닛 140ms 프레임 차이 571px(실제 프레임 재생) · 스테이지1 저글링 6기 트랙 행군 · JS 오류 0 · 스크린샷 `live_08_scr_anim.png`·`live_08b_scr_zoom.png`
> GIF 출처: `starcraft.fandom.com` — `Zergling SCR Game1.gif`(6f) · `Goliath SCR Game1.gif`(0~9f) · `DarkTemplar SCR GameAnim1.gif`(6~11f) · `Ultralisk SCR Game1.gif`(0~14f) · 토라스크는 울트라 프레임 크림슨 보정. 나머지 20종은 128×128 리마스터 고화질 스틸 유지 + 8프레임 메시 워프.
>
> **2026-12-18 배포 완료(미니맵→실시간 접속자·TOP10 상황판 · 통로 중앙선 행군 · 좌우 반전 수정 · 8프레임 부위별 모션)**: GitHub 웹 업로드 커밋 `3717b25` · Render Manual Deploy 12:30 KST(40.3s, Deploy succeeded|Live) · 라이브 `/static/index.html` `statusPanel`·`spOnlineList`·`spTopList` 서빙·`minimap` 제거 · `art.js` `SPR_BASE_FACE`/`buildAnimFrames`/`ANIM_N = 8` · 라이브 모바일 가로 검증(8프레임 시트·flip 규칙·중앙 행군 spread 1.66칸/maxOff 0.83칸/bad 0·JS 오류 0) · 스크린샷 `live_06_status_land.png`·`live_07_centerline_land.png`
> **2026-12-18 배포 완료(모바일 가로·광폭 통로·뽑기 1:1·다음 웨이브 예고·세이브 v4)**: 최종 라이브 소스 커밋 `fb99f98` · Manual Deploy 11:25 KST · 빌드 후 `/static/js/view.js` 200 · `render.js` `drawNextPreview` · `save.js` `sd_solo_v4` 서빙 확인 · 라이브 플레이 검증(가로 844×390 레일 레이아웃·터치 배치·뽑기 1:1·물량 웨이브) 오류 0
> **2026-12-18 배포 완료**: https://sunken-defense.onrender.com (Render Free, Blueprint `sunken-defense`, service id `srv-dci7db2vcj2c73ekcnv0`, GitHub https://github.com/youngbin2518-a11y/sunken-defense-web)
> 공개 Git 저장소 연결(자동 배포 없음) → 수정 후에는 Render 대시보드에서 **Manual Deploy → Deploy latest commit**.
> `gh` 토큰은 push 권한이 없어, 이전과 같이 **브라우저 GitHub 웹 upload** 로 변경 파일을 올리고 Render 대시보드에서 수동 배포합니다.

이 저장소는 이미 로컬에서 `git commit` 까지 끝나 있습니다. 아래 두 가지만 하면 라이브 URL이 생깁니다.

## 1) GitHub 공개 저장소 만들기

GitHub 웹(로그인: `youngbin2518-a11y`) → **New repository**

- Repository name: `sunken-defense-web`
- Public
- README/.gitignore/gitignore 템플릿 추가 **하지 않음** (빈 저장소여야 push가 깔끔합니다)

만든 뒤 이 폴더에서:

```bash
cd sunken-defense-web
git remote add origin https://github.com/youngbin2518-a11y/sunken-defense-web.git
git branch -M main
git push -u origin main
```

> `gh` 토큰은 저장소 생성 권한이 없어서, 저장소 **생성만** 웹에서 하면 push는 git 자격증명으로 그대로 됩니다.

## 2) Render 무료 웹 서비스 만들기

`https://dashboard.render.com` (이미 로그인된 세션) → **New + → Web Service** → 위 저장소 연결

| 항목 | 값 |
| --- | --- |
| Name | `sunken-defense` (URL: `https://sunken-defense.onrender.com`) |
| Region | Singapore (한국에서 가장 가까움) |
| Branch | `main` |
| Runtime | Python 3 |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn -w 1 --threads 32 --timeout 120 -b 0.0.0.0:$PORT app:app` |
| Instance Type | **Free** |
| Health Check Path | `/healthz` |
| Auto-Deploy | Yes |

또는 저장소의 `render.yaml` 로 **Blueprint** 배포해도 같은 설정이 됩니다.

## 3) 배포 후 확인

1. `https://sunken-defense.onrender.com/healthz` → `ok`
2. 접속 → 닉네임/종족/색상 → **게임 입장** → **준비 완료** → 5초 카운트다운 → 시작
3. 성큰 건설 → 웨이브 1 몬스터 격퇴 확인
4. 친구에게 같은 링크 전달 → 2~4인 동시 플레이 확인

무료 플랜은 15분 미사용 시 슬립 → 첫 접속 30~60초 소요. 단일 프로세스 인메모리 상태이므로
**인스턴스는 1개만** 사용하세요(무료 플랜 기본값).
