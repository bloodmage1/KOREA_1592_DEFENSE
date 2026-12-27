// src/combat/waves.js — Ambient Horde Seeding, 4-Stage Wave Director & Victory/Defeat Evaluator

import { getSmoothElevation } from '../ai/elevation.js';

const TERRAIN_GROUND = 0;
const TERRAIN_STONE_VEIN = 4;
const TERRAIN_IRON_VEIN = 5;
const TERRAIN_OIL_POOL = 6;

function getGridWidth(state) {
  return state.gridWidth || state.width || state.config.world_config.grid_width;
}

function getGridHeight(state) {
  return state.gridHeight || state.height || state.config.world_config.grid_height;
}

function nextRandom(state) {
  if (typeof state.rng === 'function') {
    return state.rng();
  }
  if (state.rng && typeof state.rng.next === 'function') {
    return state.rng.next();
  }
  // Deterministic Mulberry32 fallback seeded from layout.json seed
  if (state._fallbackSeed === undefined) {
    state._fallbackSeed = (Number(state.seed ?? state.config.terrain_generation.seed) >>> 0) || 1;
  }
  let a = (state._fallbackSeed = (state._fallbackSeed + 0x6d2b79f5) | 0);
  let t = Math.imul(a ^ (a >>> 15), 1 | a);
  t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}

function isFlatUnoccupiedTile(state, tx, tz, w, h) {
  if (tx < 1 || tx >= w - 1 || tz < 1 || tz >= h - 1) return false;
  const idx = tz * w + tx;
  const code = state.terrain[idx];
  if (
    code !== TERRAIN_GROUND &&
    code !== TERRAIN_STONE_VEIN &&
    code !== TERRAIN_IRON_VEIN &&
    code !== TERRAIN_OIL_POOL
  ) {
    return false;
  }
  if (state.occupancy && state.occupancy[idx] !== 0) {
    return false;
  }
  return true;
}

function createInfectedInstance(state, typeId, x, z, isWave, yaw) {
  const center = state.config.world_config.command_center_spawn;
  if (typeof state.spawnUnit === 'function') {
    const u = state.spawnUnit('infected', typeId, x, z, {
      isWave,
      isAmbient: !isWave,
      state: isWave ? 'WAVE_ADVANCE' : 'IDLE',
      targetX: isWave ? center.x : undefined,
      targetZ: isWave ? center.z : undefined,
      facingYaw: yaw,
    });
    u.isWave = Boolean(isWave);
    u.isAmbient = !isWave;
    u.facingAngle = yaw;
    u.rotY = yaw;
    if (!isWave) {
      u.targetX = undefined;
      u.targetZ = undefined;
    }
    return u;
  }

  const spec = state.config.units.infected[typeId];
  const wy = getSmoothElevation(state, x, z);
  const id = state.nextEntityId ? state.nextEntityId++ : Date.now();
  const unit = {
    id,
    side: 'infected',
    type: typeId,
    typeId,
    name: spec.name,
    glb: spec.glb,
    x,
    y: wy,
    z,
    vx: 0,
    vz: 0,
    facingYaw: yaw,
    facingAngle: yaw,
    rotY: yaw,
    hp: spec.hp,
    maxHp: spec.hp,
    armor: spec.armor || 0,
    speed: spec.speed_tiles_per_sec,
    damage: spec.damage,
    cooldownSec: spec.cooldown_sec,
    attackTimer: 0,
    range: spec.range,
    aoeRadius: spec.aoe_radius || 0,
    aggroRange: spec.aggro_range || 7.0,
    noiseListenRadius: spec.noise_listen_radius || 18.0,
    radius: spec.radius || 0.28,
    order: 'IDLE',
    state: isWave ? 'WAVE_ADVANCE' : 'IDLE',
    targetX: isWave ? center.x : undefined,
    targetZ: isWave ? center.z : undefined,
    noiseTargetX: null,
    noiseTargetZ: null,
    isAmbient: !isWave,
    isWave: Boolean(isWave),
    animState: 'IDLE',
    animPhase: 0,
    attackFlashTimer: 0,
  };

  const list = state.infectedUnits || state.infected;
  if (Array.isArray(list)) {
    list.push(unit);
  }
  return unit;
}

function ensureWaveState(state) {
  if (!state.waveState) {
    state.waveState = {
      spawnedWaves: new Set(),
      activeWarning: null,
      finalWaveSpawned: false,
      spawnedCounts: {},
    };
  }
  if (!(state.waveState.spawnedWaves instanceof Set)) {
    state.waveState.spawnedWaves = new Set(state.waveState.spawnedWaves || []);
  }
  if (!state.waveState.spawnedCounts) {
    state.waveState.spawnedCounts = {};
  }
  return state.waveState;
}

/**
 * Spawns exact ring counts of ambient infected from layout.json ambient_spawns
 * strictly outside safe_zone_radius (22) on walkable flat tiles.
 */
export function spawnAmbientInfected(state) {
  const w = getGridWidth(state);
  const h = getGridHeight(state);
  const tg = state.config.terrain_generation;
  const center = state.config.world_config.command_center_spawn;
  const safeRadius = tg.safe_zone_radius;
  const rings = state.config.ambient_spawns || [];

  let totalSpawned = 0;

  for (let rIdx = 0; rIdx < rings.length; rIdx++) {
    const ring = rings[rIdx];
    const minDist = Math.max(ring.ring_min_dist, safeRadius + 0.5);
    const maxDist = ring.ring_max_dist;

    // Collect all valid flat walkable unoccupied tiles strictly inside [minDist, maxDist] and > safeRadius
    const validTiles = [];
    for (let tz = 2; tz < h - 2; tz++) {
      for (let tx = 2; tx < w - 2; tx++) {
        if (!isFlatUnoccupiedTile(state, tx, tz, w, h)) continue;
        const dist = Math.hypot(tx + 0.5 - center.x, tz + 0.5 - center.z);
        if (dist > safeRadius && dist >= minDist && dist <= maxDist) {
          validTiles.push({ tx, tz });
        }
      }
    }

    if (validTiles.length === 0) continue;

    const counts = ring.counts || {};
    for (const [unitType, count] of Object.entries(counts)) {
      for (let i = 0; i < count; i++) {
        const pickIdx = Math.floor(nextRandom(state) * validTiles.length);
        const tile = validTiles[pickIdx];
        const jx = (nextRandom(state) - 0.5) * 0.44;
        const jz = (nextRandom(state) - 0.5) * 0.44;
        const yaw = nextRandom(state) * Math.PI * 2;
        createInfectedInstance(state, unitType, tile.tx + 0.5 + jx, tile.tz + 0.5 + jz, false, yaw);
        totalSpawned++;
      }
    }
  }

  return totalSpawned;
}

/**
 * Spawns a scheduled wave by waveIndex (1..4 matching layout.json wave_index, withexact counts 55 / 140 / 273 / 940),
 * marks u.isWave = true, and sets state.waveState.finalWaveSpawned = true on Wave 4.
 */
export function spawnWaveByIndex(state, waveIndex) {
  const waves = state.config.waves || [];
  let waveDef = waves.find((wv) => wv.wave_index === waveIndex);
  if (!waveDef && waveIndex >= 0 && waveIndex < waves.length) {
    waveDef = waves[waveIndex];
  }
  if (!waveDef) return 0;

  const ws = ensureWaveState(state);
  ws.spawnedWaves.add(waveDef.wave_index);
  const lastWaveIdx = waves.length > 0 ? waves[waves.length - 1].wave_index : 4;
  if (waveDef.is_final_wave || waveDef.wave_index === lastWaveIdx) {
    ws.finalWaveSpawned = true;
  }

  const w = getGridWidth(state);
  const h = getGridHeight(state);
  const edgeConfigs = state.config.terrain_generation.wave_spawn_edges || {};
  const center = state.config.world_config.command_center_spawn;
  const comp = waveDef.composition_per_edge || {};

  let totalSpawned = 0;

  for (let eIdx = 0; eIdx < waveDef.edges.length; eIdx++) {
    const edgeName = waveDef.edges[eIdx];
    const edgeCfg = edgeConfigs[edgeName];
    const ex = edgeCfg.x;
    const ez = edgeCfg.z;
    const spread = edgeCfg.spread_radius || 6;

    const spots = [];
    for (let rad = 0; rad <= spread + 8 && spots.length < 180; rad++) {
      for (let tz = ez - rad; tz <= ez + rad; tz++) {
        for (let tx = ex - rad; tx <= ex + rad; tx++) {
          if (Math.max(Math.abs(tx - ex), Math.abs(tz - ez)) !== rad) continue;
          if (isFlatUnoccupiedTile(state, tx, tz, w, h)) {
            spots.push({ tx, tz });
          }
        }
      }
    }
    if (spots.length === 0) {
      spots.push({
        tx: Math.max(1, Math.min(w - 2, ex)),
        tz: Math.max(1, Math.min(h - 2, ez)),
      });
    }

    let edgeSerial = 0;
    for (const [unitType, count] of Object.entries(comp)) {
      for (let i = 0; i < count; i++) {
        const spot = spots[edgeSerial % spots.length];
        const lap = Math.floor(edgeSerial / spots.length);
        const goldenAngle = (edgeSerial * 2.39996323) % (Math.PI * 2);
        const jitterR = Math.min(0.36, 0.08 + (lap % 4) * 0.08);
        const sx = spot.tx + 0.5 + Math.cos(goldenAngle) * jitterR;
        const sz = spot.tz + 0.5 + Math.sin(goldenAngle) * jitterR;
        const yaw = Math.atan2(center.x - sx, center.z - sz);

        createInfectedInstance(state, unitType, sx, sz, true, yaw);
        edgeSerial++;
        totalSpawned++;
      }
    }
  }

  ws.spawnedCounts[waveDef.wave_index] = totalSpawned;

  if (Array.isArray(state.audioEvents)) {
    state.audioEvents.push({ type: 'infection', x: center.x, z: center.z });
  }

  return totalSpawned;
}

function getCurrentTotalHours(state) {
  const hoursPerDay = state.config.world_config.hours_per_day || 24;
  if (state.clock && typeof state.clock.totalHours === 'number') {
    return state.clock.totalHours;
  }
  if (state.clock && typeof state.clock.day === 'number') {
    return (state.clock.day - 1) * hoursPerDay + (state.clock.hour || 0);
  }
  if (typeof state.day === 'number') {
    return (state.day - 1) * hoursPerDay + (state.hour || 0);
  }
  const secPerHour = state.config.world_config.seconds_per_ingame_hour || 2.0;
  const elapsed = state.ingameTimeElapsed || state.simTime || 0;
  return elapsed / secPerHour;
}

function evaluateVictoryDefeatFallback(state) {
  if (typeof state.checkVictoryDefeat === 'function') {
    return state.checkVictoryDefeat();
  }
  if (state.gameStatus !== 'PLAYING') return state.gameStatus;

  const buildings = state.buildings || [];
  let ccAlive = false;
  for (let i = 0; i < buildings.length; i++) {
    const b = buildings[i];
    if (b && !b._removed && (b.typeId === 'command_center' || b.type === 'command_center') && b.hp > 0) {
      ccAlive = true;
      break;
    }
  }
  if (!ccAlive) {
    state.gameStatus = 'DEFEAT';
    return state.gameStatus;
  }

  if (state.waveState && state.waveState.finalWaveSpawned) {
    const list = state.infectedUnits || state.infected || [];
    let anyAlive = false;
    for (let i = 0; i < list.length; i++) {
      if (list[i] && list[i].hp > 0) {
        anyAlive = true;
        break;
      }
    }
    if (!anyAlive) {
      state.gameStatus = 'VICTORY';
    }
  }
  return state.gameStatus;
}

/**
 * Updates wave warning banner 12 ingame hours before each scheduled wave, spawns waves
 * at exact spawn_day / spawn_hour, and evaluates Victory/Defeat state.
 */
export function tickWaves(state) {
  if (!state || state.gameStatus !== 'PLAYING') return;

  const ws = ensureWaveState(state);
  const hoursPerDay = state.config.world_config.hours_per_day || 24;
  const visibleHoursBefore =
    state.config.ui_layout?.wave_warning_banner?.visible_hours_before_wave ?? 12;
  const waves = state.config.waves || [];
  const nowHours = getCurrentTotalHours(state);

  let activeWarning = null;

  for (let i = 0; i < waves.length; i++) {
    const wv = waves[i];
    const wIdx = wv.wave_index;
    if (ws.spawnedWaves.has(wIdx)) continue;

    const spawnHours = (wv.spawn_day - 1) * hoursPerDay + wv.spawn_hour;
    const warnHours =
      wv.warning_day !== undefined
        ? (wv.warning_day - 1) * hoursPerDay + (wv.warning_hour || 0)
        : spawnHours - visibleHoursBefore;

    if (nowHours + 1e-6 >= spawnHours) {
      spawnWaveByIndex(state, wIdx);
    } else if (nowHours + 1e-6 >= warnHours) {
      if (!activeWarning) {
        activeWarning = {
          waveIndex: wIdx,
          wave_index: wIdx,
          edges: wv.edges.slice(),
          hoursRemaining: Math.max(0, Number((spawnHours - nowHours).toFixed(2))),
          spawnDay: wv.spawn_day,
          spawnHour: wv.spawn_hour,
          isFinalWave: Boolean(wv.is_final_wave),
        };
      }
    }
  }

  ws.activeWarning = activeWarning;
  evaluateVictoryDefeatFallback(state);
}
