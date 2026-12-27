# HARNESS_LOGIC.md — Blender 에셋 감사 및 로컬 데스크톱 GPU 프레임버퍼 검증 하네스 설계

본 프로젝트는 웹 서버나 외부 웹 브라우저를 띄우지 않는다. 모든 에셋 빌드, 고정 시드 장면 캡처, 성능 프로파일링은 로컬 데스크톱 런타임(Electron Main/Renderer IPC)의 CLI 플래그를 통해 자체 완결 실행된다.

---

## 1. 파이프라인 1단계: Blender 헤드리스 `.glb` 생성 및 정적 감사 로직
1. `blender --background --python scripts/generate_assets.py` 명령을 실행하여 `layout.json`에 명시된 30종의 스팀펑크 건물·유닛·폐허·환경 프롭을 절차적 메쉬 모델링 + PBR 머티리얼 베이킹 후 `assets/models/*.glb`로 익스포트한다.
2. 에셋 감사 스크립트(`tests/audit_glb.py` 또는 Node 검증기)가 생성된 30개 `.glb` 바이너리를 직접 열어 다음을 정적 검사한다:
   - 파일 존재 여부 및 `glTF` 매직 바이트 무결성
   - 모든 메쉬 버텍스 월드 변환 기준 최저점 `min.y`가 `0.0 ± 0.02` 이내인지 확인
   - 총 삼각형(Triangle) 개수가 `layout.json`의 `triangle_budgets` 상한 이하인지 확인

---

## 2. 파이프라인 2단계: 데스크톱 앱 고정 시드 5장 프레임버퍼 직접 캡처 (`--capture-scenes`)
데스크톱 앱을 `electron . --capture-scenes --seed=20261221 --out=artifacts/round_{N}` 플래그로 실행하면, 외부 브라우저 없이 `1920 x 1080` 고정 오프스크린(또는 무테두리) 데스크톱 윈도우를 띄워 실제 Three.js WebGL2 렌더링 + HUD 합성 프레임버퍼(`webContents.capturePage()` 또는 `gl.readPixels` + HUD 캔버스 합성)를 아래 5장의 PNG로 직접 디스크에 기록하고 자동 종료한다.

1. **`scene_01_base_energy_3d.png`**: 초기 기지 `(60, 0, 60)` 등각 카메라 뷰 -> 건설 탭(`Q`) 활성화 -> `(60, 0, 68)`에 `tent.glb` 녹색 반투명 고스트 배치 및 3D 지형 위 청록색 에너지 그리드 데칼 표시 상태.
2. **`scene_02_highground_chokepoint_3d.png`**: 동쪽 고지대 언덕(`(67, 2.5, 50)` 및 `(67, 2.5, 62)`)과 경사로(`RAMP`), 바위 절벽(`Y=4.0m`) 사이 초크포인트 뷰 -> 고지대 위에 `ballista_tower.glb` 2기와 `ranger.glb` 4기가 배치되고 아래 통로가 `wall_stone.glb` 이중 성벽으로 봉쇄된 입체 그림자 화면.
3. **`scene_03_wave_infection_3d.png`**: `Wave 3`(`273`기 `InstancedMesh`)가 성벽 앞에서 밀집 교전하며 `flame_tower` 3D 화염 파티클이 분사되는 순간 + 외곽 `cottage` 1채가 `hp 0`에 도달해 `ruin_2x2.glb` 폐허로 변환되고 `runner` 8기가 튀어나오는 프레임.
4. **`scene_04a_tooltip_3d.png`**: 하단 HUD 커맨드 그리드의 `foundry` 아이콘 호버 시 3D 뷰포트 위로 툴팁 레이어가 팝업된 화면.
5. **`scene_04b_techtree_3d.png`**: `T` 키로 `1400 x 720` 테크트리 모달이 3D 월드 위에 오픈된 화면.

---

## 3. 파이프라인 3단계: 로직 전수 검증 및 Three.js GPU 성능 측정 (`--headless-verify`)
데스크톱 앱을 `electron . --headless-verify --seed=20261221 --out=artifacts/round_{N}/verification_report.json`으로 실행하면 다음 순서로 측정 후 JSON 파일을 로컬 디스크에 직접 쓰고 종료한다 (치트 방지를 위해 Three.js 렌더 루프도 실제 구동 상태로 측정).

1. `G-01` Blender `.glb` 30종 감사 결과를 병합한다.
2. 결정론적 고정 스텝(`dt = 1/60s`) 시뮬레이터를 통해 `G-02`(일시정지 피킹 예약)부터 `G-09`(테크트리 잠금 및 4단계 웨이브 스폰 수)까지 시나리오를 순차 실행하고 전후 상태 덤프를 기록한다.
3. **`G-07` 3D 고지대 정밀 검증**: 고지대(`Y=2.5m`) `ballista_tower`가 거리 `10.0` 평지 적을 타격하는지 여부, `RAMP` 위 건설 거부 여부, 지상 감염자의 절벽 단차 직접 월담 횟수(`0`회 필수)를 기록한다.
4. **`G-10` 대규모 3D 군집 렌더링 벤치마크**:
   - `1,140`기 감염자 + 타워 `20`개 + 아군 `40`기 활성 상태에서 실제 `renderer.render(scene, camera)`를 포함한 메인 루프를 연속 `600` 프레임 구동한다.
   - 매 프레임의 `frame_time_ms`와 Three.js `renderer.info.render.calls`(드로우콜 수), `renderer.info.render.triangles`(렌더링 삼각형 수)를 수집하여 `avg_frame_ms`, `p99_frame_ms`, `max_draw_calls`, `spikes_over_100ms`를 `verification_report.json`에 저장한다.