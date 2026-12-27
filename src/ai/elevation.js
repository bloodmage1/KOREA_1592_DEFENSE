// src/ai/elevation.js — 3D Terrain Elevation, Ramp Slope & High-Ground Line-of-Sight Rules

const TERRAIN_GROUND = 0;
const TERRAIN_WATER = 1;
const TERRAIN_ROCK = 2;
const TERRAIN_FOREST = 3;
const TERRAIN_STONE_VEIN = 4;
const TERRAIN_IRON_VEIN = 5;
const TERRAIN_OIL_POOL = 6;
const TERRAIN_HIGH_GROUND = 7;
const TERRAIN_RAMP = 8;
const TERRAIN_UPPER_HIGH_GROUND = 9;
const TERRAIN_UPPER_RAMP = 10;

function getGridWidth(state) {
  return state.gridWidth || state.width || state.config.world_config.grid_width;
}

function getGridHeight(state) {
  return state.gridHeight || state.height || state.config.world_config.grid_height;
}

function inBounds(tx, tz, w, h) {
  return tx >= 0 && tx < w && tz >= 0 && tz < h;
}

function normalizeSlopeDir(rawDir) {
  if (!rawDir) return '+X';
  const s = String(rawDir).toUpperCase().trim();
  if (s === '+X' || s === 'E' || s === 'EAST') return '+X';
  if (s === '-X' || s === 'W' || s === 'WEST') return '-X';
  if (s === '+Z' || s === 'S' || s === 'SOUTH') return '+Z';
  if (s === '-Z' || s === 'N' || s === 'NORTH') return '-Z';
  return '+X';
}

function slopeDirToVector(slopeDir) {
  switch (slopeDir) {
    case '+X':
      return { ux: 1, uz: 0 };
    case '-X':
      return { ux: -1, uz: 0 };
    case '+Z':
      return { ux: 0, uz: 1 };
    case '-Z':
      return { ux: 0, uz: -1 };
    default:
      return { ux: 1, uz: 0 };
  }
}

function inferRampMetaFromTerrain(state, tx, tz, w, h) {
  const rampCode = state.terrain[tz * w + tx];
  const targetHighCode =
    rampCode === TERRAIN_UPPER_RAMP ? TERRAIN_UPPER_HIGH_GROUND : TERRAIN_HIGH_GROUND;

  let minTx = tx;
  let maxTx = tx;
  let minTz = tz;
  let maxTz = tz;

  while (minTx > 0 && state.terrain[tz * w + (minTx - 1)] === rampCode) minTx--;
  while (maxTx + 1 < w && state.terrain[tz * w + (maxTx + 1)] === rampCode) maxTx++;
  while (minTz > 0 && state.terrain[(minTz - 1) * w + tx] === rampCode) minTz--;
  while (maxTz + 1 < h && state.terrain[(maxTz + 1) * w + tx] === rampCode) maxTz++;

  let slopeDir = '+X';
  if (maxTx + 1 < w && state.terrain[tz * w + (maxTx + 1)] === targetHighCode) {
    slopeDir = '+X';
  } else if (minTx > 0 && state.terrain[tz * w + (minTx - 1)] === targetHighCode) {
    slopeDir = '-X';
  } else if (maxTz + 1 < h && state.terrain[(maxTz + 1) * w + tx] === targetHighCode) {
    slopeDir = '+Z';
  } else if (minTz > 0 && state.terrain[(minTz - 1) * w + tx] === targetHighCode) {
    slopeDir = '-Z';
  }

  return {
    slopeDir,
    minX: minTx,
    maxX: maxTx + 1,
    minZ: minTz,
    maxZ: maxTz + 1,
  };
}

function getRampMetaAt(state, tx, tz, w, h) {
  const tileIdx = tz * w + tx;
  const rm = state.rampMeta;

  if (rm) {
    if (rm instanceof Map) {
      const entry = rm.get(tileIdx) || rm.get(`${tx},${tz}`);
      if (entry) {
        const rect = entry.rect || entry;
        const rx = entry.minX ?? rect.x ?? tx;
        const rz = entry.minZ ?? rect.z ?? tz;
        const rw = entry.maxX !== undefined ? entry.maxX - rx : rect.w ?? 1;
        const rh = entry.maxZ !== undefined ? entry.maxZ - rz : rect.h ?? 1;
        return {
          slopeDir: normalizeSlopeDir(entry.slopeDir || entry.slope_dir || entry.dir),
          minX: rx,
          maxX: rx + rw,
          minZ: rz,
          maxZ: rz + rh,
        };
      }
    } else if (Array.isArray(rm)) {
      if (rm.length === w * h && rm[tileIdx]) {
        const entry = rm[tileIdx];
        const rect = entry.rect || entry;
        const rx = entry.minX ?? rect.x ?? tx;
        const rz = entry.minZ ?? rect.z ?? tz;
        const rw = entry.maxX !== undefined ? entry.maxX - rx : rect.w ?? 1;
        const rh = entry.maxZ !== undefined ? entry.maxZ - rz : rect.h ?? 1;
        return {
          slopeDir: normalizeSlopeDir(entry.slopeDir || entry.slope_dir || entry.dir),
          minX: rx,
          maxX: rx + rw,
          minZ: rz,
          maxZ: rz + rh,
        };
      }
      for (let i = 0; i < rm.length; i++) {
        const entry = rm[i];
        if (!entry) continue;
        const rect = entry.rect || entry;
        const rx = entry.minX ?? rect.x;
        const rz = entry.minZ ?? rect.z;
        const rw = entry.maxX !== undefined ? entry.maxX - rx : rect.w;
        const rh = entry.maxZ !== undefined ? entry.maxZ - rz : rect.h;
        if (tx >= rx && tx < rx + rw && tz >= rz && tz < rz + rh) {
          return {
            slopeDir: normalizeSlopeDir(entry.slopeDir || entry.slope_dir || entry.dir),
            minX: rx,
            maxX: rx + rw,
            minZ: rz,
            maxZ: rz + rh,
          };
        }
      }
    } else if (typeof rm === 'object') {
      const entry = rm[tileIdx] || rm[`${tx},${tz}`];
      if (entry) {
        const rect = entry.rect || entry;
        const rx = entry.minX ?? rect.x ?? tx;
        const rz = entry.minZ ?? rect.z ?? tz;
        const rw = entry.maxX !== undefined ? entry.maxX - rx : rect.w ?? 1;
        const rh = entry.maxZ !== undefined ? entry.maxZ - rz : rect.h ?? 1;
        return {
          slopeDir: normalizeSlopeDir(entry.slopeDir || entry.slope_dir || entry.dir),
          minX: rx,
          maxX: rx + rw,
          minZ: rz,
          maxZ: rz + rh,
        };
      }
    }
  }

  return inferRampMetaFromTerrain(state, tx, tz, w, h);
}

function isWalkableTerrainCode(code) {
  return (
    code === TERRAIN_GROUND ||
    code === TERRAIN_STONE_VEIN ||
    code === TERRAIN_IRON_VEIN ||
    code === TERRAIN_OIL_POOL ||
    code === TERRAIN_HIGH_GROUND ||
    code === TERRAIN_RAMP ||
    code === TERRAIN_UPPER_HIGH_GROUND ||
    code === TERRAIN_UPPER_RAMP
  );
}

function isFlatTerrainCode(code) {
  return (
    code === TERRAIN_GROUND ||
    code === TERRAIN_STONE_VEIN ||
    code === TERRAIN_IRON_VEIN ||
    code === TERRAIN_OIL_POOL
  );
}

/**
 * Returns exact 3D surface Y elevation at world coordinate (x, z) strictly from layout.json elevations
 * and smooth linear interpolation across RAMP(8) rectangles via state.rampMeta.
 */
export function getSmoothElevation(state, x, z) {
  const elevs = state.config.three_scene_config.elevations;
  const w = getGridWidth(state);
  const h = getGridHeight(state);
  const tx = Math.floor(x);
  const tz = Math.floor(z);

  if (!inBounds(tx, tz, w, h)) {
    return elevs.ROCK;
  }

  const code = state.terrain[tz * w + tx];
  switch (code) {
    case TERRAIN_WATER:
      return elevs.WATER;
    case TERRAIN_OIL_POOL:
      return elevs.OIL_POOL;
    case TERRAIN_HIGH_GROUND:
      return elevs.HIGH_GROUND;
    case TERRAIN_UPPER_HIGH_GROUND:
      return elevs.UPPER_HIGH_GROUND ?? 5.5;
    case TERRAIN_ROCK:
      return elevs.ROCK;
    case TERRAIN_RAMP:
    case TERRAIN_UPPER_RAMP: {
      const meta = getRampMetaAt(state, tx, tz, w, h);
      const spanX = Math.max(1e-4, meta.maxX - meta.minX);
      const spanZ = Math.max(1e-4, meta.maxZ - meta.minZ);
      let t = 0.5;
      switch (meta.slopeDir) {
        case '+X':
          t = (x - meta.minX) / spanX;
          break;
        case '-X':
          t = (meta.maxX - x) / spanX;
          break;
        case '+Z':
          t = (z - meta.minZ) / spanZ;
          break;
        case '-Z':
          t = (meta.maxZ - z) / spanZ;
          break;
        default:
          t = 0.5;
          break;
      }
      if (t < 0) t = 0;
      else if (t > 1) t = 1;
      const lowY = code === TERRAIN_UPPER_RAMP ? elevs.HIGH_GROUND : elevs.GROUND;
      const highY =
        code === TERRAIN_UPPER_RAMP ? (elevs.UPPER_HIGH_GROUND ?? 5.5) : elevs.HIGH_GROUND;
      return lowY + (highY - lowY) * t;
    }
    case TERRAIN_GROUND:
    case TERRAIN_FOREST:
    case TERRAIN_STONE_VEIN:
    case TERRAIN_IRON_VEIN:
    default:
      return elevs.GROUND;
  }
}

function canStepCardinal(state, tx1, tz1, tx2, tz2, w, h) {
  if (!inBounds(tx1, tz1, w, h) || !inBounds(tx2, tz2, w, h)) return false;

  const c1 = state.terrain[tz1 * w + tx1];
  const c2 = state.terrain[tz2 * w + tx2];

  if (!isWalkableTerrainCode(c1) || !isWalkableTerrainCode(c2)) {
    return false;
  }

  if (tx1 === tx2 && tz1 === tz2) return true;

  const dx = tx2 - tx1;
  const dz = tz2 - tz1;

  const flat1 = isFlatTerrainCode(c1);
  const flat2 = isFlatTerrainCode(c2);
  if (flat1 && flat2) return true;

  const high1 = c1 === TERRAIN_HIGH_GROUND;
  const high2 = c2 === TERRAIN_HIGH_GROUND;
  if (high1 && high2) return true;

  const upper1 = c1 === TERRAIN_UPPER_HIGH_GROUND;
  const upper2 = c2 === TERRAIN_UPPER_HIGH_GROUND;
  if (upper1 && upper2) return true;

  // Sheer cliff between any two distinct flat tiers (0.0m, +2.5m, +5.5m) is strictly impassable
  if (
    (flat1 && (high2 || upper2)) ||
    (flat2 && (high1 || upper1)) ||
    (high1 && upper2) ||
    (upper1 && high2)
  ) {
    return false;
  }

  const ramp1 = c1 === TERRAIN_RAMP;
  const ramp2 = c2 === TERRAIN_RAMP;
  const uRamp1 = c1 === TERRAIN_UPPER_RAMP;
  const uRamp2 = c2 === TERRAIN_UPPER_RAMP;

  if ((ramp1 && ramp2) || (uRamp1 && uRamp2)) {
    const m1 = getRampMetaAt(state, tx1, tz1, w, h);
    const m2 = getRampMetaAt(state, tx2, tz2, w, h);
    if (m1.slopeDir === m2.slopeDir) return true;
    const y1 = getSmoothElevation(state, tx1 + 0.5, tz1 + 0.5);
    const y2 = getSmoothElevation(state, tx2 + 0.5, tz2 + 0.5);
    return Math.abs(y1 - y2) <= 1.3;
  }

  // Helper for open low/high ramp entrance checks (works for both 0->2.5m RAMP and 2.5->5.5m UPPER_RAMP)
  const checkLowToRamp = () => {
    const meta = getRampMetaAt(state, tx2, tz2, w, h);
    const { ux, uz } = slopeDirToVector(meta.slopeDir);
    if (dx !== ux || dz !== uz) return false;
    if (ux === 1 && tx2 !== meta.minX) return false;
    if (ux === -1 && tx2 !== meta.maxX - 1) return false;
    if (uz === 1 && tz2 !== meta.minZ) return false;
    if (uz === -1 && tz2 !== meta.maxZ - 1) return false;
    return true;
  };

  const checkRampToLow = () => {
    const meta = getRampMetaAt(state, tx1, tz1, w, h);
    const { ux, uz } = slopeDirToVector(meta.slopeDir);
    if (dx !== -ux || dz !== -uz) return false;
    if (ux === 1 && tx1 !== meta.minX) return false;
    if (ux === -1 && tx1 !== meta.maxX - 1) return false;
    if (uz === 1 && tz1 !== meta.minZ) return false;
    if (uz === -1 && tz1 !== meta.maxZ - 1) return false;
    return true;
  };

  const checkRampToHigh = () => {
    const meta = getRampMetaAt(state, tx1, tz1, w, h);
    const { ux, uz } = slopeDirToVector(meta.slopeDir);
    if (dx !== ux || dz !== uz) return false;
    if (ux === 1 && tx1 !== meta.maxX - 1) return false;
    if (ux === -1 && tx1 !== meta.minX) return false;
    if (uz === 1 && tz1 !== meta.maxZ - 1) return false;
    if (uz === -1 && tz1 !== meta.minZ) return false;
    return true;
  };

  const checkHighToRamp = () => {
    const meta = getRampMetaAt(state, tx2, tz2, w, h);
    const { ux, uz } = slopeDirToVector(meta.slopeDir);
    if (dx !== -ux || dz !== -uz) return false;
    if (ux === 1 && tx2 !== meta.maxX - 1) return false;
    if (ux === -1 && tx2 !== meta.minX) return false;
    if (uz === 1 && tz2 !== meta.maxZ - 1) return false;
    if (uz === -1 && tz2 !== meta.minZ) return false;
    return true;
  };

  if (flat1 && ramp2) return checkLowToRamp();
  if (ramp1 && flat2) return checkRampToLow();
  if (ramp1 && high2) return checkRampToHigh();
  if (high1 && ramp2) return checkHighToRamp();

  if (high1 && uRamp2) return checkLowToRamp();
  if (uRamp1 && high2) return checkRampToLow();
  if (uRamp1 && upper2) return checkRampToHigh();
  if (upper1 && uRamp2) return checkHighToRamp();

  return false;
}

/**
 * Validates whether a ground unit can step directly from (x1, z1) to adjacent (x2, z2).
 * Blocks WATER(1), ROCK(2), FOREST(3), sheer GROUND <-> HIGH_GROUND cliffs, ramp side walls,
 * and diagonal corner-cutting across cliffs or obstacles.
 */
export function canStepBetween(state, x1, z1, x2, z2) {
  const w = getGridWidth(state);
  const h = getGridHeight(state);
  const tx1 = Math.floor(x1);
  const tz1 = Math.floor(z1);
  const tx2 = Math.floor(x2);
  const tz2 = Math.floor(z2);

  if (!inBounds(tx1, tz1, w, h) || !inBounds(tx2, tz2, w, h)) {
    return false;
  }

  const dx = tx2 - tx1;
  const dz = tz2 - tz1;

  if (Math.abs(dx) > 1 || Math.abs(dz) > 1) {
    return false;
  }

  if (dx === 0 || dz === 0) {
    return canStepCardinal(state, tx1, tz1, tx2, tz2, w, h);
  }

  // Diagonal step: prevent any corner-cutting across cliffs, ramp retaining walls, water, rock, or forest
  return (
    canStepCardinal(state, tx1, tz1, tx1 + dx, tz1, w, h) &&
    canStepCardinal(state, tx1 + dx, tz1, tx2, tz2, w, h) &&
    canStepCardinal(state, tx1, tz1, tx1, tz1 + dz, w, h) &&
    canStepCardinal(state, tx1, tz1 + dz, tx2, tz2, w, h)
  );
}

function resolveEntityPosition(ent) {
  const x = ent.cx !== undefined ? ent.cx : ent.x;
  const z = ent.cz !== undefined ? ent.cz : ent.z;
  return { x, z };
}

function resolveEntityElevation(ent, state) {
  const { x, z } = resolveEntityPosition(ent);
  if (state && state.terrain && Number.isFinite(x) && Number.isFinite(z)) {
    const terrainY = getSmoothElevation(state, x, z);
    if (typeof ent.y === 'number' && ent.y > terrainY) {
      return ent.y;
    }
    return terrainY;
  }
  return typeof ent.y === 'number' ? ent.y : 0.0;
}

function resolveBaseRange(attacker, state) {
  if (typeof attacker.range === 'number') return attacker.range;
  if (attacker.combat && typeof attacker.combat.range === 'number') return attacker.combat.range;
  const typeKey = attacker.typeId || attacker.type;
  if (typeKey && state && state.config) {
    const bSpec = state.config.buildings && state.config.buildings[typeKey];
    if (bSpec && bSpec.combat && typeof bSpec.combat.range === 'number') {
      return bSpec.combat.range;
    }
    const fSpec = state.config.units && state.config.units.friendly && state.config.units.friendly[typeKey];
    if (fSpec && typeof fSpec.range === 'number') {
      return fSpec.range;
    }
    const iSpec = state.config.units && state.config.units.infected && state.config.units.infected[typeKey];
    if (iSpec && typeof iSpec.range === 'number') {
      return iSpec.range;
    }
  }
  return 0.0;
}

/**
 * Computes effective attack range from attacker to target:
 * - Tier 2 Inner Citadel (+5.5m, ay >= 5.0): +3.5 range onto GROUND (ty < 0.5), +2.0 onto HIGH_GROUND (ty < 3.0)
 * - Tier 1 High Ground / Dondae (+2.5m, ay >= 2.0): +2.0 range onto GROUND (ty < 0.5)
 */
export function getEffectiveRange(attacker, target, state) {
  const baseRange = resolveBaseRange(attacker, state);
  const ay = resolveEntityElevation(attacker, state);
  const ty = resolveEntityElevation(target, state);
  const bonus = state.config.world_config.high_ground_range_bonus ?? 2.0;

  if (ay >= 5.0) {
    if (ty < 0.5) return baseRange + bonus + 1.5;
    if (ty < 3.0) return baseRange + bonus;
  } else if (ay >= 2.0 && ty < 0.5) {
    return baseRange + bonus;
  }

  return baseRange;
}

/**
 * Checks 3D projectile line of sight between attacker and target:
 * - Blocks any ray intersecting ROCK(2).
 * - Blocks lower-ground attackers from hitting elevated plateau targets (ty - ay >= 1.8)
 *   located > 2.0 tiles inside the upper plateau edge along the line of fire.
 * - Elevated attackers shooting down have unobstructed LOS over their cliff edge.
 */
export function hasLineOfSight(attacker, target, state) {
  const w = getGridWidth(state);
  const h = getGridHeight(state);
  const aPos = resolveEntityPosition(attacker);
  const tPos = resolveEntityPosition(target);
  const ax = aPos.x;
  const az = aPos.z;
  const tx = tPos.x;
  const tz = tPos.z;

  const dx = tx - ax;
  const dz = tz - az;
  const dist = Math.hypot(dx, dz);
  if (dist < 1e-5) return true;

  const ay = resolveEntityElevation(attacker, state);
  const ty = resolveEntityElevation(target, state);
  const checkPlateauOcclusion = ty - ay >= 1.8 && ty >= 2.0;
  const occlusionThresholdY = ty >= 5.0 ? 4.8 : 2.0;

  const steps = Math.max(2, Math.ceil(dist / 0.125));
  let plateauEntryX = null;
  let plateauEntryZ = null;

  for (let i = 1; i <= steps; i++) {
    const frac = i / steps;
    const sx = ax + dx * frac;
    const sz = az + dz * frac;
    const tileX = Math.floor(sx);
    const tileZ = Math.floor(sz);

    if (!inBounds(tileX, tileZ, w, h)) {
      return false;
    }

    const code = state.terrain[tileZ * w + tileX];
    if (code === TERRAIN_ROCK) {
      return false;
    }

    if (checkPlateauOcclusion && plateauEntryX === null) {
      if (getSmoothElevation(state, sx, sz) >= occlusionThresholdY) {
        plateauEntryX = sx;
        plateauEntryZ = sz;
      }
    }
  }

  if (checkPlateauOcclusion && plateauEntryX !== null) {
    const depthInsidePlateau = Math.hypot(tx - plateauEntryX, tz - plateauEntryZ);
    if (depthInsidePlateau > 2.0) {
      return false;
    }
  }

  return true;
}
