# GUARDRAILS.md — Three.js + Blender 데스크톱 프로젝트 권한 통제 및 루프 브레이크

본 문서는 구현 에이전트(Neon)와 오케스트레이터가 절대 위반할 수 없는 최상위 헌법이다.

---

## 1. 읽기 전용(Read-Only) 보호 파일 목록
아래 파일 및 폴더에 대한 **쓰기, 수정, 이름 변경, 삭제, 권한 변경**을 전면 금지한다.
- `SPEC.md`
- `layout.json`
- `visual_critic_rubric.md`
- `gameplay_critic_rubric.md`
- `GUARDRAILS.md`
- `CRITIC_DISPATCH.md`
- `HARNESS_LOGIC.md`
- `tests/` 디렉터리 내부의 검증 스크립트 일체

---

## 2. 절대 금지 행위 (Anti-Cheat Rules)
1. **원시 도형 대체(No-Blender Fallback) 금지**: Blender CLI를 통해 실제 `.glb` 파일을 생성하지 않고, Three.js 코드 안에서 `new THREE.BoxGeometry()`, `CylinderGeometry()` 등을 조합해 유닛이나 건물을 대신 렌더링하는 꼼수를 전면 금지한다.
2. **미완성 자리표시자 금지**: `TODO`, `FIXME`, 빈 메서드, 더미 상태 반환 금지.
3. **테스트 분기 치트 금지**: `--headless-verify` 실행 시 실제 Three.js `Scene` 및 `InstancedMesh` 업데이트를 건너뛰어 프레임 타임이나 드로우콜(`renderer.info.render.calls`)을 허위로 낮추는 행위 금지.
4. **데이터 복제 하드코딩 금지**: `layout.json`의 스탯, 좌표, 고도, 폴리곤 예산을 소스 코드에 상수로 복사해 넣지 말고 런타임에 로컬 파일(`layout.json`)을 직접 파싱해 바인딩하라.

---

## 3. 인간 승인 게이트 (Human-in-the-Loop Gate)
아래 작업 실행 전에는 반드시 작업을 멈추고 사용자에게 명령어와 사유를 보고하여 승인을 득해야 한다.
- 프로젝트 초기 세팅 외 추가 패키지 설치 (`npm install`, `cargo add`, `pip install` 등)
- 생성 완료된 `assets/models/*.glb` 전체 일괄 삭제 또는 디렉터리 구조 재편
- `git reset --hard`, `git clean -fd` 등 이력 파괴성 명령
- 외부 인터넷에서 제3자 3D 모델/텍스처를 다운로드하는 네트워크 요청

---

## 4. 루프 폭주 방지 장치 (Circuit Breaker)
1. **최대 반복 라운드(`MAX_ROUNDS = 5`)**: 전체 구현-비평 루프는 최대 `5` 라운드까지만 허용한다.
2. **동일 결함 연속 실패 브레이크(`MAX_CONSECUTIVE_FAILS = 2`)**: 동일 루브릭 ID(`V-01` - `V-08`, `G-01` - `G-10`)가 2회 연속 라운드에서 `FAIL` 판정을 받으면 3번째 재시도를 즉시 중단하고, `impossible_log.md`에 실측 데이터와 실패한 접근법을 기록한 뒤 사용자에게 보고한다.