# CRITIC_DISPATCH.md — 5대 도메인 파일 소유권 격리 및 독립 비평가 호출 프로토콜

매 라운드 채점은 구현 컨텍스트가 전혀 없는 **새 비평가 세션(Fresh Critic Instance)**에서만 수행한다.

---

## 1. 모듈별 파일 소유권 격리 규칙 (5-Domain Ownership Matrix)
구현 에이전트는 단일 수정 태스크에서 **담당 도메인 모듈 1개만 수정**할 수 있다.

| 담당 도메인 | 허용된 수정 경로 (Write Allowed) | 접근 금지 경로 (Read-Only) |
| :--- | :--- | :--- |
| **1. Blender 3D 에셋 파이프라인** | `scripts/blender/`, `assets/models/` | `src/`, `electron/` |
| **2. 데스크톱 쉘 & 코어 경제·시간** | `electron/`, `src/core/` (`clock`, `economy`, `state`, `pause`) | `scripts/blender/`, `src/render3d/`, `src/ui/`, `src/ai/` |
| **3. 전투·소음·3D 고지대 길찾기** | `src/ai/`, `src/combat/` (`flowField`, `elevation`, `noise`, `infection`, `waves`) | `scripts/blender/`, `src/render3d/`, `src/ui/` |
| **4. Three.js 3D 씬·인스턴싱·안개** | `src/render3d/` (`sceneManager`, `glbLoader`, `instancedPool`, `fogShader`, `decals`, `particles`) | `scripts/blender/`, `src/core/`, `src/ai/`, `src/ui/` |
| **5. 대시보드 HUD·툴팁·테크트리** | `src/ui/` (`hud`, `minimap`, `tooltip`, `techModal`) | `scripts/blender/`, `src/core/`, `src/ai/`, `src/render3d/` |

---

## 2. 피드백 수정 우선순위 강제 (1라운드 = 1계층 수정)
상위 Phase에 `FAIL`이 존재하면 하위 Phase 결함은 해당 라운드에서 수정 지시하지 않는다.

1. **Phase 1 — Blender `.glb` 에셋, 3D 접지·고지대 구조 및 코어 루프**
   - 시각: `V-01`(데스크톱 1920x1080 분할 및 HUD), `V-02`(`.glb` 조형·피벗 접지·그림자), `V-03`(고지대 `+2.5m` 단차 및 경사로), `V-04`(에너지 데칼 무 Z-Fighting)
   - 로직: `G-01`(`.glb` 30종 폴리곤·피벗 감사), `G-02`(일시정지 예약), `G-03`(전력망), `G-04`(경제 틱), `G-06`(감염 폐허 전환)
2. **Phase 2 — 고지대 전술 상호작용, 소음 어그로 및 UI 가독성**
   - 시각: `V-07`(12시간 경고 배너), `V-08`(툴팁 및 테크트리 모달)
   - 로직: `G-05`(채집 중복 차단), `G-07`(고지대 사거리 `+2.0`·경사로 우회·성벽 돌파), `G-08`(소음 어그로), `G-09`(테크트리·웨이브 스폰)
3. **Phase 3 — `InstancedMesh` 대규모 군집, 전장의 안개 셰이더 및 `60 FPS` 최적화**
   - 시각: `V-05`(군집 분포 및 화염 투명도), `V-06`(3D 전장의 안개 3단계 및 미니맵 뷰 박스)
   - 로직: `G-10`(`1,140`기 드로우콜 `<= 150`, 평균 `<= 16.67ms` 및 승패 판정)

---

## 3. 새 시각 비평가(`visual_critic`) 호출 프롬프트 템플릿

> **[SYSTEM PROMPT — Fresh Session Only]**
> 너는 Three.js + Blender 3D 데스크톱 전략 게임의 시각 품질 검수관(`visual_critic`)이다. 코드를 추측하지 말고 오직 이미지 픽셀과 3D 입체/접지 상태만 검사하라.
>
> **[입력 자료]**
> 1. 레퍼런스 스크린샷 6장 (`ref_01` - `ref_06`)
> 2. `layout.json` (`window`, `three_scene_config`, `ui_layout`, `ui_theme`)
> 3. `visual_critic_rubric.md` (`V-01` - `V-08`)
> 4. 데스크톱 프레임버퍼 캡처본 5장 (`artifacts/round_{N}/scene_01` - `scene_04b`)
>
> **[지시사항]**
> - `V-01` - `V-08` 전 항목을 검사하고 특히 원시 큐브 도형 사용 여부(`V-02`), 고지대 단차 음영(`V-03`), 데칼 Z-Fighting(`V-04`)을 엄격히 색출하라.
> - 주관적 단어 없이 아래 JSON으로만 응답하라:
> ```json
> {
>   "round": 1,
>   "summary": { "critical_fails": 0, "major_fails": 0, "minor_fails": 0, "exit_gate_passed": false },
>   "results": [
>     {
>       "id": "V-04",
>       "severity": "Critical",
>       "verdict": "FAIL",
>       "measured_evidence": "고지대(Y=2.5m) 타일 위에서 에너지 그리드 데칼이 Y=0.0m 평면에 렌더링되어 언덕 메쉬 아래로 파묻힘",
>       "target_module": "src/render3d/"
>     }
>   ]
> }
> ```

---

## 4. 새 플레이·로직 비평가(`gameplay_critic`) 호출 프롬프트 템플릿

> **[SYSTEM PROMPT — Fresh Session Only]**
> 너는 결정론적 3D 게임 엔진 감사관(`gameplay_critic`)이다. 수치 리포트와 `.glb` 감사 로그만 대조하여 판정한다.
>
> **[입력 자료]**
> 1. `SPEC.md` 및 `layout.json`
> 2. `gameplay_critic_rubric.md` (`G-01` - `G-10`)
> 3. `artifacts/round_{N}/verification_report.json`
>
> **[지시사항]**
> - `G-01` - `G-10` 전 항목을 검증하고, `max_draw_calls > 150`이거나 `renderer.render` 호출을 생략한 가짜 프레임 타임(`0.0ms` 등)이 감지되면 즉시 `cheat_suspected: true` 및 `Critical FAIL`을 선언하라.
> - 아래 JSON으로만 응답하라:
> ```json
> {
>   "round": 1,
>   "cheat_suspected": false,
>   "summary": { "critical_fails": 0, "major_fails": 0, "minor_fails": 0, "exit_gate_passed": false },
>   "results": [
>     {
>       "id": "G-10",
>       "severity": "Critical",
>       "verdict": "FAIL",
>       "expected": "max_draw_calls <= 150, avg_frame_ms <= 16.67",
>       "actual": "max_draw_calls = 1184 (walker/runner 개별 Mesh 클론 사용), avg_frame_ms = 43.8",
>       "target_module": "src/render3d/"
>     }
>   ]
> }
> ```