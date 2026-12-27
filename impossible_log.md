# impossible_log.md — 연속 실패 및 한계 병목 이관 기록부

본 파일은 `GUARDRAILS.md` 제4조에 따라 ① **동일 루브릭 항목 2회 연속 FAIL 시**, 또는 ② **`MAX_ROUNDS (5회)` 도달 시** 루프를 즉시 멈추고 상위 모델이나 인간 아키텍트에게 원인과 실측 데이터를 이관하는 문서다.

---

## 작성 규칙
1. 정확한 파일 경로(`scripts/blender/...`, `src/render3d/...`), 함수명, 실측 수치(`max_draw_calls`, `avg_frame_ms`, `.glb` 바운딩 박스 오차, 상태 덤프 Diff)만 기록한다.
2. 이미 시도해 실패한 접근법(`Attempt 1`, `Attempt 2`)을 명시하여 동일 실패 반복을 차단한다.

---

## 미해결 항목 기록 템플릿

### [BLOCKER-01] (작성 예시 — 실제 발생 시 아래에 추가)
- **발생 시점**: `Round {N}` (`YYYY-MM-DD HH:MM`)
- **중단 트리거**: `동일 항목 2회 연속 FAIL` | `MAX_ROUNDS(5) 초과`
- **실패 루브릭 ID 및 심각도**: `예: G-10 (Critical)`
- **담당 모듈 및 파일 경로**: `예: src/render3d/instancedPool.ts (updateInfectedMatrices)`
- **기대 기준 (Expected)**: `1,140`기 교전 시 `max_draw_calls <= 150`, `avg_frame_ms <= 16.67ms`
- **실측 결과 (Actual Measured)**:
  - `Round 2`: `max_draw_calls = 92`, `avg_frame_ms = 26.4ms` (그림자 패스 병목)
  - `Round 3`: `max_draw_calls = 88`, `avg_frame_ms = 21.9ms`
- **시도한 접근법 및 실패 원인 분석**:
  1. `Attempt 1`: 감염자 4종을 `THREE.InstancedMesh`로 전환하여 드로우콜은 `92`로 통과했으나 `1,140`기 전원에 `castShadow = true` 및 `2048` 섀도우맵 갱신이 걸려 GPU 버텍스 패스 지연 발생.
  2. `Attempt 2`: 화면 뷰포트 절두체 밖 인스턴스의 매트릭스 갱신을 스킵했으나 최종 웨이브 본부 밀집 시 전원이 절두체 안에 들어와 프레임 타임 `21.9ms` 정체.
- **상위 모델 / 인간 아키텍트 이관 제안**:
  - `walker`/`runner` 소형 감염자는 지면 원형 블롭 그림자(`InstancedMesh` 데칼 1드로우콜)로 대체하고 건물·고지대·`chubby`·`pyro_mech`에만 실시간 `DirectionalLight` 그림자를 활성화하도록 렌더링 정책 조정 제안.

---

## 현재 누적 Blocker 목록
*(초기 상태: 등록된 Blocker 없음)*