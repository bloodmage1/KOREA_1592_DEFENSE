# REA Module 01 — Core Loop, Day/Hour Clock & Economy Tick

> **대응 코드 모듈:** `godot/scripts/modules/GameClock.gd`
> **벤치마크 기준:** *They Are Billions* Survival Day/Hour Clock + Pause-While-Building + 8-Hour Economy Cycle

---

## 1. 시간 구조 및 시뮬레이션 루프

| 항목 | They Are Billions 원작 기준 | 임진왜란 1592 적용 규격 |
| :--- | :--- | :--- |
| 시간 단위 | `Day 001` ~ `Day 080`, `Hour 00` ~ `23` | `DAY 001` ~ 미션별 목표 일수, `00시` ~ `23시` |
| 1게임시간 길이 | 약 2.5초 (1일 = 60초) | `SECONDS_PER_GAME_HOUR = 2.5` (1배속 기준 1일 = 60초) |
| 경제 정산 주기 | **매 8게임시간** (하루 3회: 00시·08시·16시) | `INCOME_TICK_HOURS = 8` (20초마다 군자금·목재·석재·철·화약 일괄 정산) |
| 게임 속도 | 일시정지(`Space`), `1x` | 일시정지(`Space` / HUD 버튼), `1x`, `2x` 배속 지원 |

---

## 2. 일시정지(Tactical Pause) 규칙 — 핵심 손맛

*They Are Billions*의 전략적 깊이는 **일시정지 상태에서도 모든 전술 명령과 건설 배치가 가능**한 점에서 나옵니다.

* **일시정지 중 허용되는 행동:**
  * 카메라 이동(방향키, 마우스 휠 줌, 미니맵 클릭)
  * 유닛 단일/다중 선택, 부대 지정(`Ctrl+1~8`), 이동/어택땅/위치사수/타겟 우선순위 예약
  * 건물·성벽·성문·감시탑·함정 배치(즉시 자원 차감 후 `건설 중(UNDER_CONSTRUCTION)` 상태로 배치, 실제 건설 진행률은 재생 시 상승)
  * 감시탑 탑승/하차 명령 예약, 병영 생산 큐 등록
* **일시정지 중 정지되는 항목:**
  * `GameClock` 시간 흐름 (`sim_delta = 0.0`)
  * 유닛 이동/공격/애니메이션, 투사체/VFX, 웨이브 카운트다운, 건설 진행률, 8시간 경제 틱

---

## 3. 승패 및 지연전 상태 머신 (Match State Machine)

```mermaid
stateDiagram-v2
    [*] --> BOOT_LOADING
    BOOT_LOADING --> INTRO_VIDEO: 선택적 .ogv 존재 시
    BOOT_LOADING --> PLAYING: 영상 없을 시 즉시 시작
    INTRO_VIDEO --> PLAYING: 재생 완료 또는 ESC/Space 스킵
    PLAYING --> PAUSED: Space 또는 || 버튼
    PAUSED --> PLAYING: Space 또는 > 버튼
    PLAYING --> VICTORY: 최종 웨이브 섬멸 또는 생존 목표 일수 달성
    PLAYING --> DEFEAT_WITH_PROGRESS: 본영(Command Keep) 파괴
    DEFEAT_WITH_PROGRESS --> META_UPGRADE: 전술 포인트(TP) 정산
    VICTORY --> META_UPGRADE: 승리 보너스 TP + 다음 전투 해금
```

* **본영 파괴 판정:** `Command Keep` HP가 `0`에 도달하는 즉시 `mission_ended` 시그널 발생.
* **지연전 정산 공식 (1장 부산진성~한양 등 역사적 패배 구간 포함):**
  $$\text{TP} = \lfloor \text{생존 시간(초)} \times 1.5 \rfloor + (\text{처치 왜군 수} \times 4) + (\text{도달 웨이브} \times 30) + \text{승리 보너스}$$

---

## 4. GDScript 인터페이스 명세 (`GameClock.gd`)

```gdscript
class_name GameClock
extends Node

signal hour_passed(day: int, hour: int)
signal economy_tick_triggered(day: int, hour: int) # 매 8게임시간
signal pause_changed(is_paused: bool)
signal speed_changed(speed: float)

const SECONDS_PER_GAME_HOUR := 2.5
const INCOME_INTERVAL_HOURS := 8
```

---

## 5. 모듈 01 검증 기준 (Pass/Fail Gate)
1. `Space` 키 및 HUD 버튼으로 일시정지/재개가 즉각 전환되며, 일시정지 중에도 카메라·선택·건설 배치가 정상 동작한다.
2. 정확히 8게임시간(1배속 20초, 2배속 10초)마다 `economy_tick_triggered` 시그널이 정확히 1회 발생한다.
3. HUD 플립 시계(`DAY 001 06시`)와 아날로그 바늘 각도가 일시정지/`1x`/`2x` 상태를 즉시 반영한다.
