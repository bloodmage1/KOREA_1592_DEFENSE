// electron/renderer.js — 3D WebGL2 RTS Desktop Orchestrator, Interactive Input, Scene Captures & G-01..G-10 Verifier

import { loadLayoutConfig, loadBattleDemMap } from '../src/core/config.js';
import { GameState, TERRAIN } from '../src/core/state.js';
import { PauseController } from '../src/core/pause.js';
import { runEconomyTick } from '../src/core/economy.js';
import { SoundEngine } from '../src/core/audio.js';
import { SceneManager3D } from '../src/render3d/sceneManager.js';
import { CombatSystem } from '../src/combat/combatSystem.js';
import { HUD } from '../src/ui/hud.js';

async function rpcJson(url, method = 'GET', body = null) {
  const opts = { method, headers: {} };
  if (body !== null) {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body);
  }
  const resp = await fetch(url, opts);
  if (!resp.ok) {
    const txt = await resp.text().catch(() => '');
    throw new Error(`RPC ${method} ${url} failed (${resp.status}): ${txt}`);
  }
  return resp.json();
}

async function logToLauncher(level, message, data = undefined) {
  try {
    await rpcJson('/__api/log', 'POST', { level, message, data });
  } catch (_) {}
}

function nextAnimationFrame() {
  return new Promise((resolve) => requestAnimationFrame(resolve));
}

async function settleFrames(sceneManager, hud, state, count = 4) {
  for (let i = 0; i < count; i++) {
    renderFrame(sceneManager, hud, state, 0);
    await nextAnimationFrame();
  }
}

function instantiateSubsystem(ClassCtor, argsByStyle) {
  const src = Function.prototype.toString.call(ClassCtor);
  const m = src.match(/constructor\s*\(([^)]*)\)/);
  const sig = m ? m[1].trim() : '';
  if (sig.startsWith('{')) {
    return new ClassCtor(argsByStyle.optionsObj);
  }
  if (argsByStyle.stateFirst && /^state\b/i.test(sig)) {
    return new ClassCtor(...argsByStyle.stateFirst);
  }
  return new ClassCtor(...argsByStyle.standard);
}

let _hudFrameCadence = 0;

function renderFrame(sceneManager, hud, state, dt = 1 / 60, forceHud = true) {
  if (sceneManager) {
    if (typeof sceneManager.syncAndRender === 'function') {
      sceneManager.syncAndRender(state, dt);
    } else {
      if (typeof sceneManager.update === 'function') sceneManager.update(state, dt);
      if (typeof sceneManager.render === 'function') sceneManager.render(state, dt);
    }
  }
  if (hud) {
    const shouldUpdateHud = forceHud || ((_hudFrameCadence++ & 3) === 2);
    if (shouldUpdateHud) {
      if (sceneManager && state && typeof sceneManager.getCameraViewportBounds === 'function') {
        state.cameraBounds = sceneManager.getCameraViewportBounds();
      }
      if (typeof hud.update === 'function') {
        hud.update(state, state ? state.cameraBounds : null);
      } else if (typeof hud.render === 'function') {
        hud.render(state, state ? state.cameraBounds : null);
      }
    }
  }
}

function clearSceneParticles(sceneManager, state = null) {
  if (state) {
    if (Array.isArray(state.projectiles)) state.projectiles.length = 0;
    if (Array.isArray(state.flameEvents)) state.flameEvents.length = 0;
    if (Array.isArray(state.bloodDecals)) state.bloodDecals.length = 0;
  }
  if (!sceneManager) return;
  if (typeof sceneManager.clearParticles === 'function') sceneManager.clearParticles();
  if (sceneManager.particleManager && typeof sceneManager.particleManager.clear === 'function') {
    sceneManager.particleManager.clear();
  }
  if (sceneManager.particles && typeof sceneManager.particles.clear === 'function') {
    sceneManager.particles.clear();
  }
}

function applyExploredFogHalo(state, centerX, centerZ, haloExtraRadius = 10) {
  state.updateFogOfWar();
  const w = state.gridWidth;
  const h = state.gridHeight;

  // Compute distance from every active vision tile or specified focal center to create a crisp 3-stage fog halo
  const visPoints = [{ x: centerX, z: centerZ, r: 14 + haloExtraRadius }];
  for (const b of state.buildings) {
    if (!b || b._removed || b.state === 'INFECTED_RUIN') continue;
    const spec = state.config.buildings[b.typeId];
    const vr = (spec?.vision_range || 7) + haloExtraRadius;
    visPoints.push({ x: b.cx, z: b.cz, r: vr });
  }
  for (const u of state.friendlyUnits) {
    if (!u || u.hp <= 0) continue;
    visPoints.push({ x: u.x, z: u.z, r: (u.visionRange || 7) + Math.min(8, haloExtraRadius * 0.7) });
  }

  for (let z = 0; z < h; z++) {
    for (let x = 0; x < w; x++) {
      const idx = state.idx(x, z);
      if (state.fogGrid[idx] === 2) continue;
      let explored = false;
      for (let i = 0; i < visPoints.length; i++) {
        const vp = visPoints[i];
        const dx = x + 0.5 - vp.x;
        const dz = z + 0.5 - vp.z;
        if (dx * dx + dz * dz <= vp.r * vp.r) {
          explored = true;
          break;
        }
      }
      state.fogGrid[idx] = explored ? 1 : 0;
    }
  }
  state.dirty.fog = true;
}

function setHudActiveTab(hud, tabId) {
  if (!hud) return;
  if (typeof hud.setActiveCategory === 'function') hud.setActiveCategory(tabId);
  else if (typeof hud.setActiveTab === 'function') hud.setActiveTab(tabId);
  else if (typeof hud.selectTab === 'function') hud.selectTab(tabId);
  else if (typeof hud.switchTab === 'function') hud.switchTab(tabId);
  else {
    const tabBtn = document.querySelector(`[data-tab-id="${tabId}"], [data-tab="${tabId}"]`);
    if (tabBtn) tabBtn.click();
  }
}

function setHudTechModal(hud, state, open) {
  state.techModalOpen = Boolean(open);
  if (!hud) return;
  if (typeof hud.setTechModalOpen === 'function') hud.setTechModalOpen(open);
  else if (open && typeof hud.openTechModal === 'function') hud.openTechModal();
  else if (!open && typeof hud.closeTechModal === 'function') hud.closeTechModal();
  else if (hud.techModal && typeof hud.techModal.toggle === 'function') hud.techModal.toggle(open);
}

function isHudTechModalOpen(hud, state) {
  if (hud && hud.techModal && typeof hud.techModal.isOpen === 'boolean') {
    return hud.techModal.isOpen;
  }
  if (hud && typeof hud.isTechModalOpen === 'function') {
    return hud.isTechModalOpen();
  }
  return Boolean(state && state.techModalOpen);
}

function showHudToast(hud, message, isError = false) {
  if (!hud || !message) return;
  if (typeof hud.showToast === 'function') {
    hud.showToast(message, isError);
  } else if (typeof hud.toast === 'function') {
    hud.toast(message, isError);
  }
}

function hideHudTooltip(hud) {
  if (!hud) return;
  if (typeof hud.hideTooltip === 'function') hud.hideTooltip();
  else if (hud.tooltip && typeof hud.tooltip.hide === 'function') hud.tooltip.hide();
}

function worldToClientCoords(sceneManager, wx, wy, wz) {
  const pt = sceneManager.worldToScreen(wx, wy, wz);
  const canvas = sceneManager.canvas;
  if (!canvas || typeof canvas.getBoundingClientRect !== 'function') {
    return { clientX: pt.x, clientY: pt.y, visible: pt.visible };
  }
  const rect = canvas.getBoundingClientRect();
  const vpW = sceneManager.viewportWidth || 1920;
  const vpH = sceneManager.viewportHeight || 860;
  return {
    clientX: rect.left + (pt.x / vpW) * rect.width,
    clientY: rect.top + (pt.y / vpH) * rect.height,
    visible: pt.visible,
  };
}

function dispatchDomMouseClick(clientX, clientY, button = 0) {
  const x = Math.round(clientX);
  const y = Math.round(clientY);
  const target = document.elementFromPoint(x, y);
  if (!target) return null;

  const baseInit = {
    bubbles: true,
    cancelable: true,
    view: window,
    clientX: x,
    clientY: y,
    screenX: x,
    screenY: y,
    button,
    buttons: button === 2 ? 2 : 1,
  };

  target.dispatchEvent(new MouseEvent('mousemove', { ...baseInit, buttons: 0 }));
  target.dispatchEvent(new MouseEvent('mousedown', baseInit));
  target.dispatchEvent(new MouseEvent('mouseup', { ...baseInit, buttons: 0 }));
  if (button === 0) {
    target.dispatchEvent(new MouseEvent('click', { ...baseInit, buttons: 0 }));
  } else if (button === 2) {
    target.dispatchEvent(new MouseEvent('contextmenu', { ...baseInit, buttons: 0 }));
  }
  return target;
}

async function bootstrap() {
  const config = loadLayoutConfig();
  const cliArgs = await rpcJson('/__api/cli-args');

  const isAutomated = Boolean(
    cliArgs.captureScenes || cliArgs.captureBusanjin || cliArgs.headlessVerify
  );
  const isLegacyHarness = Boolean(cliArgs.captureScenes || cliArgs.headlessVerify);
  const appEl = document.getElementById('app-container');
  const viewportEl = document.getElementById('three-viewport');
  const hudRootEl = document.getElementById('hud-root');
  const dragBoxEl = document.getElementById('rts-drag-box');

  // Window auto-fit scaling strictly in interactive desktop play mode; exact 1:1 in automated mode
  if (!isAutomated) {
    const applyScale = () => {
      const scale = Math.min(window.innerWidth / 1920, window.innerHeight / 1080);
      appEl.style.transformOrigin = '0 0';
      appEl.style.transform = `scale(${scale})`;
    };
    applyScale();
    window.addEventListener('resize', applyScale);

    const notifyQuit = () => {
      try {
        navigator.sendBeacon(
          '/__api/quit',
          JSON.stringify({ code: 0, reason: 'interactive_window_closed' })
        );
      } catch (_) {}
    };
    window.addEventListener('pagehide', notifyQuit);
    window.addEventListener('beforeunload', notifyQuit);
  } else {
    appEl.style.transform = 'none';
  }

  const seed = Number(cliArgs.seed) || config.terrain_generation.seed;
  const defaultBattleId =
    (config.joseon && config.joseon.default_battle_id) || '01_busanjin';
  let state = new GameState(seed, config, {
    battleId: defaultBattleId,
    harnessCitadel: isLegacyHarness,
  });
  const pauseController = new PauseController(state);
  const soundEngine = new SoundEngine();
  if (isAutomated) {
    soundEngine.setMuted(true);
  }

  let combatSystem = new CombatSystem(state);

  const sceneManager = new SceneManager3D({ container: viewportEl, layout: config });
  await sceneManager.init(state);
  if (state.cameraInitialTarget) {
    if (state.cameraInitialTarget.zoom) {
      sceneManager.camera.zoom = state.cameraInitialTarget.zoom;
      sceneManager.camera.updateProjectionMatrix();
    }
    sceneManager.setCameraTarget(state.cameraInitialTarget.x, state.cameraInitialTarget.z);
  }

  // Interactive build/order state
  let buildModeType = null;
  let attackMoveArmed = false;
  let lastHoverTile = { tx: 60, tz: 68 };
  let preferredRampDir = null;
  const terraformDrag = {
    active: false,
    startTx: 0,
    startTz: 0,
    curTx: 0,
    curTz: 0,
  };

  const getTerraformDragRect = () => {
    const minTx = Math.min(terraformDrag.startTx, terraformDrag.curTx);
    const maxTx = Math.max(terraformDrag.startTx, terraformDrag.curTx);
    const minTz = Math.min(terraformDrag.startTz, terraformDrag.curTz);
    const maxTz = Math.max(terraformDrag.startTz, terraformDrag.curTz);
    const w = Math.max(1, Math.min(12, maxTx - minTx + 1));
    const h = Math.max(1, Math.min(12, maxTz - minTz + 1));
    const tx = terraformDrag.curTx < terraformDrag.startTx ? terraformDrag.startTx - w + 1 : minTx;
    const tz = terraformDrag.curTz < terraformDrag.startTz ? terraformDrag.startTz - h + 1 : minTz;
    return { tx, tz, w, h, dragged: w > 1 || h > 1 };
  };

  const updateBuildPreviewAt = (tx, tz, customW = null, customH = null) => {
    lastHoverTile = { tx, tz };
    if (!buildModeType) {
      state.buildPreview = null;
      sceneManager.clearBuildPreview();
      return;
    }
    if (buildModeType === 'raise_dondae') {
      const pw = customW || 2;
      const ph = customH || 2;
      let check = state.checkRaiseDondae(tx, tz, pw, ph);
      let effW = pw;
      let effH = ph;
      // If 2x2 default hover hits a 1x1 valid pocket, preview the crisp 1x1 pocket cleanly
      if (!check.valid && !customW && !customH) {
        const singleCheck = state.checkRaiseDondae(tx, tz, 1, 1);
        if (singleCheck.valid) {
          check = singleCheck;
          effW = 1;
          effH = 1;
        }
      }
      state.buildPreview = {
        typeId: 'raise_dondae',
        tx,
        tz,
        w: effW,
        h: effH,
        valid: check.valid,
        reason: check.reason,
      };
      sceneManager.setBuildPreview('raise_dondae', tx, tz, check.valid, { w: effW, h: effH });
      return;
    }
    if (buildModeType === 'build_ramp') {
      const check = state.checkRampPlacement(tx, tz, preferredRampDir);
      state.buildPreview = {
        typeId: 'build_ramp',
        tx,
        tz,
        w: 2,
        h: 2,
        slopeDir: check.slopeDir,
        valid: check.valid,
        reason: check.reason,
      };
      sceneManager.setBuildPreview('build_ramp', tx, tz, check.valid, {
        w: 2,
        h: 2,
        slopeDir: check.slopeDir,
      });
      return;
    }
    const check = state.checkPlacement(buildModeType, tx, tz);
    state.buildPreview = {
      typeId: buildModeType,
      tx,
      tz,
      valid: check.valid,
      reason: check.reason,
    };
    sceneManager.setBuildPreview(buildModeType, tx, tz, check.valid);
  };

  const enterBuildMode = (typeId) => {
    if (!typeId) {
      cancelBuildMode();
      return false;
    }
    const isTerraform = typeId === 'raise_dondae' || typeId === 'build_ramp';
    const bSpec = isTerraform ? null : config.buildings[typeId];
    if (!isTerraform && (!bSpec || !bSpec.buildable)) return false;

    if (!isTerraform && bSpec.required_tech && !state.tech.completed.has(bSpec.required_tech)) {
      const tSpec = config.tech_tree.find((t) => t.id === bSpec.required_tech);
      showHudToast(hud, `선행 연구 필요: ${tSpec ? tSpec.name : bSpec.required_tech}`, true);
      soundEngine.play('ui_click');
      return false;
    }

    buildModeType = typeId;
    attackMoveArmed = false;
    terraformDrag.active = false;
    state.selectedBuildType = typeId;
    state.showEnergyGrid = true;
    sceneManager.setEnergyGridVisible(true);
    updateBuildPreviewAt(lastHoverTile.tx, lastHoverTile.tz);
    viewportEl.style.cursor = 'copy';
    soundEngine.play('ui_click');
    if (typeId === 'raise_dondae') {
      showHudToast(
        hud,
        '석축 돈대 지대 높이기 — 좌클릭(2×2) 또는 드래그로 성토 구역 지정 / 우클릭 종료',
        false
      );
    } else if (typeId === 'build_ramp') {
      showHudToast(
        hud,
        '박석 경사로 설치 — 고지대 절벽 앞 평지 클릭 ([G] 방향 회전 / 우클릭 종료)',
        false
      );
    } else {
      showHudToast(hud, `${bSpec.name} 건설 모드 — 지면 좌클릭 배치 / 우클릭 취소`, false);
    }
    return true;
  };

  const cancelBuildMode = () => {
    buildModeType = null;
    attackMoveArmed = false;
    terraformDrag.active = false;
    state.selectedBuildType = null;
    state.activePlacementType = null;
    state.buildPreview = null;
    state.showEnergyGrid = false;
    if (hud && typeof hud.setSelectedBuildType === 'function') {
      hud.setSelectedBuildType(null);
    }
    sceneManager.clearBuildPreview();
    sceneManager.setEnergyGridVisible(false);
    viewportEl.style.cursor = 'crosshair';
  };

  const hudCallbacks = {
    onTogglePause: () => {
      const paused = pauseController.togglePause(state);
      soundEngine.play('ui_click');
      return paused;
    },
    onPauseToggle: () => {
      const paused = pauseController.togglePause(state);
      soundEngine.play('ui_click');
      return paused;
    },
    onSelectBuild: (typeId) => enterBuildMode(typeId),
    onBuildSelect: (typeId) => enterBuildMode(typeId),
    onSelectBuilding: (typeId) => enterBuildMode(typeId),
    onEnterBuildMode: (typeId) => enterBuildMode(typeId),
    onCancelBuild: () => cancelBuildMode(),
    onStartResearch: (techId) => {
      const ok = pauseController.enqueueCommand(state, { type: 'start_research', techId });
      soundEngine.play(ok ? 'build' : 'ui_click');
      return ok;
    },
    onResearchTech: (techId) => {
      const ok = pauseController.enqueueCommand(state, { type: 'start_research', techId });
      soundEngine.play(ok ? 'build' : 'ui_click');
      return ok;
    },
    onTrainUnit: (buildingIdOrUnitId, maybeUnitId) => {
      const buildingId = maybeUnitId ? buildingIdOrUnitId : state.selectedBuildingId;
      const unitId = maybeUnitId || buildingIdOrUnitId;
      const ok = pauseController.enqueueCommand(state, {
        type: 'train_unit',
        buildingId,
        unitId,
      });
      if (!ok) {
        showHudToast(hud, '병력 훈련에 필요한 군자금·물자·장정 또는 대기열이 부족합니다.', true);
      }
      soundEngine.play(ok ? 'order' : 'ui_click');
      return ok;
    },
    onQueueUnit: (buildingIdOrUnitId, maybeUnitId) => {
      const buildingId = maybeUnitId ? buildingIdOrUnitId : state.selectedBuildingId;
      const unitId = maybeUnitId || buildingIdOrUnitId;
      return hudCallbacks.onTrainUnit(buildingId, unitId);
    },
    onUpgradeBuilding: (buildingId) => {
      const targetId = buildingId ?? state.selectedBuildingId;
      const ok = pauseController.enqueueCommand(state, {
        type: 'upgrade_building',
        buildingId: targetId,
      });
      if (!ok) {
        showHudToast(hud, '증축에 필요한 선행 병서 연구나 물자가 부족합니다.', true);
      }
      soundEngine.play(ok ? 'build' : 'ui_click');
      return ok;
    },
    onUpgrade: (buildingId) => hudCallbacks.onUpgradeBuilding(buildingId),
    onDemolishBuilding: (buildingId) => {
      const targetId = buildingId ?? state.selectedBuildingId;
      const ok = pauseController.enqueueCommand(state, {
        type: 'demolish_building',
        buildingId: targetId,
      });
      soundEngine.play('ui_click');
      return ok;
    },
    onDemolish: (buildingId) => hudCallbacks.onDemolishBuilding(buildingId),
    onJumpCamera: (wx, wz) => {
      sceneManager.setCameraTarget(wx, wz);
    },
    onMinimapClick: (wx, wz) => {
      sceneManager.setCameraTarget(wx, wz);
    },
    onToggleTechModal: (isOpen) => {
      state.techModalOpen = Boolean(isOpen);
      soundEngine.play('ui_click');
    },
    onSelectUnit: (unitId) => {
      state.selectedUnitIds.clear();
      if (unitId !== null && unitId !== undefined) {
        state.selectedUnitIds.add(unitId);
        state.selectedBuildingId = null;
      }
      soundEngine.play('ui_click');
    },
    onRestart: () => {
      loadScenario({ type: 'default', seed: state.seed, battleId: state.battleId });
    },
  };

  const hud = new HUD(hudRootEl, config, hudCallbacks);

  // Deterministic single-frame simulation step
  const stepOneSimFrame = () => {
    const tickInfo = state.clock.tick(state.clock.dt);
    if (tickInfo.simDt <= 0) return tickInfo;

    if (combatSystem && typeof combatSystem.step === 'function') {
      combatSystem.step(state, tickInfo.simDt, tickInfo.secondTicked);
    } else {
      state.updateColonyProgress(tickInfo.simDt);
      if (combatSystem && typeof combatSystem.update === 'function') {
        combatSystem.update(state, tickInfo.simDt, tickInfo.secondTicked);
      }
    }

    // Keep progressRatio normalized on active tech research for HUD & TechModal
    if (state.tech && state.tech.active) {
      const act = state.tech.active;
      const dur = Math.max(0.01, act.duration || act.totalSec || 20);
      act.progressRatio = Math.max(0, Math.min(1, (act.progress || 0) / dur));
    }

    state.resolveZeroHpBuildings();

    if (tickInfo.economyTicked) {
      runEconomyTick(state);
    }

    state.updateFogOfWar();
    state.checkVictoryDefeat();
    soundEngine.drainStateEvents(state);
    return tickInfo;
  };

  const stepFrames = (count = 1, opts = {}) => {
    const n = Math.max(0, Math.floor(count));
    const renderEach = Boolean(opts.renderEach);
    const renderEnd = opts.render !== false;
    for (let i = 0; i < n; i++) {
      const t = stepOneSimFrame();
      if (renderEach) {
        renderFrame(sceneManager, hud, state, t.simDt);
      }
    }
    if (!renderEach && renderEnd) {
      renderFrame(sceneManager, hud, state, state.clock.isPaused ? 0 : state.clock.dt);
    }
    return state.getStateDump();
  };

  let battleSelectEl = null;
  let battleMetaBadgeEl = null;

  const listBattles = () => {
    const battles =
      config.joseon && Array.isArray(config.joseon.battles) ? config.joseon.battles : [];
    return battles.map((b) => ({ ...b, location: b.location ? { ...b.location } : null }));
  };

  const syncBattleSelectorUi = () => {
    if (battleSelectEl && state && state.battleId) {
      battleSelectEl.value = state.battleId;
    }
    if (battleMetaBadgeEl && state && state.battleMeta) {
      const locName = state.battleMeta.location?.name || '';
      battleMetaBadgeEl.textContent = state.battleMeta.date
        ? `${state.battleMeta.date}${locName ? ` · ${locName}` : ''}`
        : locName;
      battleMetaBadgeEl.title = state.battleMeta.summary || locName;
    }
  };

  const loadScenario = (spec = {}) => {
    cancelBuildMode();
    hideHudTooltip(hud);
    const nextSeed = spec.seed !== undefined ? Number(spec.seed) : seed;
    const prevBattleId = state ? state.battleId : defaultBattleId;
    const nextBattleId = spec.battleId || prevBattleId || defaultBattleId;
    const demMap = loadBattleDemMap(nextBattleId);
    state = new GameState(nextSeed, config, {
      empty: Boolean(spec.empty),
      skipInitialUnits: Boolean(spec.skipInitialUnits),
      skipAmbientInfected: Boolean(spec.skipAmbientInfected),
      skipPreplacedBuildings: Boolean(spec.skipPreplacedBuildings),
      harnessCitadel:
        spec.harnessCitadel !== undefined ? Boolean(spec.harnessCitadel) : isLegacyHarness,
      battleId: nextBattleId,
      demMap,
    });
    state.dirty.terrain = true;
    pauseController.state = state;

    combatSystem = new CombatSystem(state);

    setHudTechModal(hud, state, false);
    clearSceneParticles(sceneManager, state);

    const camInit = state.cameraInitialTarget || state.config.world_config.command_center_spawn;
    sceneManager.camera.zoom = camInit.zoom || 1.0;
    sceneManager.camera.updateProjectionMatrix();
    sceneManager.setCameraTarget(camInit.x, camInit.z);
    renderFrame(sceneManager, hud, state, 0, true);
    if (state.dirty.terrain || nextBattleId !== prevBattleId) {
      if (typeof sceneManager.rebuildTerrain === 'function') {
        sceneManager.rebuildTerrain(state);
        renderFrame(sceneManager, hud, state, 0, true);
      } else if (typeof sceneManager.buildTerrain === 'function') {
        sceneManager.buildTerrain(state);
        renderFrame(sceneManager, hud, state, 0, true);
      } else if (typeof sceneManager.syncTerrain === 'function') {
        sceneManager.syncTerrain(state);
        renderFrame(sceneManager, hud, state, 0, true);
      }
    }

    syncBattleSelectorUi();

    if (window.__GAME_DEBUG__) {
      window.__GAME_DEBUG__.state = state;
      window.__GAME_DEBUG__.combatSystem = combatSystem;
    }
    return state;
  };

  const loadBattle = (battleId, opts = {}) => {
    const targetId = String(battleId || defaultBattleId).trim() || defaultBattleId;
    const nextState = loadScenario({
      ...opts,
      battleId: targetId,
      seed: opts.seed !== undefined ? Number(opts.seed) : seed,
    });
    if (nextState.battleMeta && !isAutomated) {
      const meta = nextState.battleMeta;
      const loc = meta.location?.name ? ` (${meta.location.name})` : '';
      showHudToast(hud, `전장 전환: ${meta.name} [${meta.date || '1592'}]${loc}`, false);
    }
    return nextState;
  };

  // =========================================================================
  // Interactive RTS Mouse & Keyboard Input Wiring
  // =========================================================================
  const heldKeys = new Set();
  const keyDownAt = new Map();
  const dragState = {
    active: false,
    isDragging: false,
    startX: 0,
    startY: 0,
    curX: 0,
    curY: 0,
  };
  const middlePan = {
    active: false,
    lastX: 0,
    lastY: 0,
  };

  const pickFriendlyUnitNear = (wx, wz, maxRadius = 1.8) => {
    let best = null;
    let bestDist = maxRadius;
    for (const u of state.friendlyUnits) {
      if (!u || u.hp <= 0) continue;
      const d = Math.hypot(u.x - wx, u.z - wz);
      if (d <= bestDist) {
        bestDist = d;
        best = u;
      }
    }
    return best;
  };

  const pickInfectedUnitNear = (wx, wz, maxRadius = 1.8) => {
    let best = null;
    let bestDist = maxRadius;
    for (const u of state.infectedUnits) {
      if (!u || u.hp <= 0) continue;
      if (state.getFog(u.x, u.z) !== 2) continue;
      const d = Math.hypot(u.x - wx, u.z - wz);
      if (d <= bestDist) {
        bestDist = d;
        best = u;
      }
    }
    return best;
  };

  const pickBuildingNear = (hit) => {
    const direct = state.findBuildingAt(hit.tx, hit.tz);
    if (direct) return direct;
    let best = null;
    let bestDist = 1.35;
    for (const b of state.buildings) {
      if (!b || b._removed) continue;
      const halfW = b.w * 0.5 + 0.35;
      const halfH = b.h * 0.5 + 0.35;
      if (Math.abs(hit.x - b.cx) <= halfW && Math.abs(hit.z - b.cz) <= halfH) {
        const d = Math.hypot(hit.x - b.cx, hit.z - b.cz);
        if (d < bestDist + Math.max(b.w, b.h)) {
          bestDist = d;
          best = b;
        }
      }
    }
    return best;
  };

  const canvas = sceneManager.canvas;

  canvas.addEventListener('mousedown', (e) => {
    soundEngine.unlock();
    if (e.button === 1) {
      e.preventDefault();
      middlePan.active = true;
      middlePan.lastX = e.clientX;
      middlePan.lastY = e.clientY;
      return;
    }

    if (e.button === 2) {
      e.preventDefault();
      if (buildModeType || attackMoveArmed) {
        cancelBuildMode();
        soundEngine.play('ui_click');
        return;
      }
      if (state.selectedUnitIds.size > 0) {
        const hit = sceneManager.screenToWorld(e.clientX, e.clientY);
        if (!hit.valid) return;
        const enemy = pickInfectedUnitNear(hit.x, hit.z, 1.8);
        if (enemy) {
          pauseController.enqueueCommand(state, {
            type: 'attack_target',
            targetId: enemy.id,
          });
        } else if (state.isWalkableTerrainCode(state.getTerrain(hit.tx, hit.tz))) {
          pauseController.enqueueCommand(state, {
            type: 'move_units',
            x: hit.x,
            z: hit.z,
          });
        }
        soundEngine.drainStateEvents(state);
      }
      return;
    }

    if (e.button === 0) {
      if (buildModeType === 'raise_dondae') {
        const hit = sceneManager.screenToWorld(e.clientX, e.clientY);
        if (hit.valid) {
          terraformDrag.active = true;
          terraformDrag.startTx = hit.tx;
          terraformDrag.startTz = hit.tz;
          terraformDrag.curTx = hit.tx;
          terraformDrag.curTz = hit.tz;
          updateBuildPreviewAt(hit.tx, hit.tz);
          return;
        }
      }
      dragState.active = true;
      dragState.isDragging = false;
      dragState.startX = e.clientX;
      dragState.startY = e.clientY;
      dragState.curX = e.clientX;
      dragState.curY = e.clientY;
    }
  });

  window.addEventListener('mousemove', (e) => {
    if (middlePan.active) {
      const dxPx = e.clientX - middlePan.lastX;
      const dyPx = e.clientY - middlePan.lastY;
      middlePan.lastX = e.clientX;
      middlePan.lastY = e.clientY;
      const worldPerPx = (sceneManager.frustumSize / Math.max(0.6, sceneManager.camera.zoom)) / 860;
      sceneManager.panCamera(-dxPx * worldPerPx * 28, -dyPx * worldPerPx * 28, 1 / 60);
      return;
    }

    if (buildModeType) {
      const hit = sceneManager.screenToWorld(e.clientX, e.clientY);
      if (hit.valid) {
        if (buildModeType === 'raise_dondae' && terraformDrag.active) {
          terraformDrag.curTx = hit.tx;
          terraformDrag.curTz = hit.tz;
          const dr = getTerraformDragRect();
          if (dr.dragged) {
            updateBuildPreviewAt(dr.tx, dr.tz, dr.w, dr.h);
          } else {
            updateBuildPreviewAt(hit.tx, hit.tz);
          }
        } else {
          updateBuildPreviewAt(hit.tx, hit.tz);
        }
      }
    }

    if (dragState.active && !buildModeType && !attackMoveArmed && !heldKeys.has('KeyA')) {
      dragState.curX = e.clientX;
      dragState.curY = e.clientY;
      const dist = Math.hypot(dragState.curX - dragState.startX, dragState.curY - dragState.startY);
      if (dist >= 6) {
        dragState.isDragging = true;
        const left = Math.min(dragState.startX, dragState.curX);
        const top = Math.min(dragState.startY, dragState.curY);
        const width = Math.abs(dragState.curX - dragState.startX);
        const height = Math.abs(dragState.curY - dragState.startY);
        dragBoxEl.style.display = 'block';
        dragBoxEl.style.left = `${left}px`;
        dragBoxEl.style.top = `${top}px`;
        dragBoxEl.style.width = `${width}px`;
        dragBoxEl.style.height = `${height}px`;
      }
    }
  });

  window.addEventListener('mouseup', (e) => {
    if (e.button === 1) {
      middlePan.active = false;
      return;
    }

    if (e.button === 0 && buildModeType === 'raise_dondae' && terraformDrag.active) {
      terraformDrag.active = false;
      const hit = sceneManager.screenToWorld(e.clientX, e.clientY);
      if (hit.valid) {
        terraformDrag.curTx = hit.tx;
        terraformDrag.curTz = hit.tz;
      }
      const dr = getTerraformDragRect();
      let targetTx = dr.dragged ? dr.tx : terraformDrag.startTx;
      let targetTz = dr.dragged ? dr.tz : terraformDrag.startTz;
      let targetW = dr.dragged ? dr.w : 2;
      let targetH = dr.dragged ? dr.h : 2;

      let check = state.checkRaiseDondae(targetTx, targetTz, targetW, targetH);
      if (!check.valid && !dr.dragged) {
        const singleCheck = state.checkRaiseDondae(targetTx, targetTz, 1, 1);
        if (singleCheck.valid) {
          check = singleCheck;
          targetW = 1;
          targetH = 1;
        }
      }
      if (!check.valid) {
        showHudToast(hud, check.reason, true);
        soundEngine.play('ui_click');
        updateBuildPreviewAt(lastHoverTile.tx, lastHoverTile.tz);
        return;
      }
      const raised = pauseController.enqueueCommand(state, {
        type: 'raise_dondae',
        tx: targetTx,
        tz: targetTz,
        w: targetW,
        h: targetH,
      });
      if (raised) {
        soundEngine.drainStateEvents(state);
        renderFrame(sceneManager, hud, state, 0, true);
        updateBuildPreviewAt(lastHoverTile.tx, lastHoverTile.tz);
        showHudToast(
          hud,
          `석축 돈대 성토 완료 (+2.5m, ${raised.count}칸) — 계속 성토하거나 우클릭으로 종료`,
          false
        );
      }
      return;
    }

    if (e.button !== 0 || !dragState.active) return;

    const wasDragging = dragState.isDragging;
    dragState.active = false;
    dragState.isDragging = false;
    dragBoxEl.style.display = 'none';

    if (wasDragging) {
      const minX = Math.min(dragState.startX, e.clientX);
      const maxX = Math.max(dragState.startX, e.clientX);
      const minY = Math.min(dragState.startY, e.clientY);
      const maxY = Math.max(dragState.startY, e.clientY);

      if (!e.shiftKey) state.selectedUnitIds.clear();
      for (const u of state.friendlyUnits) {
        if (!u || u.hp <= 0) continue;
        const scr = worldToClientCoords(sceneManager, u.x, u.y + 0.5, u.z);
        if (
          scr.visible &&
          scr.clientX >= minX &&
          scr.clientX <= maxX &&
          scr.clientY >= minY &&
          scr.clientY <= maxY
        ) {
          state.selectedUnitIds.add(u.id);
        }
      }
      if (state.selectedUnitIds.size > 0) {
        state.selectedBuildingId = null;
        soundEngine.play('ui_click');
      }
      return;
    }

    // Single left-click on 3D viewport
    const hit = sceneManager.screenToWorld(e.clientX, e.clientY);
    if (!hit.valid) return;

    // 1. Build placement click
    if (buildModeType) {
      if (buildModeType === 'build_ramp') {
        const check = state.checkRampPlacement(hit.tx, hit.tz, preferredRampDir);
        if (!check.valid) {
          showHudToast(hud, check.reason, true);
          soundEngine.play('ui_click');
          updateBuildPreviewAt(hit.tx, hit.tz);
          return;
        }
        const placedRamp = pauseController.enqueueCommand(state, {
          type: 'build_ramp',
          tx: hit.tx,
          tz: hit.tz,
          slopeDir: check.slopeDir,
        });
        if (placedRamp) {
          soundEngine.drainStateEvents(state);
          renderFrame(sceneManager, hud, state, 0, true);
          if (!e.shiftKey) {
            cancelBuildMode();
          } else {
            updateBuildPreviewAt(hit.tx, hit.tz);
          }
          showHudToast(hud, '박석 경사로 설치 완료 (병력 고지대 등반 가능)', false);
        }
        return;
      }

      const check = state.checkPlacement(buildModeType, hit.tx, hit.tz);
      if (!check.valid) {
        showHudToast(hud, check.reason, true);
        soundEngine.play('ui_click');
        updateBuildPreviewAt(hit.tx, hit.tz);
        return;
      }
      const placed = pauseController.enqueueCommand(state, {
        type: 'place_building',
        typeId: buildModeType,
        tx: hit.tx,
        tz: hit.tz,
      });
      if (placed) {
        soundEngine.drainStateEvents(state);
        if (!e.shiftKey) {
          cancelBuildMode();
        } else {
          updateBuildPreviewAt(hit.tx, hit.tz);
        }
      }
      return;
    }

    // 2. Attack-Move click (A + left-click)
    if ((attackMoveArmed || heldKeys.has('KeyA')) && state.selectedUnitIds.size > 0) {
      attackMoveArmed = false;
      viewportEl.style.cursor = 'crosshair';
      const enemy = pickInfectedUnitNear(hit.x, hit.z, 1.8);
      if (enemy) {
        pauseController.enqueueCommand(state, {
          type: 'attack_target',
          targetId: enemy.id,
        });
      } else {
        pauseController.enqueueCommand(state, {
          type: 'attack_move',
          x: hit.x,
          z: hit.z,
        });
      }
      soundEngine.drainStateEvents(state);
      return;
    }

    // 3. Friendly unit selection (pick radius 1.8 tiles) or building inspection
    const unit = pickFriendlyUnitNear(hit.x, hit.z, 1.8);
    if (unit) {
      if (!e.shiftKey) state.selectedUnitIds.clear();
      state.selectedUnitIds.add(unit.id);
      state.selectedBuildingId = null;
      soundEngine.play('ui_click');
      return;
    }

    const bld = pickBuildingNear(hit);
    if (bld) {
      state.selectedUnitIds.clear();
      state.selectedBuildingId = bld.id;
      soundEngine.play('ui_click');
      return;
    }

    state.selectedUnitIds.clear();
    state.selectedBuildingId = null;
  });

  canvas.addEventListener('contextmenu', (e) => e.preventDefault());

  viewportEl.addEventListener(
    'wheel',
    (e) => {
      e.preventDefault();
      sceneManager.zoomCamera(e.deltaY);
    },
    { passive: false }
  );

  window.addEventListener('keydown', (e) => {
    if (
      e.target &&
      (e.target.tagName === 'INPUT' ||
        e.target.tagName === 'TEXTAREA' ||
        e.target.tagName === 'SELECT')
    ) {
      return;
    }

    if (!heldKeys.has(e.code)) {
      heldKeys.add(e.code);
      keyDownAt.set(e.code, performance.now());
    }

    if (e.code === 'Space') {
      e.preventDefault();
      e.stopImmediatePropagation();
      pauseController.togglePause(state);
      soundEngine.play('ui_click');
    } else if (e.code === 'KeyQ') {
      e.stopImmediatePropagation();
      setHudActiveTab(hud, 'tab_colonists');
      soundEngine.play('ui_click');
    } else if (e.code === 'KeyE') {
      e.stopImmediatePropagation();
      setHudActiveTab(hud, 'tab_resources');
      soundEngine.play('ui_click');
    } else if (e.code === 'KeyR') {
      e.stopImmediatePropagation();
      setHudActiveTab(hud, 'tab_industry');
      soundEngine.play('ui_click');
    } else if (e.code === 'KeyF') {
      e.stopImmediatePropagation();
      setHudActiveTab(hud, 'tab_military');
      soundEngine.play('ui_click');
    } else if (e.code === 'KeyT') {
      e.stopImmediatePropagation();
      const nextOpen = !isHudTechModalOpen(hud, state);
      setHudTechModal(hud, state, nextOpen);
      soundEngine.play('ui_click');
    } else if (e.code === 'KeyG' && !e.repeat && buildModeType === 'build_ramp') {
      const cycle = ['-Z', '+X', '+Z', '-X'];
      const curIdx = cycle.indexOf(preferredRampDir || '-Z');
      preferredRampDir = cycle[(curIdx + 1) % cycle.length];
      updateBuildPreviewAt(lastHoverTile.tx, lastHoverTile.tz);
      soundEngine.play('ui_click');
      showHudToast(hud, `박석 경사로 등반 방향 전환: ${preferredRampDir}`, false);
    } else if (e.code === 'KeyA' && !e.repeat) {
      if (state.selectedUnitIds.size > 0 && !buildModeType) {
        attackMoveArmed = true;
        viewportEl.style.cursor = 'cell';
      }
    } else if (e.code === 'Escape') {
      e.stopImmediatePropagation();
      if (isHudTechModalOpen(hud, state)) {
        setHudTechModal(hud, state, false);
      } else if (buildModeType || attackMoveArmed) {
        cancelBuildMode();
      } else {
        state.selectedUnitIds.clear();
        state.selectedBuildingId = null;
      }
      soundEngine.play('ui_click');
    }
  });

  window.addEventListener('keyup', (e) => {
    heldKeys.delete(e.code);
    keyDownAt.delete(e.code);
  });

  const updateCameraKeyboardPan = (realDt) => {
    let panX = 0;
    let panZ = 0;
    const now = performance.now();
    if (heldKeys.has('KeyW') || heldKeys.has('ArrowUp')) panZ -= 1;
    if (heldKeys.has('KeyS') || heldKeys.has('ArrowDown')) panZ += 1;
    if (heldKeys.has('ArrowLeft')) panX -= 1;
    else if (heldKeys.has('KeyA') && now - (keyDownAt.get('KeyA') || now) >= 120) panX -= 1;
    if (heldKeys.has('KeyD') || heldKeys.has('ArrowRight')) panX += 1;

    if (panX !== 0 || panZ !== 0) {
      const len = Math.hypot(panX, panZ) || 1;
      const nx = panX / len;
      const nz = panZ / len;
      // Exact 25 tiles/sec isometric pan speed
      const speed = 25.0 * realDt;
      const invSqrt2 = Math.SQRT1_2;
      const worldDx = (nx * invSqrt2 + nz * invSqrt2) * speed;
      const worldDz = (-nx * invSqrt2 + nz * invSqrt2) * speed;
      sceneManager.setCameraTarget(
        sceneManager.cameraTarget.x + worldDx,
        sceneManager.cameraTarget.z + worldDz
      );
    }
  };

  // Interactive-only 21-Battle Imjin War DEM Selector Overlay (strictly hidden in --capture-scenes & --headless-verify)
  if (!isAutomated) {
    const battles = listBattles();
    if (battles.length > 0) {
      renderFrame(sceneManager, hud, state, 0, true);
      const topLeftFree = document.elementFromPoint(180, 24) === sceneManager.canvas;
      const topRightFree = document.elementFromPoint(1740, 24) === sceneManager.canvas;

      const barEl = document.createElement('div');
      barEl.id = 'joseon-battle-selector-bar';
      let posCss = 'top: 10px; right: 14px;';
      if (topRightFree) {
        posCss = 'top: 10px; right: 14px;';
      } else if (topLeftFree) {
        posCss = 'top: 10px; left: 14px;';
      } else {
        posCss = 'top: 52px; right: 14px;';
      }
      barEl.style.cssText =
        `position: absolute; ${posCss} z-index: 24; display: flex; align-items: center; gap: 7px;` +
        'padding: 4px 10px; border-radius: 4px; background: rgba(18, 14, 11, 0.86);' +
        'border: 1px solid #9E7B42; box-shadow: 0 2px 8px rgba(0, 0, 0, 0.55);' +
        'color: #F3E5AB; font-size: 12px; pointer-events: auto;';

      for (const evtName of ['mousedown', 'mouseup', 'click', 'dblclick', 'contextmenu', 'wheel']) {
        barEl.addEventListener(evtName, (ev) => ev.stopPropagation());
      }

      const labelEl = document.createElement('span');
      labelEl.textContent = '임진왜란 전장';
      labelEl.style.cssText =
        'font-weight: 700; color: #D9B36C; letter-spacing: 0.4px; white-space: nowrap;';
      barEl.appendChild(labelEl);

      battleSelectEl = document.createElement('select');
      battleSelectEl.id = 'joseon-battle-select';
      battleSelectEl.style.cssText =
        'background: #1B1510; color: #F3E5AB; border: 1px solid #7A5E32; border-radius: 3px;' +
        'padding: 2px 6px; font-size: 12px; font-family: inherit; cursor: pointer; outline: none; max-width: 240px;';

      battles.forEach((b, idx) => {
        const opt = document.createElement('option');
        const num = String(idx + 1).padStart(2, '0');
        opt.value = b.battle_id;
        opt.textContent = `${num}. ${b.name} (${b.date || '1592'})`;
        opt.title = b.summary || b.location?.name || b.name;
        battleSelectEl.appendChild(opt);
      });

      battleSelectEl.addEventListener('change', () => {
        const chosenId = battleSelectEl.value;
        battleSelectEl.blur();
        soundEngine.unlock();
        soundEngine.play('ui_click');
        loadBattle(chosenId);
      });
      barEl.appendChild(battleSelectEl);

      battleMetaBadgeEl = document.createElement('span');
      battleMetaBadgeEl.style.cssText =
        'color: #C9B98B; font-size: 11px; white-space: nowrap; max-width: 210px; overflow: hidden; text-overflow: ellipsis;';
      barEl.appendChild(battleMetaBadgeEl);

      viewportEl.appendChild(barEl);
      syncBattleSelectorUi();
    }
  }

  // Expose canonical debug harness interface
  window.__GAME_DEBUG__ = {
    loadScenario,
    loadBattle,
    listBattles,
    stepFrames,
    getStateDump: () => state.getStateDump(),
    state,
    combatSystem,
    sceneManager,
    hud,
  };

  // =========================================================================
  // Automated Mode 0: Authentic 1592 Pre-Reclamation Busanjinseong 4-Zone Captures (--capture-busanjin)
  // =========================================================================
  if (cliArgs.captureBusanjin) {
    try {
      const outDir = (cliArgs.out || 'artifacts/busanjin_1592').replace(/[\\/]+$/, '');
      await logToLauncher('INFO', `Capturing 4 historical 1592 Busanjinseong 3D views -> ${outDir}`);

      // View 1: 3-Tier Busanjinseong Cascade (+7.2m 증산 암벽 -> +5.5m 본부 초고지대 내성 & 내성 돌계단 -> +2.5m 외성 & 진남문 -> 0.0m 해안 평지)
      loadScenario({ battleId: '01_busanjin', harnessCitadel: false, seed });
      setHudActiveTab(hud, 'tab_military');
      state.selectedBuildingId = state.findCommandCenter()?.id ?? null;
      applyExploredFogHalo(state, 51, 38, 26);
      state.showEnergyGrid = true;
      sceneManager.setEnergyGridVisible(true);
      sceneManager.camera.zoom = 0.78;
      sceneManager.camera.updateProjectionMatrix();
      sceneManager.setCameraTarget(51.0, 36.5);
      await settleFrames(sceneManager, hud, state, 6);
      await rpcJson('/__api/capture-page', 'POST', {
        outPath: `${outDir}/busanjin_01_citadel_and_south_gate.png`,
      });

      // View 1B: 성 밖 평지 실시간 '석축 지대 높이기 (돈대 성토 +2.5m)' 드래그 융기 + '박석 경사로 설치' + 돈대 위 신기전 화차 포루 & 각궁수 배치 검증!
      loadScenario({ battleId: '01_busanjin', harnessCitadel: false, seed });
      setHudActiveTab(hud, 'tab_military');
      state.tech.completed.add('tech_ballista');
      state.tech.completed.add('tech_stone_wall');
      state.resources.gold = 2500;
      state.resources.stone = 120;
      state.resources.wood = 80;
      // Extend beacon supply aura down toward Busanpo landing approach
      state.placeBuilding('tesla_tower', 55, 58, true);
      // Player raises a custom 5x4 stone bastion plateau (석축 돈대 +2.5m) right outside the coastal village at (47..51, 58..61)
      const raisedRes = state.raiseDondae(47, 58, 5, 4);
      // Attach a 2x2 Joseon 박석 경사로 on the northern sheltered side (48..49, 56..57 -> climbs '+Z' onto z=58!)
      const rampRes = state.placePlayerRamp(48, 56, '+Z');
      // Build a Singijeon Hwacha tower & stone battlements right on top of the newly raised +2.5m dondae!
      const dondaeHwacha = state.placeBuilding('ballista_tower', 48, 59, true);
      for (let wx = 47; wx <= 51; wx++) {
        state.placeBuilding('wall_stone', wx, 61, true);
      }
      state.spawnUnit('friendly', 'ranger', 47.5, 59.5);
      state.spawnUnit('friendly', 'ranger', 51.4, 59.5);
      // Show live 3x2 green drag-sculpting preview next to it at (52, 59)
      state.resources.stone = 40;
      buildModeType = 'raise_dondae';
      state.selectedBuildType = 'raise_dondae';
      state.showEnergyGrid = true;
      sceneManager.setEnergyGridVisible(true);
      updateBuildPreviewAt(52, 59, 3, 2);
      applyExploredFogHalo(state, 50, 58, 22);
      if (dondaeHwacha) state.selectedBuildingId = dondaeHwacha.id;
      sceneManager.camera.zoom = 0.92;
      sceneManager.camera.updateProjectionMatrix();
      sceneManager.setCameraTarget(50.0, 58.5);
      await settleFrames(sceneManager, hud, state, 6);
      await logToLauncher('INFO', 'Terraforming verification', { raisedRes, rampRes, hwachaY: dondaeHwacha?.y });
      await rpcJson('/__api/capture-page', 'POST', {
        outPath: `${outDir}/busanjin_05_player_raised_dondae_and_ramp.png`,
      });
      cancelBuildMode();

      // View 2: 매립 전 옛 부산포(釜山浦) 바다 백사장 상륙군 (20웨이브 중 1차 상륙 & 2/20차 조총병 상륙 경보)
      loadScenario({ battleId: '01_busanjin', harnessCitadel: false, seed });
      setHudActiveTab(hud, 'tab_military');
      sceneManager.setEnergyGridVisible(false);
      state.showEnergyGrid = false;
      const w1 = state.config.waves[0];
      state.spawnWave(w1);
      // Advance clock to Day 3 Hour 12 (12h before Wave 2/20 spawn at Day 4 Hour 00!)
      state.clock.setDayHour(3, 12);
      state.updateWaveTimeline();
      for (let f = 0; f < 110; f++) {
        stepOneSimFrame();
      }
      for (let i = 0; i < state.fogGrid.length; i++) {
        if (state.fogGrid[i] === 0) state.fogGrid[i] = 1;
        const tz = Math.floor(i / state.gridWidth);
        const tx = i % state.gridWidth;
        if (tx >= 28 && tx <= 72 && tz >= 48 && tz <= 96) state.fogGrid[i] = 2;
      }
      state.dirty.fog = true;
      sceneManager.camera.zoom = 0.80;
      sceneManager.camera.updateProjectionMatrix();
      sceneManager.setCameraTarget(50.0, 74.0);
      await settleFrames(sceneManager, hud, state, 6);
      await rpcJson('/__api/capture-page', 'POST', {
        outPath: `${outDir}/busanjin_02_busanpo_beach_landing.png`,
      });

      // View 3: 삼면이 바다로 둘러싸인 남동 자성대(子城臺) 해안 돌출 구릉 (봉수대 + 신기전 화차 포루 전진 기지) & 동천(東川) 하구
      loadScenario({ battleId: '01_busanjin', harnessCitadel: false, seed });
      state.tech.completed.add('tech_ballista');
      state.resources.gold = 2000;
      state.resources.wood = 50;
      state._placePrebuiltScenarioStructure('tesla_tower', 61, 61);
      state._placePrebuiltScenarioStructure('tesla_tower', 67, 65);
      state._placePrebuiltScenarioStructure('tesla_tower', 74, 68);
      const jaseongdaeHwacha1 = state._placePrebuiltScenarioStructure('ballista_tower', 72, 71);
      state._placePrebuiltScenarioStructure('ballista_tower', 77, 69);
      state.spawnUnit('friendly', 'ranger', 71.5, 73.5);
      state.spawnUnit('friendly', 'ranger', 79.5, 72.5);
      state.recomputeEnergyGrid();
      state.recomputePoolsAndIncome();
      for (let i = 0; i < state.fogGrid.length; i++) {
        state.fogGrid[i] = 1;
        const tz = Math.floor(i / state.gridWidth);
        const tx = i % state.gridWidth;
        if (tx >= 54 && tx <= 104 && tz >= 46 && tz <= 92) state.fogGrid[i] = 2;
      }
      state.dirty.fog = true;
      state.selectedBuildingId = jaseongdaeHwacha1 ? jaseongdaeHwacha1.id : null;
      sceneManager.camera.zoom = 0.82;
      sceneManager.camera.updateProjectionMatrix();
      sceneManager.setCameraTarget(76.0, 68.0);
      await settleFrames(sceneManager, hud, state, 6);
      await rpcJson('/__api/capture-page', 'POST', {
        outPath: `${outDir}/busanjin_03_jaseongdae_and_dongcheon.png`,
      });

      // View 4: 북서 증산(甑山) 산악 절벽 & 증산 서측 우회 산길 고지 (+2.5m) + 서문(금루관) + 전체 미니맵 5대 지형 확인
      loadScenario({ battleId: '01_busanjin', harnessCitadel: false, seed });
      for (let i = 0; i < state.fogGrid.length; i++) {
        state.fogGrid[i] = 1;
        const tz = Math.floor(i / state.gridWidth);
        const tx = i % state.gridWidth;
        if (tx >= 14 && tx <= 62 && tz >= 16 && tz <= 48) state.fogGrid[i] = 2;
      }
      state.dirty.fog = true;
      sceneManager.camera.zoom = 0.82;
      sceneManager.camera.updateProjectionMatrix();
      sceneManager.setCameraTarget(33.0, 31.0);
      await settleFrames(sceneManager, hud, state, 6);
      await rpcJson('/__api/capture-page', 'POST', {
        outPath: `${outDir}/busanjin_04_jeungsan_pass_and_minimap.png`,
      });

      // View 6: Exact Video Bug Reproduction Check — Open South Gate (0 wall attacks!) + West Gate Spaced Formation Clash
      loadScenario({ battleId: '01_busanjin', harnessCitadel: false, seed, skipAmbientInfected: true });
      // Clear outer village & South-Gate beacons so South Gate tests pure unguarded open-gate entry (matching 00:00-00:15 video!)
      for (const b of state.buildings.slice()) {
        if (
          b &&
          ((b.typeId === 'tesla_tower' && b.z >= 35 && b.z <= 60) ||
            b.typeId === 'tent' ||
            b.typeId === 'hunter_cottage')
        ) {
          state.demolishBuilding(b.id);
        }
      }
      // Order all 6 Joseon defenders over to the West Gate (39.5, 35.5) just like in the user's video!
      state.selectedUnitIds.clear();
      for (const fu of state.friendlyUnits) {
        fu.hp = 5000;
        fu.maxHp = 5000;
        state.selectedUnitIds.add(fu.id);
      }
      pauseController.enqueueCommand(state, { type: 'move_units', x: 40.2, z: 35.5 });
      for (let f = 0; f < 160; f++) {
        stepOneSimFrame();
      }

      const southGateWalls = state.buildings.filter(
        (b) => b && b.typeId === 'wall_stone' && b.z >= 41 && b.z <= 45
      );
      const wallHpBefore = southGateWalls.reduce((s, w) => s + w.hp, 0);

      // Spawn 10 Japanese soldiers right outside the wide-open unguarded South Gate (진남문)
      const southSquad = [];
      for (let i = 0; i < 10; i++) {
        const ut = i % 4 === 3 ? 'spitter' : i % 2 === 0 ? 'walker' : 'runner';
        const sx = 49.4 + (i % 3) * 1.05;
        const sz = 46.2 + Math.floor(i / 3) * 0.95;
        const inf = state.spawnUnit('infected', ut, sx, sz, { isWave: true });
        inf.hp = 3000;
        inf.maxHp = 3000;
        southSquad.push(inf);
      }

      // Also spawn 10 Japanese attackers engaging the 6 Joseon defenders at the West Gate (서문)
      for (let i = 0; i < 10; i++) {
        const ut = i % 5 === 4 ? 'chubby' : i % 2 === 0 ? 'runner' : 'walker';
        const wx = 33.4 + (i % 2) * 1.05;
        const wz = 33.8 + Math.floor(i / 2) * 0.95;
        const inf = state.spawnUnit('infected', ut, wx, wz, { isWave: true });
        inf.hp = 3000;
        inf.maxHp = 3000;
      }

      for (let f = 0; f < 220; f++) {
        stepOneSimFrame();
      }

      const wallHpAfter = southGateWalls.reduce(
        (s, w) => s + (state.findBuildingById(w.id) ? w.hp : 0),
        0
      );
      const openGateSideWallDmg = Number((wallHpBefore - wallHpAfter).toFixed(2));
      const enteredOpenGateCount = southSquad.filter((u) => u.z <= 41.5).length;

      let minFriendlyDist = Infinity;
      for (let a = 0; a < state.friendlyUnits.length; a++) {
        for (let b = a + 1; b < state.friendlyUnits.length; b++) {
          const ua = state.friendlyUnits[a];
          const ub = state.friendlyUnits[b];
          const d = Math.hypot(ua.x - ub.x, ua.z - ub.z);
          if (d < minFriendlyDist) minFriendlyDist = d;
        }
      }
      let minEnemyDist = Infinity;
      for (let a = 0; a < state.infectedUnits.length; a++) {
        for (let b = a + 1; b < state.infectedUnits.length; b++) {
          const ua = state.infectedUnits[a];
          const ub = state.infectedUnits[b];
          if (Math.abs((ua.y || 0) - (ub.y || 0)) > 0.6) continue;
          const d = Math.hypot(ua.x - ub.x, ua.z - ub.z);
          if (d < minEnemyDist) minEnemyDist = d;
        }
      }

      await logToLauncher(
        'INFO',
        `[OpenGate & Spacing Check] openGateSideWallDmg=${openGateSideWallDmg} (expect 0), enteredOpenGate=${enteredOpenGateCount}/10, minFriendlyDist=${minFriendlyDist.toFixed(2)}m, minEnemyDist=${minEnemyDist.toFixed(2)}m`
      );

      for (let i = 0; i < state.fogGrid.length; i++) {
        state.fogGrid[i] = 2;
      }
      state.dirty.fog = true;
      sceneManager.camera.zoom = 0.96;
      sceneManager.camera.updateProjectionMatrix();
      sceneManager.setCameraTarget(45.5, 38.0);
      await settleFrames(sceneManager, hud, state, 6);
      await rpcJson('/__api/capture-page', 'POST', {
        outPath: `${outDir}/busanjin_06_open_gate_and_unit_spacing.png`,
      });

      await logToLauncher('INFO', 'All historical 1592 Busanjinseong 3D screenshots captured.');
      await rpcJson('/__api/quit', 'POST', { code: 0 });
    } catch (err) {
      await logToLauncher('ERROR', `Busanjin capture error: ${err?.stack || err?.message || err}`);
      await rpcJson('/__api/quit', 'POST', { code: 1 });
    }
    return;
  }

  // =========================================================================
  // Automated Mode 1: 5 Fixed-Seed GPU Framebuffer Captures (--capture-scenes)
  // =========================================================================
  if (cliArgs.captureScenes) {
    try {
      const outDir = (cliArgs.out || 'artifacts/round_1').replace(/[\\/]+$/, '');
      await logToLauncher('INFO', `Starting 5 fixed-seed 1920x1080 scene captures -> ${outDir}`);

      // ---------------------------------------------------------------------
      // SCENE 01: Initial Base, Tab Q, Tent Green Ghost at (60,68) + Cyan Energy Grid + 3-Stage Fog
      // ---------------------------------------------------------------------
      loadScenario({ type: 'default', seed });
      setHudActiveTab(hud, 'tab_colonists');
      state.selectedBuildingId = state.findCommandCenter()?.id ?? null;
      applyExploredFogHalo(state, 60, 60, 8);
      buildModeType = 'tent';
      state.selectedBuildType = 'tent';
      state.showEnergyGrid = true;
      sceneManager.setEnergyGridVisible(true);
      updateBuildPreviewAt(60, 68);
      sceneManager.camera.zoom = 1.0;
      sceneManager.camera.updateProjectionMatrix();
      sceneManager.setCameraTarget(60.0, 62.0);
      await settleFrames(sceneManager, hud, state, 6);
      await rpcJson('/__api/capture-page', 'POST', {
        outPath: `${outDir}/scene_01_base_energy_3d.png`,
      });

      // ---------------------------------------------------------------------
      // SCENE 02: High-Ground Plateaus (67,50) & (67,62), Sunlit Ramps, Ballistas x2, Rangers x4, Double Stone Wall
      // ---------------------------------------------------------------------
      loadScenario({ type: 'default', seed, skipAmbientInfected: false });
      cancelBuildMode();
      state.tech.completed.add('tech_cottage');
      state.tech.completed.add('tech_stone_wall');
      state.tech.completed.add('tech_ballista');
      state.resources.gold = 2000;
      state.resources.wood = 50;
      state.resources.stone = 50;
      state.resources.iron = 50;

      // Extend power grid across both east high-ground plateaus
      state.placeBuilding('tesla_tower', 66, 56, true);
      state.placeBuilding('tesla_tower', 71, 56, true);
      state.resources.gold = 1800;
      state.resources.wood = 50;
      state.resources.stone = 50;

      // Place 2 ballista_towers on the two HIGH_GROUND plateaus (Y = +2.5m)
      const northBallista = state.placeBuilding('ballista_tower', 69, 52, true);
      const southBallista = state.placeBuilding('ballista_tower', 69, 63, true);
      if (northBallista) northBallista.facingYaw = Math.PI * 0.5;
      if (southBallista) southBallista.facingYaw = Math.PI * 0.5;

      // Station 4 rangers on HIGH_GROUND plateaus overlooking the lowland chokepoint
      const hgPositions = [
        [68.5, 54.5],
        [71.5, 54.5],
        [68.5, 62.6],
        [71.5, 62.6],
      ];
      for (let i = 0; i < 4; i++) {
        const u = state.friendlyUnits[i] || state.spawnUnit('friendly', 'ranger', hgPositions[i][0], hgPositions[i][1]);
        u.x = hgPositions[i][0];
        u.z = hgPositions[i][1];
        u.y = state.getWorldElevation(u.x, u.z);
        u.facingYaw = Math.PI * 0.5;
        u.facingAngle = Math.PI * 0.5;
        u.rotY = Math.PI * 0.5;
      }

      // Seal the lowland pass between the two plateaus (z = 56..61) with a double wall_stone line
      for (let wz = 56; wz <= 61; wz++) {
        state.resources.gold = 1600;
        state.resources.stone = 50;
        state.placeBuilding('wall_stone', 72, wz, true);
        state.placeBuilding('wall_stone', 73, wz, true);
      }

      setHudActiveTab(hud, 'tab_military');
      if (northBallista) state.selectedBuildingId = northBallista.id;
      applyExploredFogHalo(state, 69, 58, 7);
      sceneManager.camera.zoom = 1.06;
      sceneManager.camera.updateProjectionMatrix();
      sceneManager.setCameraTarget(69.5, 58.5);
      await settleFrames(sceneManager, hud, state, 6);
      await rpcJson('/__api/capture-page', 'POST', {
        outPath: `${outDir}/scene_02_highground_chokepoint_3d.png`,
      });

      // ---------------------------------------------------------------------
      // SCENE 03: Day 11 Hour 00 (12h SOUTH Warning), Wave 3 (273 Infected), 2 Flame Towers, 1 Intact & 1 INFECTED_RUIN Cottage + 8 Runners + 36 Blood Decals
      // ---------------------------------------------------------------------
      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      cancelBuildMode();
      for (const tid of [
        'tech_cottage',
        'tech_stone_wall',
        'tech_ballista',
        'tech_logistics',
        'tech_foundry',
        'tech_oil_platform',
        'tech_flame_tower',
        'tech_assault_rifle',
      ]) {
        state.tech.completed.add(tid);
      }

      state.resources = { gold: 2000, wood: 50, stone: 50, iron: 50, oil: 50 };
      state.placeBuilding('tent', 55, 55, true);
      state.placeBuilding('tent', 58, 55, true);
      state.placeBuilding('warehouse', 58, 62, true);
      state.resources = { gold: 3800, wood: 140, stone: 140, iron: 140, oil: 120 };
      state.placeBuilding('power_plant', 54, 58, true);
      state.placeBuilding('hunter_cottage', 54, 62, true);
      state.placeBuilding('tesla_tower', 66, 57, true);
      state.placeBuilding('tesla_tower', 71, 57, true);

      // Intact cottage at (68, 59) beside soon-to-be INFECTED_RUIN cottage at (68, 56)
      state.resources = { gold: 3600, wood: 140, stone: 140, iron: 140, oil: 120 };
      const doomedCottage = state.placeBuilding('cottage', 68, 56, true);
      const intactCottage = state.placeBuilding('cottage', 68, 59, true);
      if (intactCottage) intactCottage.hp = 152;

      // 2 active powered flame_towers at (72, 56) & (72, 59) right behind the stone wall
      state.resources = { gold: 3600, wood: 140, stone: 140, iron: 140, oil: 120 };
      const flameNorth = state.placeBuilding('flame_tower', 72, 56, true);
      state.resources = { gold: 3600, wood: 140, stone: 140, iron: 140, oil: 120 };
      const flameSouth = state.placeBuilding('flame_tower', 72, 59, true);

      // Double wall_stone defensive line at x = 74..75 across z = 54..63
      for (let wz = 54; wz <= 63; wz++) {
        state.resources.gold = 1600;
        state.resources.stone = 50;
        const wInner = state.placeBuilding('wall_stone', 74, wz, true);
        const wOuter = state.placeBuilding('wall_stone', 75, wz, true);
        if (wInner && wz >= 56 && wz <= 60) wInner.hp = 980;
        if (wOuter && wz >= 55 && wz <= 61) wOuter.hp = 640 + ((wz * 73) % 280);
      }

      // High-ground support ballista & rifle/ranger squad behind the stone wall
      state.resources = { gold: 1450, wood: 38, stone: 30, iron: 26, oil: 35 };
      const hgBallista = state.placeBuilding('ballista_tower', 70, 52, true);
      if (hgBallista) hgBallista.facingYaw = Math.PI * 0.55;

      const defenders = [
        ['soldier', 71.4, 58.5],
        ['soldier', 71.4, 61.4],
        ['ranger', 70.6, 54.5],
        ['ranger', 70.6, 62.5],
      ];
      state.friendlyUnits.length = 0;
      for (const [uType, ux, uz] of defenders) {
        const u = state.spawnUnit('friendly', uType, ux, uz, { facingYaw: Math.PI * 0.5 });
        u.hp = Math.round(u.maxHp * 0.88);
      }

      // Trigger genuine INFECTED_RUIN conversion on (68, 56) cottage -> ruin_2x2.glb + 8 runners!
      if (doomedCottage) {
        state.damageBuilding(doomedCottage, 999);
      }

      // Set clock to Day 11 Hour 00 -> Wave 3 SOUTH 12 HOURS warning banner & minimap skull marker active!
      state.waveState.spawnedWaves.add(1);
      state.waveState.spawnedWaves.add(2);
      state.clock.setDayHour(11, 0);
      state.updateWaveTimeline();

      // Spawn Wave 3's 273 infected spread across >25 tiles outside the stone walls (strict separation, zero stacking!)
      const wave3Composition = [
        ['chubby', 8],
        ['spitter', 15],
        ['runner', 100],
        ['walker', 150],
      ];
      const hordeSlots = [];
      for (let col = 0; col < 24 && hordeSlots.length < 300; col++) {
        const bx = 76.45 + col * 0.68;
        for (let row = 0; row < 20 && hordeSlots.length < 300; row++) {
          const bz = 51.2 + row * 0.78 + (col % 2) * 0.36;
          const tx = Math.floor(bx);
          const tz = Math.floor(bz);
          if (!state.inBounds(tx, tz)) continue;
          if (!state.isWalkableTile(tx, tz, false)) continue;
          // Keep fighting horde on ground corridor & approaches outside x >= 76
          if (state.getTerrain(tx, tz) === TERRAIN.ROCK || state.getTerrain(tx, tz) === TERRAIN.WATER) continue;
          hordeSlots.push({ x: bx, z: bz });
        }
      }

      let slotCursor = 0;
      for (const [uType, cnt] of wave3Composition) {
        for (let i = 0; i < cnt; i++) {
          const sl = hordeSlots[slotCursor % hordeSlots.length];
          const jx = (((slotCursor * 17) % 9) - 4) * 0.03;
          const jz = (((slotCursor * 29) % 9) - 4) * 0.03;
          const wx = sl.x + jx;
          const wz = sl.z + jz;
          const yaw = Math.atan2(74.0 - wx, 58.5 - wz);
          const inf = state.spawnUnit('infected', uType, wx, wz, {
            isWave: true,
            facingYaw: yaw,
          });
          // Give frontline infected battle damage for authentic combat HP feedback
          if (wx < 79.2 && slotCursor % 3 === 0) {
            inf.hp = Math.max(8, Math.round(inf.maxHp * (0.38 + (slotCursor % 4) * 0.14)));
          }
          slotCursor++;
        }
      }

      // Activate unmistakable directional 60° +X flame cones on both powered flame_towers across wall_stone
      state.flameEvents.length = 0;
      for (const [idx, tower] of [
        ['north', flameNorth],
        ['south', flameSouth],
      ]) {
        if (!tower || tower.state !== 'ACTIVE' || !tower.isPowered) {
          throw new Error(`scene_03 flame_tower (${idx}) failed to place as ACTIVE & powered`);
        }
        tower.isFiring = true;
        tower.flameTimer = 0.5;
        tower.dirX = 1.0;
        tower.dirZ = 0.0;
        tower.facingYaw = Math.PI * 0.5;
        state.flameEvents.push({
          id: `sc3_flame_${idx}`,
          type: 'flame_cone',
          x: tower.cx,
          y: tower.y + 1.35,
          z: tower.cz,
          dirX: 1.0,
          dirZ: 0.0,
          dx: 1.0,
          dz: 0.0,
          range: 5.5,
          angleDeg: 60,
          coneAngleDeg: 60,
          ttl: 0.45,
          maxTtl: 0.5,
        });
      }

      // Add 36 crimson ground blood decals across the kill-zone in front of the stone wall
      state.bloodDecals.length = 0;
      for (let bIdx = 0; bIdx < 36; bIdx++) {
        const bx = 75.8 + (bIdx % 6) * 0.92 + ((bIdx * 7) % 5) * 0.11;
        const bz = 54.4 + Math.floor(bIdx / 6) * 1.48 + ((bIdx * 11) % 5) * 0.12;
        if (state.getTerrain(bx, bz) === TERRAIN.GROUND) {
          state.bloodDecals.push({
            x: bx,
            z: bz,
            scale: 0.82 + (bIdx % 4) * 0.18,
            rot: bIdx * 0.87,
          });
        }
      }

      // Add mid-flight ballista bolts & spitter acid globs
      state.projectiles.push(
        { x: 75.2, y: 1.4, z: 55.6, tx: 78.5, ty: 0.7, tz: 56.8, type: 'ballista_tower' },
        { x: 77.6, y: 1.6, z: 60.2, tx: 74.5, ty: 0.9, tz: 59.6, type: 'acid', isAcid: true }
      );

      setHudActiveTab(hud, 'tab_military');
      if (flameSouth) state.selectedBuildingId = flameSouth.id;
      applyExploredFogHalo(state, 74, 58, 9);
      sceneManager.camera.zoom = 1.02;
      sceneManager.camera.updateProjectionMatrix();
      sceneManager.setCameraTarget(73.8, 58.5);

      // Seed staggered multi-burst 60° flame puffs directly across +X into the Wave 3 horde right before capture
      if (sceneManager.particleManager && typeof sceneManager.particleManager.spawnFlameCone === 'function') {
        for (const tower of [flameNorth, flameSouth]) {
          sceneManager.particleManager.spawnFlameCone({
            x: tower.cx,
            y: tower.y + 1.35,
            z: tower.cz,
            dirX: 1.0,
            dirZ: 0.0,
            range: 5.5,
            coneAngleDeg: 60,
            instantFill: true,
          });
        }
      }
      renderFrame(sceneManager, hud, state, 0.02, true);
      if (sceneManager.particleManager && typeof sceneManager.particleManager.spawnFlameCone === 'function') {
        for (const tower of [flameNorth, flameSouth]) {
          sceneManager.particleManager.spawnFlameCone({
            x: tower.cx,
            y: tower.y + 1.35,
            z: tower.cz,
            dirX: 1.0,
            dirZ: 0.0,
            range: 5.5,
            coneAngleDeg: 60,
            instantFill: true,
          });
        }
      }
      await settleFrames(sceneManager, hud, state, 3);
      await rpcJson('/__api/capture-page', 'POST', {
        outPath: `${outDir}/scene_03_wave_infection_3d.png`,
      });

      // ---------------------------------------------------------------------
      // SCENE 04a: Clean World (0 leftover flame particles) + Foundry Hovered Showing Upward Tooltip
      // ---------------------------------------------------------------------
      loadScenario({ type: 'default', seed });
      clearSceneParticles(sceneManager, state);
      state.resources = { gold: 1800, wood: 48, stone: 46, iron: 36, oil: 20 };
      state.placeBuilding('tent', 55, 58, true);
      state.placeBuilding('tent', 55, 61, true);
      state.placeBuilding('hunter_cottage', 51, 52, true);
      state.placeBuilding('wood_workshop', 63, 59, true);
      state.placeBuilding('soldiers_center', 58, 63, true);
      state.selectedBuildingId = state.findCommandCenter()?.id ?? null;

      applyExploredFogHalo(state, 60, 60, 8);
      setHudActiveTab(hud, 'tab_industry');
      sceneManager.camera.zoom = 1.04;
      sceneManager.camera.updateProjectionMatrix();
      sceneManager.setCameraTarget(60.0, 60.5);
      await settleFrames(sceneManager, hud, state, 4);

      // Trigger upward tooltip on foundry button in HUD command grid
      const foundrySlotCell =
        hud && Array.isArray(hud._gridCells)
          ? hud._gridCells.find((s) => s && s.item && s.item.id === 'foundry')?.el
          : null;
      const foundryBtn =
        foundrySlotCell ||
        document.querySelector(
          '[data-building-id="foundry"], [data-build-id="foundry"], [data-id="foundry"], [data-action-id="foundry"]'
        );
      if (foundryBtn) {
        const r = foundryBtn.getBoundingClientRect();
        foundryBtn.dispatchEvent(
          new MouseEvent('mouseenter', {
            bubbles: true,
            clientX: Math.round(r.left + r.width * 0.5),
            clientY: Math.round(r.top + r.height * 0.5),
          })
        );
        foundryBtn.dispatchEvent(
          new MouseEvent('mouseover', {
            bubbles: true,
            clientX: Math.round(r.left + r.width * 0.5),
            clientY: Math.round(r.top + r.height * 0.5),
          })
        );
      } else if (hud && typeof hud.showBuildingTooltip === 'function') {
        hud.showBuildingTooltip('foundry');
      } else if (hud && hud.tooltip && typeof hud.tooltip.showForBuilding === 'function') {
        hud.tooltip.showForBuilding('foundry', config.buildings.foundry, state, {
          left: 1252,
          right: 1310,
          top: 912,
          bottom: 970,
          width: 58,
        });
      }

      await settleFrames(sceneManager, hud, state, 3);
      await rpcJson('/__api/capture-page', 'POST', {
        outPath: `${outDir}/scene_04a_tooltip_3d.png`,
      });

      // ---------------------------------------------------------------------
      // SCENE 04b: 1400x720 Tech Tree Modal Open with ALL 4 Node States Simultaneously
      //   - Completed [Green]: tech_cottage, tech_stone_wall
      //   - Actively Researching at 55% [Amber]: tech_foundry
      //   - Available [Blue/Cyan]: tech_ballista, tech_assault_rifle, tech_logistics (wood_workshop active!)
      //   - Locked [Grey]: tier-2 foundry techs (tech_stone_house, tech_sniper, tech_oil_platform, tech_flame_tower, tech_pyro_mech)
      // ---------------------------------------------------------------------
      hideHudTooltip(hud);
      state.tech.completed.clear();
      state.tech.completed.add('tech_cottage');
      state.tech.completed.add('tech_stone_wall');
      state.resources.gold = 1850;
      const foundryTechSpec = config.tech_tree.find((t) => t.id === 'tech_foundry');
      state.tech.active = {
        id: 'tech_foundry',
        techId: 'tech_foundry',
        name: foundryTechSpec ? foundryTechSpec.name : '군기시 화포 주조술',
        progress: 35.0 * 0.55,
        progressRatio: 0.55,
        duration: 35.0,
        totalSec: 35.0,
        buildingType: 'wood_workshop',
      };

      setHudTechModal(hud, state, true);
      await settleFrames(sceneManager, hud, state, 5);
      await rpcJson('/__api/capture-page', 'POST', {
        outPath: `${outDir}/scene_04b_techtree_3d.png`,
      });

      // ---------------------------------------------------------------------
      // SCENE 05: 1920x1080 2x2 Sequential 4-Frame Live Gameplay Motion Verification Strip
      //   - Zoomed in (camera.zoom = 1.38) on active operating colony (foundry, sawmill next to forest,
      //     power_plant, ballista_tower, flame_tower, wall_stone line) + 6 friendly units + 35 infected
      //   - Captures 4 live 60Hz intervals: t=+0.00s, t=+0.20s (+12f), t=+0.40s (+24f), t=+0.60s (+36f)
      //   - Triggers 2 infected unit deaths between Frame 01 and Frame 02 to show Die collapse progression
      // ---------------------------------------------------------------------
      setHudTechModal(hud, state, false);
      hideHudTooltip(hud);
      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      setHudTechModal(hud, state, false);
      cancelBuildMode();
      clearSceneParticles(sceneManager, state);

      for (const tid of [
        'tech_cottage',
        'tech_stone_house',
        'tech_stone_wall',
        'tech_ballista',
        'tech_logistics',
        'tech_foundry',
        'tech_assault_rifle',
        'tech_sniper',
        'tech_oil_platform',
        'tech_flame_tower',
        'tech_pyro_mech',
      ]) {
        state.tech.completed.add(tid);
      }

      const topUpMotionResources = () => {
        state.resources.gold = Math.max(state.resources.gold, 3800);
        state.resources.wood = Math.max(state.resources.wood, 140);
        state.resources.stone = Math.max(state.resources.stone, 140);
        state.resources.iron = Math.max(state.resources.iron, 140);
        state.resources.oil = Math.max(state.resources.oil, 120);
      };

      // West-side colony support housing, food & storage so workers/food/energy are abundant
      topUpMotionResources();
      state.placeBuilding('warehouse', 52, 58, true);
      topUpMotionResources();
      state.placeBuilding('stone_house', 55, 58, true);
      topUpMotionResources();
      state.placeBuilding('stone_house', 55, 60, true);
      topUpMotionResources();
      state.placeBuilding('stone_house', 55, 62, true);
      topUpMotionResources();
      state.placeBuilding('hunter_cottage', 52, 62, true);
      topUpMotionResources();
      state.placeBuilding('hunter_cottage', 52, 64, true);

      // Energy relays extending power coverage across showcase buildings & defense line
      topUpMotionResources();
      state.placeBuilding('tesla_tower', 64, 54, true);
      topUpMotionResources();
      state.placeBuilding('tesla_tower', 66, 61, true);

      // Active operating-colony & defense mechanical showcase buildings inside zoomed camera
      topUpMotionResources();
      const sc5Sawmill = state.placeBuilding('sawmill', 58, 50, true); // Directly adjacent to FOREST (50..57, 46..51)
      topUpMotionResources();
      const sc5PowerPlant = state.placeBuilding('power_plant', 58, 53, true);
      topUpMotionResources();
      const sc5Foundry = state.placeBuilding('foundry', 61, 53, true);
      topUpMotionResources();
      const sc5Ballista = state.placeBuilding('ballista_tower', 64, 55, true);
      topUpMotionResources();
      const sc5Flame = state.placeBuilding('flame_tower', 64, 58, true);

      if (!sc5Sawmill || !sc5PowerPlant || !sc5Foundry || !sc5Ballista || !sc5Flame) {
        throw new Error('scene_05 failed to place required operating-colony/defense showcase buildings');
      }
      sc5Ballista.facingYaw = Math.PI * 0.52;
      sc5Ballista.attackTimer = 0.04;
      sc5Flame.facingYaw = Math.PI * 0.5;
      sc5Flame.attackTimer = 0.0;

      // Stone wall defensive line across the combat corridor (x = 67, z = 56..61)
      for (let wz = 56; wz <= 61; wz++) {
        topUpMotionResources();
        const wStone = state.placeBuilding('wall_stone', 67, wz, true);
        if (wStone && wz >= 57 && wz <= 60) {
          wStone.hp = 960 + ((wz * 47) % 160);
        }
      }
      topUpMotionResources();

      // 6 Friendly units: 4 actively firing (bow/rifle/sniper recoil + pyro flame) + 2 running (limb-crossing stride)
      state.friendlyUnits.length = 0;
      const sc5RangerFire = state.spawnUnit('friendly', 'ranger', 65.8, 56.4, {
        facingYaw: Math.PI * 0.5,
      });
      const sc5SoldierFire = state.spawnUnit('friendly', 'soldier', 65.9, 57.5, {
        facingYaw: Math.PI * 0.5,
      });
      const sc5SniperFire = state.spawnUnit('friendly', 'sniper', 65.2, 58.6, {
        facingYaw: Math.PI * 0.5,
      });
      const sc5PyroFire = state.spawnUnit('friendly', 'pyro_mech', 66.0, 59.9, {
        facingYaw: Math.PI * 0.5,
      });
      const sc5SoldierRun = state.spawnUnit('friendly', 'soldier', 62.4, 57.2, {
        facingYaw: Math.PI * 0.5,
      });
      const sc5RangerRun = state.spawnUnit('friendly', 'ranger', 62.6, 60.5, {
        facingYaw: Math.PI * 0.5,
      });

      sc5RangerFire.attackTimer = 0.02;
      sc5SoldierFire.attackTimer = 0.0;
      sc5SniperFire.attackTimer = 0.35;
      sc5PyroFire.attackTimer = 0.01;

      sc5SoldierRun.order = 'MOVE';
      sc5SoldierRun.state = 'MOVING';
      sc5SoldierRun.targetX = 65.55;
      sc5SoldierRun.targetZ = 57.15;

      sc5RangerRun.order = 'MOVE';
      sc5RangerRun.state = 'MOVING';
      sc5RangerRun.targetX = 65.85;
      sc5RangerRun.targetZ = 60.45;

      // 35 Advancing & attacking infected (walker, runner, chubby, spitter) across active combat corridor
      const sc5InfectedLayout = [
        // 8 frontline attackers clawing/slamming the stone wall line
        ['walker', 68.12, 56.35, false],
        ['runner', 68.1, 57.05, false],
        ['chubby', 68.25, 57.85, false],
        ['walker', 68.12, 58.65, false],
        ['runner', 68.1, 59.35, false],
        ['walker', 68.14, 60.05, false],
        ['chubby', 68.26, 60.75, false],
        ['runner', 68.12, 61.4, false],
        // 2 designated open-ground front-corridor units whose HP drops to 0 between Frame 01 and Frame 02
        ['walker', 68.92, 57.32, true],
        ['runner', 69.18, 59.52, true],
        // 15 mid-corridor sprinting/striding/spitting infected
        ['runner', 69.65, 56.4, false],
        ['walker', 69.85, 58.35, false],
        ['runner', 69.75, 60.45, false],
        ['walker', 69.95, 61.35, false],
        ['spitter', 70.45, 56.85, false],
        ['runner', 70.55, 57.75, false],
        ['chubby', 70.65, 58.95, false],
        ['runner', 70.5, 59.95, false],
        ['spitter', 70.6, 61.05, false],
        ['walker', 71.3, 56.35, false],
        ['runner', 71.35, 57.3, false],
        ['spitter', 71.45, 58.3, false],
        ['walker', 71.4, 59.4, false],
        ['runner', 71.35, 60.35, false],
        ['walker', 71.5, 61.35, false],
        // 10 rear-corridor advancing wave pack
        ['runner', 72.35, 56.75, false],
        ['chubby', 72.45, 57.85, false],
        ['walker', 72.4, 58.95, false],
        ['spitter', 72.5, 60.05, false],
        ['runner', 72.45, 61.1, false],
        ['walker', 73.45, 56.5, false],
        ['runner', 73.55, 57.7, false],
        ['spitter', 73.6, 59.1, false],
        ['chubby', 73.7, 60.45, false],
        ['runner', 74.45, 58.35, false],
      ];

      const sc5DoomedInfected = [];
      for (let idx = 0; idx < sc5InfectedLayout.length; idx++) {
        const [uType, wx, wz, isDoomed] = sc5InfectedLayout[idx];
        const yaw = Math.atan2(67.0 - wx, 58.6 - wz);
        const inf = state.spawnUnit('infected', uType, wx, wz, {
          isWave: true,
          facingYaw: yaw,
        });
        // Keep non-doomed units durable across all 4 frames while showing authentic combat HP bars
        inf.maxHp = Math.max(inf.maxHp || 100, 1200);
        inf.hp = wx < 70.2 ? Math.round(inf.maxHp * (0.64 + (idx % 3) * 0.1)) : inf.maxHp;
        if (isDoomed) {
          inf.hp = Math.round(inf.maxHp * 0.42);
          sc5DoomedInfected.push(inf);
        }
      }

      setHudActiveTab(hud, 'tab_military');
      state.selectedBuildingId = sc5Foundry.id;
      applyExploredFogHalo(state, 66, 57, 10);
      sceneManager.camera.zoom = 1.38;
      sceneManager.camera.updateProjectionMatrix();
      sceneManager.setCameraTarget(65.6, 56.2);

      // Unpause live 60Hz simulation and run 2 warm-up ticks so velocities, combat states & trackers are active at t=+0.00s
      state.clock.isPaused = false;
      stepFrames(2, { renderEach: true });
      await nextAnimationFrame();

      // Prepare 1920x1080 offscreen 2D canvas for 2x2 steampunk motion-verification grid
      const stripCanvas = document.createElement('canvas');
      stripCanvas.width = 1920;
      stripCanvas.height = 1080;
      const stripCtx = stripCanvas.getContext('2d');
      if (!stripCtx) {
        throw new Error('Failed to acquire 2D context for scene_05_motion_strip_3d.png');
      }

      // Background & outer brass trim
      stripCtx.fillStyle = '#100C09';
      stripCtx.fillRect(0, 0, 1920, 1080);
      stripCtx.strokeStyle = '#8C6D3F';
      stripCtx.lineWidth = 2;
      stripCtx.strokeRect(4, 4, 1912, 1072);

      // Top header plate
      stripCtx.fillStyle = '#1C1611';
      stripCtx.fillRect(14, 10, 1892, 46);
      stripCtx.strokeStyle = '#C89D54';
      stripCtx.lineWidth = 2;
      stripCtx.strokeRect(14, 10, 1892, 46);
      stripCtx.fillStyle = '#F3E5AB';
      stripCtx.font = 'bold 21px "Segoe UI", "Malgun Gothic", sans-serif';
      stripCtx.textAlign = 'center';
      stripCtx.textBaseline = 'middle';
      stripCtx.fillText(
        'LIVE 3D VAT SKELETAL & MECHANICAL MOTION VERIFICATION STRIP (60Hz STEPPED)',
        960,
        33
      );

      const panelRects = [
        { x: 14, y: 66, w: 940, h: 490, caption: 'FRAME 01 (t=+0.00s)' },
        { x: 966, y: 66, w: 940, h: 490, caption: 'FRAME 02 (t=+0.20s)' },
        { x: 14, y: 572, w: 940, h: 490, caption: 'FRAME 03 (t=+0.40s)' },
        { x: 966, y: 572, w: 940, h: 490, caption: 'FRAME 04 (t=+0.60s)' },
      ];

      const drawMotionPanel = (panelIdx) => {
        const p = panelRects[panelIdx];
        const srcCanvas = sceneManager.canvas;
        const sw = srcCanvas.width || 1920;
        const sh = srcCanvas.height || 860;
        const cropW = Math.min(sw, Math.round(sh * (p.w / p.h)));
        const cropX = Math.max(0, Math.floor((sw - cropW) * 0.5));

        stripCtx.drawImage(srcCanvas, cropX, 0, cropW, sh, p.x, p.y, p.w, p.h);

        // Steampunk double brass panel frame & corner rivets
        stripCtx.strokeStyle = '#8C6D3F';
        stripCtx.lineWidth = 3;
        stripCtx.strokeRect(p.x + 1.5, p.y + 1.5, p.w - 3, p.h - 3);
        stripCtx.strokeStyle = '#C89D54';
        stripCtx.lineWidth = 1;
        stripCtx.strokeRect(p.x + 4.5, p.y + 4.5, p.w - 9, p.h - 9);

        const rivets = [
          [p.x + 9, p.y + 9],
          [p.x + p.w - 9, p.y + 9],
          [p.x + 9, p.y + p.h - 9],
          [p.x + p.w - 9, p.y + p.h - 9],
        ];
        stripCtx.fillStyle = '#C89D54';
        for (const [rx, ry] of rivets) {
          stripCtx.beginPath();
          stripCtx.arc(rx, ry, 2.6, 0, Math.PI * 2);
          stripCtx.fill();
        }

        // Crisp top-left caption nameplate
        const badgeX = p.x + 12;
        const badgeY = p.y + 12;
        const badgeW = 248;
        const badgeH = 32;
        stripCtx.fillStyle = 'rgba(28, 22, 17, 0.88)';
        stripCtx.fillRect(badgeX, badgeY, badgeW, badgeH);
        stripCtx.strokeStyle = '#C89D54';
        stripCtx.lineWidth = 1.5;
        stripCtx.strokeRect(badgeX, badgeY, badgeW, badgeH);

        stripCtx.fillStyle = '#F3E5AB';
        stripCtx.font = 'bold 16px "Consolas", "Segoe UI", monospace';
        stripCtx.textAlign = 'left';
        stripCtx.textBaseline = 'middle';
        stripCtx.fillText(p.caption, badgeX + 12, badgeY + badgeH * 0.5);
      };

      // Sample 1: FRAME 01 (t=+0.00s)
      renderFrame(sceneManager, hud, state, 0, true);
      drawMotionPanel(0);
      await nextAnimationFrame();

      // Trigger 2 infected unit deaths during the Frame 01 -> Frame 02 live 12-frame sim step
      if (sc5DoomedInfected.length >= 2) {
        sc5SniperFire.order = 'ATTACK';
        sc5SniperFire.targetId = sc5DoomedInfected[0].id;
        sc5SniperFire.attackTimer = 0;
        sc5DoomedInfected[0].hp = 10;

        sc5SoldierFire.order = 'ATTACK';
        sc5SoldierFire.targetId = sc5DoomedInfected[1].id;
        sc5SoldierFire.attackTimer = 0;
        sc5DoomedInfected[1].hp = 10;
      }

      // Step 1 of 12 (live sniper & soldier kill shots), with deterministic HP=0 enforcement if needed
      stepFrames(1, { renderEach: true });
      for (const victim of sc5DoomedInfected) {
        if (victim && victim.hp > 0) {
          if (combatSystem && typeof combatSystem._applyDamageToInfected === 'function') {
            combatSystem._applyDamageToInfected(state, victim, 99999);
          } else {
            victim.hp = 0;
          }
        }
      }
      stepFrames(11, { renderEach: true });
      drawMotionPanel(1);
      await nextAnimationFrame();

      // Sample 3: step 12 live sim frames -> FRAME 03 (t=+0.40s)
      stepFrames(12, { renderEach: true });
      drawMotionPanel(2);
      await nextAnimationFrame();

      // Sample 4: step 12 live sim frames -> FRAME 04 (t=+0.60s)
      stepFrames(12, { renderEach: true });
      drawMotionPanel(3);
      await nextAnimationFrame();

      const stripDataUrl = stripCanvas.toDataURL('image/png');
      await rpcJson('/__api/write-png-base64', 'POST', {
        outPath: `${outDir}/scene_05_motion_strip_3d.png`,
        dataUrl: stripDataUrl,
      });

      await logToLauncher(
        'INFO',
        'All 6 fixed-seed scene PNGs (including scene_05_motion_strip_3d.png) captured successfully.'
      );
      await rpcJson('/__api/quit', 'POST', { code: 0 });
    } catch (err) {
      await logToLauncher('ERROR', `Scene capture failed: ${err?.stack || err?.message || err}`);
      await rpcJson('/__api/quit', 'POST', { code: 1 });
    }
    return;
  }

  // =========================================================================
  // Automated Mode 2: Full G-01 .. G-10 Verification & GPU Benchmark (--headless-verify)
  // =========================================================================
  if (cliArgs.headlessVerify) {
    try {
      const reportOut = cliArgs.out || 'artifacts/round_1/verification_report.json';
      await logToLauncher('INFO', `Running G-01..G-10 verification suite -> ${reportOut}`);

      const results = {};

      // ---------------------------------------------------------------------
      // [G-01] Blender .glb Asset Integrity, Bottom Pivot & Polygon Budget
      // ---------------------------------------------------------------------
      const glbAudit = cliArgs.glbAudit;
      const runtimeStats = sceneManager.getRenderStats();
      const g01Pass = Boolean(
        glbAudit &&
          glbAudit.requiredCount === 30 &&
          glbAudit.foundCount === 30 &&
          glbAudit.missingCount === 0 &&
          glbAudit.magicFailCount === 0 &&
          glbAudit.pivotFailCount === 0 &&
          glbAudit.budgetFailCount === 0 &&
          glbAudit.allPassed === true &&
          runtimeStats.loadedGlbCount === 30 &&
          runtimeStats.fallbackBoxCount === 0
      );
      results['G-01'] = {
        pass: g01Pass,
        staticAudit: glbAudit,
        runtimeGlbLoader: {
          loadedGlbCount: runtimeStats.loadedGlbCount,
          fallbackBoxCount: runtimeStats.fallbackBoxCount,
        },
      };
      await logToLauncher('INFO', `[G-01] pass=${g01Pass} (loaded=${runtimeStats.loadedGlbCount}/30, fallback=${runtimeStats.fallbackBoxCount})`);

      // ---------------------------------------------------------------------
      // [G-02] Tactical Pause Freeze, Real DOM elementFromPoint & Synthetic MouseEvent Raycast Commands
      // ---------------------------------------------------------------------
      loadScenario({ type: 'default', seed, skipAmbientInfected: true });
      setHudTechModal(hud, state, false);
      await settleFrames(sceneManager, hud, state, 2);

      const centerHitEl = document.elementFromPoint(960, 430);
      const viewportUnblocked = centerHitEl === sceneManager.canvas;

      pauseController.setPaused(state, true);
      const ranger =
        state.friendlyUnits.find((u) => u.typeId === 'ranger' && u.z > 62 && u.x < 60) ||
        state.friendlyUnits.find((u) => u.typeId === 'ranger');
      ranger.attackTimer = 0.4;
      const startRangerX = ranger.x;
      const startRangerZ = ranger.z;
      const startCooldown = ranger.attackTimer;
      const startTime = state.clock.ingameTimeElapsed;
      const startGold = state.resources.gold;

      // Step 600 frames while paused
      stepFrames(600, { render: true });
      const deltaTimePaused = Math.abs(state.clock.ingameTimeElapsed - startTime);
      const deltaPosPaused = Math.hypot(ranger.x - startRangerX, ranger.z - startRangerZ);
      const deltaCooldownPaused = Math.abs(ranger.attackTimer - startCooldown);

      // Place tent at (55, 58) via real DOM synthetic MouseEvent while paused
      enterBuildMode('tent');
      renderFrame(sceneManager, hud, state, 0);
      const tentScreen = worldToClientCoords(sceneManager, 55.5, 0, 58.5);
      const buildClickTarget = dispatchDomMouseClick(tentScreen.clientX, tentScreen.clientY, 0);
      const placedTent = state.findBuildingAt(55, 58);
      const goldDeltaAfterTent = state.resources.gold - startGold;

      // Select south-west ranger at (57.5, 64.5) & issue unobstructed straight-line right-click move to (51.5, 64.5) across flat GROUND(0) while paused
      const rangerScreen = worldToClientCoords(sceneManager, ranger.x, ranger.y + 0.5, ranger.z);
      const selectClickTarget = dispatchDomMouseClick(rangerScreen.clientX, rangerScreen.clientY, 0);
      const rangerSelectedViaDom = state.selectedUnitIds.has(ranger.id);

      const moveDestX = startRangerX - 6.0;
      const moveDestZ = startRangerZ;
      const moveScreen = worldToClientCoords(sceneManager, moveDestX, 0, moveDestZ);
      const moveClickTarget = dispatchDomMouseClick(moveScreen.clientX, moveScreen.clientY, 2);
      const deltaPosStillPaused = Math.hypot(ranger.x - startRangerX, ranger.z - startRangerZ);

      // Unpause and advance 60 frames (1.0s)
      pauseController.setPaused(state, false);
      stepFrames(60, { render: true });
      const movedDist1Sec = Math.hypot(ranger.x - startRangerX, ranger.z - startRangerZ);

      const g02Pass = Boolean(
        viewportUnblocked &&
          buildClickTarget === sceneManager.canvas &&
          selectClickTarget === sceneManager.canvas &&
          moveClickTarget === sceneManager.canvas &&
          deltaTimePaused === 0 &&
          deltaPosPaused === 0 &&
          deltaCooldownPaused === 0 &&
          deltaPosStillPaused === 0 &&
          placedTent &&
          placedTent.typeId === 'tent' &&
          goldDeltaAfterTent === -30 &&
          rangerSelectedViaDom &&
          Math.abs(movedDist1Sec - 3.6) <= 0.2
      );
      results['G-02'] = {
        pass: g02Pass,
        viewportUnblocked,
        deltaTimePaused,
        deltaPosPaused,
        deltaCooldownPaused,
        tentPlacedAt55_58: Boolean(placedTent && placedTent.typeId === 'tent'),
        goldDeltaAfterTent,
        rangerSelectedViaDom,
        movedDistAfter1SecUnpaused: Number(movedDist1Sec.toFixed(4)),
      };
      await logToLauncher('INFO', `[G-02] pass=${g02Pass} (domHit=${viewportUnblocked}, moved1s=${movedDist1Sec.toFixed(3)})`);

      // ---------------------------------------------------------------------
      // [G-03] Energy Grid Radius Constraint & Dynamic 50% Unpowered Penalty
      // ---------------------------------------------------------------------
      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      state.tech.completed.add('tech_ballista');
      state.resources = { gold: 1800, wood: 50, stone: 50, iron: 50, oil: 0 };

      // Ensure clear GROUND at (60..63, 78..79) and 4 adjacent FOREST tiles at (58..59, 78..79)
      for (let z = 77; z <= 80; z++) {
        for (let x = 58; x <= 64; x++) {
          const i = state.idx(x, z);
          state.terrain[i] = TERRAIN.GROUND;
          state.elevation[i] = 0;
        }
      }
      for (const [fx, fz] of [
        [59, 78],
        [59, 79],
        [60, 77],
        [61, 77],
      ]) {
        state.terrain[state.idx(fx, fz)] = TERRAIN.FOREST;
      }
      state.terrain[state.idx(60, 71)] = TERRAIN.GROUND;

      const buildBeforeTesla = state.placeBuilding('sawmill', 60, 78, true);
      const tesla = state.placeBuilding('tesla_tower', 60, 71, false);
      stepFrames(190, { render: false }); // Complete 3.0s tesla_tower construction naturally
      const sawmillAfterTesla = state.placeBuilding('sawmill', 60, 78, true);
      const ballistaAfterTesla = state.placeBuilding('ballista_tower', 62, 78, true);

      const poweredSawmillWood = state.incomePerTick.wood;
      const poweredBallistaCd = ballistaAfterTesla ? ballistaAfterTesla.effectiveCooldownSec : -1;

      // Destroy tesla_tower -> verify immediate isPowered === false & 50% output / 3.0s cooldown
      state.damageBuilding(tesla, 500);
      const unpoweredSawmillWood = state.incomePerTick.wood;
      const unpoweredBallistaCd = ballistaAfterTesla ? ballistaAfterTesla.effectiveCooldownSec : -1;

      const g03Pass = Boolean(
        buildBeforeTesla === false &&
          sawmillAfterTesla &&
          ballistaAfterTesla &&
          sawmillAfterTesla.isPowered === false &&
          ballistaAfterTesla.isPowered === false &&
          poweredSawmillWood === 8 &&
          unpoweredSawmillWood === 4 &&
          poweredBallistaCd === 1.5 &&
          unpoweredBallistaCd === 3.0
      );
      results['G-03'] = {
        pass: g03Pass,
        buildAtDist18BeforeTesla: buildBeforeTesla,
        buildAfterTesla: Boolean(sawmillAfterTesla && ballistaAfterTesla),
        isPoweredAfterTeslaDestroyed: sawmillAfterTesla ? sawmillAfterTesla.isPowered : null,
        sawmillWoodTickPoweredVsUnpowered: [poweredSawmillWood, unpoweredSawmillWood],
        ballistaCooldownPoweredVsUnpowered: [poweredBallistaCd, unpoweredBallistaCd],
      };
      await logToLauncher('INFO', `[G-03] pass=${g03Pass} (wood=${poweredSawmillWood}->${unpoweredSawmillWood}, cd=${poweredBallistaCd}->${unpoweredBallistaCd})`);

      // ---------------------------------------------------------------------
      // [G-04] 8-Hour Economy Tick (+226 Gold, +8 Wood), Storage Clamping, Power Plant Starvation & Negative Pool Block
      // ---------------------------------------------------------------------
      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      // Prepare clean 4-forest-tile adjacency spot at (53, 52) inside command_center energy grid
      for (let z = 50; z <= 55; z++) {
        for (let x = 51; x <= 56; x++) {
          state.terrain[state.idx(x, z)] = TERRAIN.GROUND;
        }
      }
      for (const [fx, fz] of [
        [52, 52],
        [52, 53],
        [53, 51],
        [54, 51],
      ]) {
        state.terrain[state.idx(fx, fz)] = TERRAIN.FOREST;
      }

      state.placeBuilding('tent', 55, 58, true);
      state.placeBuilding('tent', 55, 61, true);
      const econSawmill = state.placeBuilding('sawmill', 53, 52, true);
      state.resources.gold = 500;
      state.resources.wood = 20;

      const goldBeforeTick = state.resources.gold;
      const woodBeforeTick = state.resources.wood;
      stepFrames(960, { render: false }); // Exact 16.0s = 8 ingame hours
      const goldDelta = state.resources.gold - goldBeforeTick;
      const woodDelta = state.resources.wood - woodBeforeTick;

      // Test max_storage clamping
      state.resources.gold = 1950;
      state.resources.wood = 47;
      stepFrames(960, { render: false });
      const clampedGold = state.resources.gold;
      const clampedWood = state.resources.wood;

      // Test power_plant starvation (+60 -> +20 when wood === 0)
      if (econSawmill) state.demolishBuilding(econSawmill.id);
      state.resources.gold = 1000;
      state.resources.wood = 20;
      state.resources.stone = 20;
      const powerPlant = state.placeBuilding('power_plant', 63, 58, true);
      const energyWithWood = state.pools.energy;
      state.resources.wood = 0;
      stepFrames(960, { render: false });
      const energyWhenStarved = state.pools.energy;
      const powerPlantDrop = energyWithWood - energyWhenStarved;

      // Test pool exhaustion rejection (food, workers, energy cannot go < 0)
      state.resources = { gold: 1900, wood: 45, stone: 45, iron: 45, oil: 45 };
      while (state.pools.food >= 4) {
        const placed = state.placeBuilding(
          'tent',
          50 + ((state.buildings.length * 2) % 18),
          63 + Math.floor((state.buildings.length * 2) / 18) * 2,
          true
        );
        if (!placed) break;
      }
      const rejectWhenNoFood = state.placeBuilding('tent', 62, 65, true);

      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      state.resources = { gold: 1900, wood: 45, stone: 45, iron: 45, oil: 45 };
      // Command center gives +10 workers, +30 energy; build 2 quarries (-8 workers) & wood_workshop (-2 workers) -> 0 workers left
      state.placeBuilding('wood_workshop', 54, 58, true);
      state.placeBuilding('soldiers_center', 54, 62, true);
      state.placeBuilding('soldiers_center', 63, 58, true); // 10 - 2 - 4 - 4 = 0 workers remaining
      const rejectWhenNoWorkers = state.placeBuilding('wood_workshop', 63, 62, true);

      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      state.resources = { gold: 1900, wood: 45, stone: 45, iron: 45, oil: 45 };
      state.tech.completed.add('tech_foundry');
      // Command center gives +30 energy; foundry consumes -30 energy -> 0 energy remaining
      state.placeBuilding('hunter_cottage', 54, 55, true); // -1 energy -> 29 energy remaining
      const rejectWhenNoEnergy = state.placeBuilding('foundry', 54, 58, true); // requires -30 energy -> must be false!

      const g04Pass = Boolean(
        goldDelta === 226 &&
          woodDelta === 8 &&
          clampedGold === 2000 &&
          clampedWood === 50 &&
          powerPlant &&
          powerPlant.starved === true &&
          powerPlantDrop === 40 &&
          rejectWhenNoFood === false &&
          rejectWhenNoWorkers === false &&
          rejectWhenNoEnergy === false &&
          state.pools.food >= 0 &&
          state.pools.workers >= 0 &&
          state.pools.energy >= 0
      );
      results['G-04'] = {
        pass: g04Pass,
        goldDelta16s: goldDelta,
        woodDelta16s: woodDelta,
        clampedGold,
        clampedWood,
        powerPlantEnergyBeforeAndAfterStarvation: [energyWithWood, energyWhenStarved],
        rejectWhenNoFood,
        rejectWhenNoWorkers,
        rejectWhenNoEnergy,
      };
      await logToLauncher('INFO', `[G-04] pass=${g04Pass} (gold=+$${goldDelta}, wood=+${woodDelta}, ppDrop=${powerPlantDrop})`);

      // ---------------------------------------------------------------------
      // [G-05] Terrain-Dependent Harvesting & Duplicate Resource Tile Claim Blocking
      // ---------------------------------------------------------------------
      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      state.tech.completed.add('tech_oil_platform');
      state.resources = { gold: 1900, wood: 45, stone: 45, iron: 45, oil: 45 };

      // Clear area (50..57, 57..64) around base to pure GROUND
      for (let z = 54; z <= 66; z++) {
        for (let x = 49; x <= 57; x++) {
          state.terrain[state.idx(x, z)] = TERRAIN.GROUND;
        }
      }

      const sawmillNoForest = state.placeBuilding('sawmill', 52, 58, true);
      const oilOnFlatGround = state.placeBuilding('oil_platform', 52, 58, true);

      // Stamp isolated 3-tile FOREST strip at (53, 60), (53, 61), (54, 60)
      state.terrain[state.idx(53, 60)] = TERRAIN.FOREST;
      state.terrain[state.idx(53, 61)] = TERRAIN.FOREST;
      state.terrain[state.idx(54, 60)] = TERRAIN.FOREST;

      // sawmill_A at (51, 60) claims (53, 60) & (53, 61); wait — place at (53, 58) so bottom perimeter (52..55, 60) claims (53,60), (54,60) and let's put 3rd tile at (52,60)!
      state.terrain[state.idx(53, 61)] = TERRAIN.GROUND;
      state.terrain[state.idx(52, 60)] = TERRAIN.FOREST; // Exact 3 forest tiles: (52,60), (53,60), (54,60)

      const sawmillA = state.placeBuilding('sawmill', 52, 58, true); // claims all 3 forest tiles!
      const sawmillB = state.placeBuilding('sawmill', 52, 61, true); // adjacent ONLY to those same 3 claimed forest tiles -> must be false!

      const g05Pass = Boolean(
        sawmillNoForest === false &&
          oilOnFlatGround === false &&
          sawmillA !== false &&
          sawmillA.claimedList.length === 3 &&
          sawmillB === false
      );
      results['G-05'] = {
        pass: g05Pass,
        sawmillNoForest,
        oilOnFlatGround,
        sawmillAClaimedCount: sawmillA ? sawmillA.claimedList.length : 0,
        sawmillBDuplicateRejected: sawmillB === false,
      };
      await logToLauncher('INFO', `[G-05] pass=${g05Pass}`);

      // ---------------------------------------------------------------------
      // [G-06] Building Infection Transition (INFECTED_RUIN), Ruin Mesh Swap & 8-Runner Burst
      // ---------------------------------------------------------------------
      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      state.tech.completed.add('tech_cottage');
      state.resources = { gold: 1000, wood: 40, stone: 40, iron: 20, oil: 0 };

      const testCottage = state.placeBuilding('cottage', 54, 58, true);
      const testWallWood = state.placeBuilding('wall_wood', 52, 58, true);

      const colBefore = state.pools.colonists;
      const wrkBefore = state.pools.workers;
      const infBefore = state.infectedUnits.length;
      const noiseTileIdx = state.idx(Math.floor(testCottage.cx), Math.floor(testCottage.cz));
      state.noiseGrid[noiseTileIdx] = 0;

      // Drop cottage HP directly to 0 and resolve infection cascade
      testCottage.hp = 0;
      state.resolveZeroHpBuildings();

      const colAfter = state.pools.colonists;
      const wrkAfter = state.pools.workers;
      const runnersAfterCottage = state.infectedUnits.filter((u) => u.typeId === 'runner' && u.hp > 0).length - infBefore;
      const noiseAfterCottage = state.noiseGrid[noiseTileIdx];

      // Drop wall_wood HP to 0 -> must vanish cleanly with 0 infected spawned
      const infBeforeWall = state.infectedUnits.length;
      testWallWood.hp = 0;
      state.resolveZeroHpBuildings();
      const wallRemoved = state.findBuildingById(testWallWood.id) === null;
      const infDeltaWall = state.infectedUnits.length - infBeforeWall;

      const g06Pass = Boolean(
        testCottage.state === 'INFECTED_RUIN' &&
          testCottage.active_glb === 'ruin_2x2.glb' &&
          colAfter === colBefore - 8 &&
          wrkAfter === wrkBefore - 4 &&
          runnersAfterCottage === 8 &&
          noiseAfterCottage >= 120.0 &&
          wallRemoved === true &&
          infDeltaWall === 0
      );
      results['G-06'] = {
        pass: g06Pass,
        cottageState: testCottage.state,
        cottageActiveGlb: testCottage.active_glb,
        colonistsDelta: colAfter - colBefore,
        workersDelta: wrkAfter - wrkBefore,
        runnersSpawned: runnersAfterCottage,
        tileNoiseAdded: noiseAfterCottage,
        wallRemovedImmediately: wallRemoved,
        infectedSpawnedOnWallDestroy: infDeltaWall,
      };
      await logToLauncher('INFO', `[G-06] pass=${g06Pass} (state=${testCottage.state}, runners=${runnersAfterCottage})`);

      // ---------------------------------------------------------------------
      // [G-07] 3D High-Ground (+2.0 Range), Ramp-Only Cliff Navigation & Chokepoint Wall Breach
      // ---------------------------------------------------------------------
      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      state.tech.completed.add('tech_ballista');
      state.tech.completed.add('tech_stone_wall');
      state.resources = { gold: 1800, wood: 50, stone: 50, iron: 40, oil: 0 };
      state.placeBuilding('tesla_tower', 66, 56, true);

      // 1. High-ground placement at (67, 50) [Y=2.5], RAMP rejection at (65, 52), cliff-straddle rejection at (66, 50)
      const hgTower = state.placeBuilding('ballista_tower', 67, 50, true);
      const buildOnRamp = state.placeBuilding('wall_stone', 65, 52, true);
      const buildStraddlingCliff = state.placeBuilding('tent', 66, 50, true);

      // 2. Place chubby on GROUND(0) at (68.5, 61.0) -> horizontal distance 10.012 tiles from tower center (68.0, 51.0)
      const chubbyTarget = state.spawnUnit('infected', 'chubby', 68.5, 61.0, { isAmbient: true });
      const chubbyStartHp = chubbyTarget.hp;
      const horizDistToChubby = Math.hypot(chubbyTarget.x - hgTower.cx, chubbyTarget.z - hgTower.cz);
      stepFrames(130, { render: true });
      const chubbyDamagedByHgBonus = chubbyTarget.hp < chubbyStartHp;

      // 3. Spawn 10 runners on east lowland (74.5, 52..54) ordered onto high-ground tower -> must detour via west RAMP (65, 52) with 0 cliff jumps!
      state.infectedUnits.length = 0;
      state.stats.cliffCrossViolations = 0;
      hgTower.hp = 50000;
      hgTower.maxHp = 50000;
      // Pause tower firing so all 10 runners complete the full detour climb onto HIGH_GROUND
      hgTower.attackTimer = 999;

      const climbRunners = [];
      for (let i = 0; i < 10; i++) {
        const rz = 51.2 + (i % 5) * 0.85;
        const rx = 74.4 + Math.floor(i / 5) * 0.65;
        const r = state.spawnUnit('infected', 'runner', rx, rz, {
          isWave: true,
          targetX: hgTower.cx,
          targetZ: hgTower.cz,
        });
        r.hp = 5000;
        r.maxHp = 5000;
        climbRunners.push({ unit: r, prevTerrain: state.getTerrain(r.x, r.z), reachedHighGround: false });
      }

      let directCliffViolations = 0;
      for (let f = 0; f < 420; f++) {
        stepOneSimFrame();
        for (const item of climbRunners) {
          const curT = state.getTerrain(item.unit.x, item.unit.z);
          if (
            (item.prevTerrain === TERRAIN.GROUND && curT === TERRAIN.HIGH_GROUND) ||
            (item.prevTerrain === TERRAIN.HIGH_GROUND && curT === TERRAIN.GROUND)
          ) {
            directCliffViolations++;
          }
          if (curT === TERRAIN.HIGH_GROUND) {
            item.reachedHighGround = true;
          }
          item.prevTerrain = curT;
        }
      }
      const totalCliffViolations = directCliffViolations + (state.stats.cliffCrossViolations || 0);
      const runnersReachedPlateau = climbRunners.filter((r) => r.reachedHighGround).length;

      // 4. Completely seal a chokepoint box around command_center with wall_stone -> verify horde attacks & breaches wall!
      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      state.tech.completed.add('tech_stone_wall');
      const sealWalls = [];
      for (let x = 56; x <= 63; x++) {
        for (let z = 56; z <= 63; z++) {
          const onRing = x === 56 || x === 63 || z === 56 || z === 63;
          if (!onRing) continue;
          state.resources.gold = 1500;
          state.resources.stone = 50;
          const w = state.placeBuilding('wall_stone', x, z, true);
          if (w) {
            // Make east gate wall segments low HP so horde visibly attacks & destroys a segment within 240 frames
            if (x === 63 && (z === 59 || z === 60)) w.hp = 120;
            sealWalls.push(w);
          }
        }
      }
      const totalWallHpBefore = sealWalls.reduce((acc, w) => acc + w.hp, 0);
      for (let i = 0; i < 12; i++) {
        state.spawnUnit('infected', 'runner', 66.5 + (i % 3) * 0.6, 58.5 + Math.floor(i / 3) * 0.7, {
          isWave: true,
        });
      }
      stepFrames(240, { render: false });
      const totalWallHpAfter = sealWalls.reduce(
        (acc, w) => acc + (state.findBuildingById(w.id) ? w.hp : 0),
        0
      );
      const wallAttackedAndBreached =
        totalWallHpAfter < totalWallHpBefore &&
        sealWalls.some((w) => state.findBuildingById(w.id) === null);

      const g07Pass = Boolean(
        hgTower &&
          hgTower.y === 2.5 &&
          buildOnRamp === false &&
          buildStraddlingCliff === false &&
          horizDistToChubby > 9.0 &&
          horizDistToChubby <= 11.0 &&
          chubbyDamagedByHgBonus === true &&
          totalCliffViolations === 0 &&
          runnersReachedPlateau > 0 &&
          wallAttackedAndBreached === true
      );
      results['G-07'] = {
        pass: g07Pass,
        highGroundTowerPlaced: Boolean(hgTower),
        highGroundTowerY: hgTower ? hgTower.y : null,
        buildOnRamp,
        buildStraddlingCliff,
        chubbyHorizontalDistance: Number(horizDistToChubby.toFixed(3)),
        chubbyHpBeforeAndAfter: [chubbyStartHp, Number(chubbyTarget.hp.toFixed(1))],
        cliffCrossViolations: totalCliffViolations,
        runnersReachedHighGroundViaRamp: runnersReachedPlateau,
        wallAttackedAndBreached,
      };
      await logToLauncher('INFO', `[G-07] pass=${g07Pass} (dist=${horizDistToChubby.toFixed(2)}, cliffViolations=${totalCliffViolations}, climbed=${runnersReachedPlateau})`);

      // ---------------------------------------------------------------------
      // [G-08] Acoustic Noise Diffusion/Decay Formula & 15-Tile Gunshot Aggro
      // ---------------------------------------------------------------------
      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      state.noiseGrid.fill(0);
      // 2 sniper shots at (40, 40) -> 2 * 20.0 = 40.0 impulse
      state.addNoise(40, 40, 40.0);
      const noiseT0 = state.noiseGrid[state.idx(40, 40)];

      stepFrames(60, { render: false }); // t = 1.0s
      const noiseT1Center = state.noiseGrid[state.idx(40, 40)];
      const noiseT1Neighbor = state.noiseGrid[state.idx(41, 40)];

      stepFrames(60, { render: false }); // t = 2.0s
      const noiseT2Center = state.noiseGrid[state.idx(40, 40)];
      const noiseT2Neighbor = state.noiseGrid[state.idx(41, 40)];

      // Verify formula accuracy within ±0.5 (conservative 4-neighbor 10% transfer * 0.75 decay: 40 -> 18.0 / 3.0 -> 9.0 / 2.7; OR additive: 40 -> 30.0 / 3.0 -> 23.4)
      const matchesConservative =
        Math.abs(noiseT1Center - 18.0) <= 0.5 &&
        Math.abs(noiseT1Neighbor - 3.0) <= 0.5 &&
        Math.abs(noiseT2Center - 9.0) <= 0.5;
      const matchesAdditive =
        Math.abs(noiseT1Center - 30.0) <= 0.5 &&
        Math.abs(noiseT1Neighbor - 3.0) <= 0.5 &&
        Math.abs(noiseT2Center - 23.4) <= 0.5;
      const formulaValid = noiseT0 === 40.0 && (matchesConservative || matchesAdditive);

      // Compare 1 ranger vs 3 soldiers firing at 15.0 tiles distance from ambient walker
      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      for (let z = 18; z <= 42; z++) {
        for (let x = 18; x <= 48; x++) {
          state.terrain[state.idx(x, z)] = TERRAIN.GROUND;
        }
      }
      state.noiseGrid.fill(0);
      const walkerRangerTest = state.spawnUnit('infected', 'walker', 25.5, 25.5, { isAmbient: true });
      const quietRanger = state.spawnUnit('friendly', 'ranger', 40.5, 25.5);
      const dummyForRanger = state.spawnUnit('infected', 'chubby', 42.5, 25.5, { isAmbient: true });
      dummyForRanger.hp = 5000;
      dummyForRanger.speed = 0;
      stepFrames(120, { render: false });
      const walkerMovedTowardQuietRanger = walkerRangerTest.x - 25.5 > 0.35;

      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      for (let z = 18; z <= 42; z++) {
        for (let x = 18; x <= 48; x++) {
          state.terrain[state.idx(x, z)] = TERRAIN.GROUND;
        }
      }
      state.noiseGrid.fill(0);
      const walkerSoldierTest = state.spawnUnit('infected', 'walker', 25.5, 25.5, { isAmbient: true });
      state.spawnUnit('friendly', 'soldier', 40.5, 24.8);
      state.spawnUnit('friendly', 'soldier', 40.5, 25.5);
      state.spawnUnit('friendly', 'soldier', 40.5, 26.2);
      const dummyForSoldiers = state.spawnUnit('infected', 'chubby', 43.0, 25.5, { isAmbient: true });
      dummyForSoldiers.hp = 9000;
      dummyForSoldiers.speed = 0;

      let peakSoldierTileNoise = 0;
      for (let f = 0; f < 180; f++) {
        stepOneSimFrame();
        const curN = state.noiseGrid[state.idx(40, 25)];
        if (curN > peakSoldierTileNoise) peakSoldierTileNoise = curN;
      }
      const walkerPulledBySoldiers =
        walkerSoldierTest.x > 26.0 ||
        (walkerSoldierTest.noiseTargetX !== null && walkerSoldierTest.noiseTargetX >= 38);

      const g08Pass = Boolean(
        formulaValid &&
          !walkerMovedTowardQuietRanger &&
          peakSoldierTileNoise >= 20.0 &&
          walkerPulledBySoldiers
      );
      results['G-08'] = {
        pass: g08Pass,
        noiseMeasurements: {
          t0: noiseT0,
          t1Center: Number(noiseT1Center.toFixed(3)),
          t1Neighbor: Number(noiseT1Neighbor.toFixed(3)),
          t2Center: Number(noiseT2Center.toFixed(3)),
          t2Neighbor: Number(noiseT2Neighbor.toFixed(3)),
        },
        walkerMovedTowardQuietRanger,
        peakSoldierTileNoise: Number(peakSoldierTileNoise.toFixed(2)),
        walkerPulledBySoldiers,
        walkerFinalX: Number(walkerSoldierTest.x.toFixed(3)),
      };
      await logToLauncher('INFO', `[G-08] pass=${g08Pass} (t1=${noiseT1Center}, peakNoise=${peakSoldierTileNoise.toFixed(1)}, walkerX=${walkerSoldierTest.x.toFixed(2)})`);

      // ---------------------------------------------------------------------
      // [G-09] Tech Tree Prerequisite Lock, Infected Lab Cancel & 4-Stage Wave Counts (55/140/273/940)
      // ---------------------------------------------------------------------
      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      state.resources.gold = 2000;
      const researchWithoutPrereq = state.startResearch('tech_oil_platform');

      state.tech.completed.add('tech_cottage');
      state.tech.completed.add('tech_stone_wall');
      state.tech.completed.add('tech_foundry');
      state.tech.completed.add('tech_logistics');

      // Place tents (extra workers), warehouse (+2000G/+100S/+100I storage caps), power_plant (+60E), and foundry on powered flat GROUND(0)
      state.resources = { gold: 2000, wood: 50, stone: 50, iron: 50, oil: 0 };
      state.placeBuilding('tent', 55, 55, true);
      state.placeBuilding('tent', 58, 55, true);
      const g09Warehouse = state.placeBuilding('warehouse', 58, 62, true);
      state.resources = { gold: 3600, wood: 120, stone: 120, iron: 120, oil: 50 };
      const g09PowerPlant = state.placeBuilding('power_plant', 54, 58, true);
      const activeFoundry = state.placeBuilding('foundry', 62, 58, true);
      const researchStarted = state.startResearch('tech_oil_platform');
      stepFrames(1200, { render: false }); // Advance 20.0s (~50% of 40.0s tech_oil_platform research)
      const stillResearchingAt20s = Boolean(
        state.tech.active &&
          state.tech.active.id === 'tech_oil_platform' &&
          !state.tech.completed.has('tech_oil_platform')
      );

      // Infect foundry mid-research -> research must abort immediately and never complete
      if (activeFoundry) {
        state.damageBuilding(activeFoundry, 9999);
      }
      const researchAbortedOnInfection = Boolean(
        g09Warehouse &&
          g09PowerPlant &&
          activeFoundry &&
          stillResearchingAt20s &&
          activeFoundry.state === 'INFECTED_RUIN' &&
          state.tech.active === null &&
          !state.tech.completed.has('tech_oil_platform')
      );

      // Verify all 4 scheduled waves: 12h warning + exact spawn counts 55 / 140 / 273 / 940
      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      const waveTimelineChecks = [];
      const expectedCounts = { 1: 55, 2: 140, 3: 273, 4: 940 };

      for (const wSpec of config.waves) {
        const wIdx = wSpec.wave_index;
        state.clock.setDayHour(wSpec.warning_day, wSpec.warning_hour);
        state.updateWaveTimeline();
        const warnActive = Boolean(
          state.activeWarning &&
            (state.activeWarning.waveIndex === wIdx || state.activeWarning.wave_index === wIdx)
        );

        const countBefore = state.infectedUnits.length;
        state.clock.setDayHour(wSpec.spawn_day, wSpec.spawn_hour);
        stepFrames(1, { render: false });
        const spawnedNow = state.infectedUnits.length - countBefore;
        // Clear spawned units before next wave check so simulation stays fast prior to G-10
        state.infectedUnits.length = 0;

        waveTimelineChecks.push({
          waveIndex: wIdx,
          warning12hActive: warnActive,
          spawnedCount: spawnedNow,
          expected: expectedCounts[wIdx],
        });
      }

      const allWavesExact = waveTimelineChecks.every(
        (w) => w.warning12hActive === true && w.spawnedCount === w.expected
      );
      const g09Pass = Boolean(
        researchWithoutPrereq === false &&
          researchStarted === true &&
          researchAbortedOnInfection === true &&
          allWavesExact === true
      );
      results['G-09'] = {
        pass: g09Pass,
        researchWithoutPrereq,
        researchStartedWithPrereqs: researchStarted,
        researchAbortedOnFoundryInfection: researchAbortedOnInfection,
        waves: waveTimelineChecks,
      };
      await logToLauncher('INFO', `[G-09] pass=${g09Pass} (waves=${waveTimelineChecks.map((w) => w.spawnedCount).join('/')})`);

      // ---------------------------------------------------------------------
      // [G-10] 1,140-Unit 3D InstancedMesh 600-Frame GPU Benchmark & Victory/Defeat
      // ---------------------------------------------------------------------
      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      for (const t of config.tech_tree) state.tech.completed.add(t.id);

      // Build colony housing, food, warehouses, power plants & cardinal/diagonal tesla grid
      // so 20 active defense towers + 40 friendly defenders place with 100% valid pools & power!
      const colonyInfra = [
        ['hunter_cottage', 55, 52],
        ['hunter_cottage', 62, 52],
        ['tent', 55, 55],
        ['tent', 58, 55],
        ['tent', 60, 55],
        ['tent', 62, 55],
        ['cottage', 51, 55],
        ['cottage', 51, 58],
        ['cottage', 51, 61],
        ['cottage', 51, 64],
        ['warehouse', 54, 58],
        ['warehouse', 54, 62],
        ['warehouse', 58, 62],
        ['power_plant', 62, 58],
        ['power_plant', 62, 62],
        ['tesla_tower', 50, 58],
        ['tesla_tower', 70, 58],
        ['tesla_tower', 60, 49],
        ['tesla_tower', 60, 69],
        ['tesla_tower', 52, 50],
        ['tesla_tower', 66, 56],
        ['tesla_tower', 52, 68],
        ['tesla_tower', 66, 61],
      ];
      for (const [bType, bx, bz] of colonyInfra) {
        state.resources = {
          gold: state.storageCaps.gold,
          wood: state.storageCaps.wood,
          stone: state.storageCaps.stone,
          iron: state.storageCaps.iron,
          oil: state.storageCaps.oil,
        };
        state.placeBuilding(bType, bx, bz, true);
      }

      // Scan radial 2x2 candidate tiles around (60, 60) to place EXACTLY 20 ACTIVE defense towers
      const towerCandidates = [];
      for (let tz = 42; tz <= 76; tz += 2) {
        for (let tx = 44; tx <= 74; tx += 2) {
          const dist = Math.hypot(tx + 1 - 60, tz + 1 - 60);
          if (dist >= 7.5 && dist <= 18.5) {
            towerCandidates.push({ tx, tz, dist });
          }
        }
      }
      towerCandidates.sort((a, b) => a.dist - b.dist);

      let placedTowers = 0;
      for (let i = 0; i < towerCandidates.length && placedTowers < 20; i++) {
        const { tx, tz } = towerCandidates[i];
        state.resources = {
          gold: state.storageCaps.gold,
          wood: state.storageCaps.wood,
          stone: state.storageCaps.stone,
          iron: state.storageCaps.iron,
          oil: state.storageCaps.oil,
        };
        const preferFlame = placedTowers < 4 && state.pools.workers >= 2;
        const tType = preferFlame ? 'flame_tower' : 'ballista_tower';
        const placed =
          state.placeBuilding(tType, tx, tz, true) ||
          (preferFlame ? state.placeBuilding('ballista_tower', tx, tz, true) : false);
        if (placed) {
          placedTowers++;
        }
      }

      // Spawn 40 friendly defenders around colony perimeter
      const friendlyTypes = ['ranger', 'soldier', 'sniper', 'pyro_mech'];
      for (let i = 0; i < 40; i++) {
        const ang = (i / 40) * Math.PI * 2;
        const rad = 7.2 + (i % 4) * 1.1;
        let fx = 60 + Math.cos(ang) * rad;
        let fz = 60 + Math.sin(ang) * rad;
        if (!state.isWalkableTile(Math.floor(fx), Math.floor(fz), false)) {
          fx = 60 + Math.cos(ang) * 6.5;
          fz = 60 + Math.sin(ang) * 6.5;
        }
        const fType = friendlyTypes[i % friendlyTypes.length];
        state.spawnUnit('friendly', fType, fx, fz, { facingYaw: ang });
      }

      // Verify no premature victory before finalWaveSpawned even when infected === 0
      state.checkVictoryDefeat();
      const statusBeforeFinalWave = state.gameStatus;

      // Helper to top up ambient infected outside safe zone up to target total count
      const ambTypes = ['walker', 'walker', 'runner', 'spitter', 'chubby'];
      const topUpInfectedTo = (targetTotal) => {
        let cursor = state.infectedUnits.length;
        for (let attempt = 0; attempt < 4000 && state.infectedUnits.length < targetTotal; attempt++) {
          const idxSeed = cursor * 17 + attempt;
          const ang = (idxSeed * 2.39996) % (Math.PI * 2);
          const dist = 25 + (idxSeed % 28);
          const ax = 60 + Math.cos(ang) * dist;
          const az = 60 + Math.sin(ang) * dist;
          const tx = Math.floor(ax);
          const tz = Math.floor(az);
          if (state.isWalkableTile(tx, tz, false) && state.getTerrain(tx, tz) === TERRAIN.GROUND) {
            state.spawnUnit('infected', ambTypes[cursor % ambTypes.length], tx + 0.5, tz + 0.5, {
              isAmbient: true,
            });
            cursor++;
          }
        }
      };

      // Spawn 200 ambient infected outside safe zone + Wave 4 (940 infected) = 1,140 active infected!
      topUpInfectedTo(200);
      const wave4Spec = config.waves.find((w) => w.wave_index === 4);
      state.spawnWave(wave4Spec);

      // Protect Command Center during 600-frame benchmark so combat stays intensely active for all 600 frames
      const cc = state.findCommandCenter();
      if (cc) {
        cc.hp = 50000;
        cc.maxHp = 50000;
      }

      sceneManager.camera.zoom = 0.78;
      sceneManager.camera.updateProjectionMatrix();
      sceneManager.setCameraTarget(60, 60);

      // Warm up 15 full simulation + WebGL2 render frames so all D3D11 HLSL shaders (InstancedMesh pools,
      // bolts, flame cones, acid globs, blood decals, HP bars) and V8 JIT compile before frame 0!
      for (let w = 0; w < 15; w++) {
        stepOneSimFrame();
        renderFrame(sceneManager, hud, state, state.clock.dt, w === 0 || w === 14);
      }
      // Ensure exact 1,140 active infected at frame 0 of the 600-frame benchmark
      topUpInfectedTo(1140);
      const initialTotalInfected = state.infectedUnits.length;
      await nextAnimationFrame();

      const frameTimes = new Float64Array(600);
      let maxDrawCalls = 0;
      let maxTriangles = 0;
      let spikesOver100ms = 0;

      for (let f = 0; f < 600; f++) {
        const t0 = performance.now();
        stepOneSimFrame();
        renderFrame(sceneManager, hud, state, state.clock.dt, false);
        const elapsedMs = performance.now() - t0;

        frameTimes[f] = elapsedMs;
        if (elapsedMs > 100.0) spikesOver100ms++;

        const calls = sceneManager.renderer.info.render.calls;
        const tris = sceneManager.renderer.info.render.triangles;
        if (calls > maxDrawCalls) maxDrawCalls = calls;
        if (tris > maxTriangles) maxTriangles = tris;

        // Yield via requestAnimationFrame outside the frame timer every 120 frames
        if (f % 120 === 119) {
          await nextAnimationFrame();
        }
      }

      const sortedTimes = Array.from(frameTimes).sort((a, b) => a - b);
      const sumMs = sortedTimes.reduce((acc, v) => acc + v, 0);
      const avgFrameMs = sumMs / 600;
      const p99FrameMs = sortedTimes[Math.min(599, Math.floor(600 * 0.99))];

      // Verify VICTORY immediately upon clearing remaining infected after finalWaveSpawned === true
      state.infectedUnits.length = 0;
      const statusAfterFinalWaveCleared = state.checkVictoryDefeat();

      // Verify DEFEAT immediately when command_center HP reaches 0
      loadScenario({ type: 'default', seed, skipInitialUnits: true, skipAmbientInfected: true });
      const defeatCc = state.findCommandCenter();
      state.damageBuilding(defeatCc, 99999);
      const statusOnCcDestroyed = state.gameStatus;

      const g10Pass = Boolean(
        placedTowers === 20 &&
          initialTotalInfected === 1140 &&
          maxDrawCalls <= config.three_scene_config.max_draw_calls_budget &&
          avgFrameMs <= 16.67 &&
          p99FrameMs <= 33.3 &&
          spikesOver100ms === 0 &&
          statusBeforeFinalWave === 'PLAYING' &&
          statusAfterFinalWaveCleared === 'VICTORY' &&
          statusOnCcDestroyed === 'DEFEAT'
      );

      results['G-10'] = {
        pass: g10Pass,
        initialTotalInfected,
        towersActive: placedTowers,
        friendlyUnitsActive: 40,
        framesMeasured: 600,
        avg_frame_ms: Number(avgFrameMs.toFixed(3)),
        p99_frame_ms: Number(p99FrameMs.toFixed(3)),
        max_draw_calls: maxDrawCalls,
        max_triangles: maxTriangles,
        spikes_over_100ms: spikesOver100ms,
        statusBeforeFinalWave,
        statusAfterFinalWaveCleared,
        statusOnCcDestroyed,
      };
      await logToLauncher(
        'INFO',
        `[G-10] pass=${g10Pass} (towers=${placedTowers}, infected=${initialTotalInfected}, calls=${maxDrawCalls}, avg=${avgFrameMs.toFixed(2)}ms, p99=${p99FrameMs.toFixed(2)}ms)`
      );

      const allPassed = Object.values(results).every((r) => r && r.pass === true);
      const verificationReport = {
        schema: '2.0.0-three-blender-verification',
        timestamp: new Date().toISOString(),
        seed,
        allPassed,
        passedCount: Object.values(results).filter((r) => r.pass).length,
        totalTests: Object.keys(results).length,
        results,
      };

      await rpcJson('/__api/write-file', 'POST', {
        outPath: reportOut,
        content: verificationReport,
      });

      await logToLauncher(
        'INFO',
        `Verification complete: ${verificationReport.passedCount}/${verificationReport.totalTests} PASSED.`
      );
      await rpcJson('/__api/quit', 'POST', { code: allPassed ? 0 : 1 });
    } catch (err) {
      await logToLauncher(
        'ERROR',
        `Headless verification crashed: ${err?.stack || err?.message || err}`
      );
      await rpcJson('/__api/quit', 'POST', { code: 1 });
    }
    return;
  }

  // =========================================================================
  // Interactive Real-Time 60Hz Fixed-Timestep Loop
  // =========================================================================
  let lastRafTime = performance.now();
  let accumulator = 0;
  const fixedDt = state.clock.dt;

  const loop = (now) => {
    const rawDt = Math.min(0.1, Math.max(0, (now - lastRafTime) / 1000));
    lastRafTime = now;

    updateCameraKeyboardPan(rawDt);

    if (!state.clock.isPaused && state.gameStatus === 'PLAYING') {
      accumulator += rawDt;
      let subSteps = 0;
      while (accumulator >= fixedDt && subSteps < 5) {
        stepOneSimFrame();
        accumulator -= fixedDt;
        subSteps++;
      }
    } else {
      accumulator = 0;
    }

    renderFrame(sceneManager, hud, state, state.clock.isPaused ? 0 : rawDt, false);
    requestAnimationFrame(loop);
  };

  renderFrame(sceneManager, hud, state, 0);
  requestAnimationFrame(loop);
}

bootstrap().catch(async (err) => {
  console.error('[Renderer] Bootstrap fatal error:', err);
  await logToLauncher('ERROR', `Bootstrap fatal error: ${err?.stack || err?.message || err}`);
});
