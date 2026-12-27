// src/combat/infection.js — Imjin War (1592) Arson & Pillage Collapse (방화·약탈 함락 -> INFECTED_RUIN Cascade)

import { getSmoothElevation } from '../ai/elevation.js';
import { addNoise } from '../ai/noise.js';

const TERRAIN_WATER = 1;
const TERRAIN_ROCK = 2;
const TERRAIN_FOREST = 3;
const TERRAIN_HIGH_GROUND = 7;

function getGridWidth(state) {
  return state.gridWidth || state.width || state.config.world_config.grid_width;
}

function getGridHeight(state) {
  return state.gridHeight || state.height || state.config.world_config.grid_height;
}

function releaseClaimedTiles(state, building) {
  const list = building.claimedList;
  if (!Array.isArray(list) || list.length === 0 || !state.claimedTiles) {
    building.claimedList = [];
    return;
  }

  if (state.claimedTiles instanceof Set) {
    for (let i = 0; i < list.length; i++) {
      state.claimedTiles.delete(list[i]);
    }
  } else {
    for (let i = 0; i < list.length; i++) {
      const tileIdx = list[i];
      if (tileIdx >= 0 && tileIdx < state.claimedTiles.length) {
        if (state.claimedTiles[tileIdx] === building.id || state.claimedTiles[tileIdx] !== 0) {
          state.claimedTiles[tileIdx] = 0;
        }
      }
    }
  }
  building.claimedList = [];
}

function clearBuildingOccupancy(state, building, bw, bh) {
  if (!state.occupancy) return;
  const w = getGridWidth(state);
  const h = getGridHeight(state);
  const bx = Math.floor(building.x);
  const bz = Math.floor(building.z);

  for (let z = bz; z < bz + bh; z++) {
    if (z < 0 || z >= h) continue;
    const rowOff = z * w;
    for (let x = bx; x < bx + bw; x++) {
      if (x < 0 || x >= w) continue;
      const idx = rowOff + x;
      if (state.occupancy[idx] === building.id || building.id === undefined) {
        state.occupancy[idx] = 0;
      }
    }
  }
}

function collectAdjacentSameElevationFreeTiles(state, building, bw, bh) {
  const w = getGridWidth(state);
  const h = getGridHeight(state);
  const bx = Math.floor(building.x);
  const bz = Math.floor(building.z);
  const bElev = getSmoothElevation(state, building.cx, building.cz);
  const bIsHigh = bElev >= 2.0;

  const candidates = [];

  for (let ring = 1; ring <= 3 && candidates.length === 0; ring++) {
    for (let z = bz - ring; z < bz + bh + ring; z++) {
      if (z < 0 || z >= h) continue;
      for (let x = bx - ring; x < bx + bw + ring; x++) {
        if (x < 0 || x >= w) continue;
        if (x >= bx && x < bx + bw && z >= bz && z < bz + bh) continue;

        const idx = z * w + x;
        const t = state.terrain[idx];
        if (t === TERRAIN_WATER || t === TERRAIN_ROCK || t === TERRAIN_FOREST) continue;
        if (state.occupancy && state.occupancy[idx] !== 0) continue;

        const tileIsHigh = t === TERRAIN_HIGH_GROUND || getSmoothElevation(state, x + 0.5, z + 0.5) >= 2.0;
        if (tileIsHigh === bIsHigh) {
          candidates.push({ tx: x, tz: z });
        }
      }
    }
  }

  // Fallback if completely walled-in: allow any walkable same-elevation perimeter tile
  if (candidates.length === 0) {
    for (let z = bz - 1; z <= bz + bh; z++) {
      if (z < 0 || z >= h) continue;
      for (let x = bx - 1; x <= bx + bw; x++) {
        if (x < 0 || x >= w) continue;
        if (x >= bx && x < bx + bw && z >= bz && z < bz + bh) continue;
        const idx = z * w + x;
        const t = state.terrain[idx];
        if (t === TERRAIN_WATER || t === TERRAIN_ROCK || t === TERRAIN_FOREST) continue;
        const tileIsHigh = t === TERRAIN_HIGH_GROUND || getSmoothElevation(state, x + 0.5, z + 0.5) >= 2.0;
        if (tileIsHigh === bIsHigh) {
          candidates.push({ tx: x, tz: z });
        }
      }
    }
  }

  return candidates;
}

function spawnRunnerOnInfection(state, sx, sz, yaw) {
  if (typeof state.spawnUnit === 'function') {
    const u = state.spawnUnit('infected', 'runner', sx, sz, {
      isWave: false,
      facingYaw: yaw,
    });
    u.marchToBase = true;
    u.facingAngle = yaw;
    u.rotY = yaw;
    return u;
  }

  // Fallback standalone unit creation for lightweight test mocks without state.spawnUnit
  const spec = state.config.units.infected.runner;
  const wy = getSmoothElevation(state, sx, sz);
  const id = state.nextEntityId ? state.nextEntityId++ : Date.now();
  const unit = {
    id,
    side: 'infected',
    type: 'runner',
    typeId: 'runner',
    name: spec.name,
    glb: spec.glb,
    x: sx,
    y: wy,
    z: sz,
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
    aggroRange: spec.aggro_range || 8.0,
    noiseListenRadius: spec.noise_listen_radius || 20.0,
    radius: spec.radius || 0.26,
    isAmbient: false,
    isWave: false,
    marchToBase: true,
    noiseTargetX: null,
    noiseTargetZ: null,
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

function cancelOrphanedResearchIfRequired(state, buildingType) {
  if (!state.tech || !state.tech.active) return;
  const active = state.tech.active;
  let reqBuilding = active.buildingType || active.building;
  if (!reqBuilding) {
    const techId = active.id || active.techId || active;
    const techTree = state.config.tech_tree || [];
    const node = techTree.find((t) => t.id === techId);
    if (node) reqBuilding = node.building;
  }

  if (reqBuilding !== buildingType) return;

  let remainingActive = 0;
  const buildings = state.buildings || [];
  for (let i = 0; i < buildings.length; i++) {
    const b = buildings[i];
    if (!b || b._removed) continue;
    const bType = b.typeId || b.type;
    if (bType === reqBuilding && b.state === 'ACTIVE' && b.hp > 0) {
      remainingActive++;
      break;
    }
  }

  if (remainingActive === 0) {
    state.tech.active = null;
  }
}

/**
 * Applies damage to a Joseon settlement/fortress building, stamping +15.0 impact noise and resolving either
 * non-infectable destruction (walls, towers, beacon/tesla_tower, command_center) or Arson & Pillage Collapse
 * into INFECTED_RUIN (+120.0 pillage alarm noise, exact def.spawn_infected_on_fall katana raider `runner` burst,
 * colonists/workers pool deduction, active_glb = def.ruin_glb, and orphaned research cancellation).
 */
export function damageBuilding(state, building, dmg) {
  const b = typeof building === 'object' ? building : state.findBuildingById?.(building);
  if (!b || b._removed || b.state === 'INFECTED_RUIN' || b.hp <= 0 || dmg <= 0) {
    return;
  }

  const typeId = b.typeId || b.type;
  const def = state.config.buildings[typeId];
  if (!def) return;

  const bw = b.w || def.footprint[0];
  const bh = b.h || def.footprint[1];
  const cx = b.cx !== undefined ? b.cx : b.x + bw * 0.5;
  const cz = b.cz !== undefined ? b.cz : b.z + bh * 0.5;

  b.hp = Math.max(0, b.hp - dmg);
  b.hitFlashTimer = 0.14;

  // Stamp +15.0 noise on every building hit
  addNoise(state, Math.floor(cx), Math.floor(cz), 15.0);

  if (b.hp > 0) {
    return;
  }

  // Release any claimed harvest tiles & queued training items
  releaseClaimedTiles(state, b);
  if (Array.isArray(b.trainQueue)) {
    b.trainQueue.length = 0;
  }

  if (!def.infectable) {
    b.hp = 0;
    b._removed = true;

    if (Array.isArray(state.buildings)) {
      const idx = state.buildings.indexOf(b);
      if (idx !== -1) {
        state.buildings.splice(idx, 1);
      }
    }
    if (state.selectedBuildingId === b.id) {
      state.selectedBuildingId = null;
    }

    clearBuildingOccupancy(state, b, bw, bh);

    if (state.dirty) {
      state.dirty.flowField = true;
      state.dirty.buildings = true;
      state.dirty.fog = true;
    }

    if (typeId === 'tesla_tower') {
      if (typeof state.recomputeEnergyGrid === 'function') {
        state.recomputeEnergyGrid();
      }
      if (typeof state.recomputePoolsAndIncome === 'function') {
        state.recomputePoolsAndIncome();
      }
    } else if (typeof state.recomputePoolsAndIncome === 'function') {
      state.recomputePoolsAndIncome();
    }

    if (typeof state.updateFogOfWar === 'function') {
      state.updateFogOfWar();
    }

    if (Array.isArray(state.audioEvents)) {
      state.audioEvents.push({ type: 'death', x: cx, z: cz });
    }

    if (typeId === 'command_center') {
      state.gameStatus = 'DEFEAT';
    }
    return;
  }

  // Infectable building -> convert in-place to INFECTED_RUIN
  b.state = 'INFECTED_RUIN';
  b.hp = 0;
  b.active_glb = def.ruin_glb || (bw >= 3 ? 'ruin_3x3.glb' : 'ruin_2x2.glb');

  if (state.stats) {
    state.stats.buildingsInfected = (state.stats.buildingsInfected || 0) + 1;
  }

  if (state.dirty) {
    state.dirty.flowField = true;
    state.dirty.buildings = true;
    state.dirty.fog = true;
  }

  if (typeof state.recomputePoolsAndIncome === 'function') {
    state.recomputePoolsAndIncome();
  }
  if (typeof state.updateFogOfWar === 'function') {
    state.updateFogOfWar();
  }

  // Spawn EXACTLY def.spawn_infected_on_fall runner units on adjacent free same-elevation tiles
  const spawnCount = def.spawn_infected_on_fall || 0;
  const candidates = collectAdjacentSameElevationFreeTiles(state, b, bw, bh);

  for (let i = 0; i < spawnCount; i++) {
    let sx = cx;
    let sz = cz;
    if (candidates.length > 0) {
      const tile = candidates[i % candidates.length];
      const lap = Math.floor(i / candidates.length);
      const goldenAngle = (i * 2.39996323) % (Math.PI * 2);
      const jitter = lap > 0 ? Math.min(0.32, 0.14 * lap) : 0.06;
      sx = tile.tx + 0.5 + Math.cos(goldenAngle) * jitter;
      sz = tile.tz + 0.5 + Math.sin(goldenAngle) * jitter;
    }
    const yaw = (i / Math.max(1, spawnCount)) * Math.PI * 2;
    spawnRunnerOnInfection(state, sx, sz, yaw);
  }

  // Stamp +120.0 infection burst noise
  addNoise(state, Math.floor(cx), Math.floor(cz), 120.0);

  if (Array.isArray(state.audioEvents)) {
    state.audioEvents.push({ type: 'infection', x: cx, z: cz });
  }

  // Cancel active research immediately if 0 ACTIVE buildings of required type remain
  cancelOrphanedResearchIfRequired(state, typeId);
}
