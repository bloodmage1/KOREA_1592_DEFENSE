// src/combat/combatSystem.js — Imjin War (1592) Joseon Melee Pike-Wall vs Teppo Arquebusier & Horde Boids Engine

import { getSmoothElevation, canStepBetween, getEffectiveRange, hasLineOfSight } from '../ai/elevation.js';
import { FlowField, SpatialHash } from '../ai/flowField.js';
import { addNoise, tickNoise1Sec } from '../ai/noise.js';
import { damageBuilding } from './infection.js';
import { tickWaves } from './waves.js';

const MAX_BLOOD_DECALS_CAP = 512;
const AUX_FLOW_CACHE_SIZE = 6;

// Joseon Long Pike & Round Shield Infantry (관군 장창·환도방패병) constants
const SOLDIER_PIKE_REACH = 2.7;
const SOLDIER_PIKE_HIGH_GROUND_BONUS = 0.4;
const SOLDIER_CHARGE_STOP_REACH = 2.35;
const SOLDIER_SHIELD_ARQUEBUS_MULT = 0.65;

// Japanese Teppo Ashigaru Arquebusier (왜군 텟포 조총병) cover mitigation
const ARQUEBUS_COVER_MULT = 0.25;

function getGridWidth(state) {
  return state.gridWidth || state.width || state.config.world_config.grid_width;
}

function getGridHeight(state) {
  return state.gridHeight || state.height || state.config.world_config.grid_height;
}

function angleDiff(a, b) {
  let d = a - b;
  while (d > Math.PI) d -= Math.PI * 2;
  while (d < -Math.PI) d += Math.PI * 2;
  return Math.abs(d);
}

function pointToBuildingSurface(px, pz, b, bw, bh, out = null) {
  const minX = b.x;
  const maxX = b.x + bw;
  const minZ = b.z;
  const maxZ = b.z + bh;
  const cx = px < minX ? minX : px > maxX ? maxX : px;
  const cz = pz < minZ ? minZ : pz > maxZ ? maxZ : pz;
  const dist = Math.hypot(px - cx, pz - cz);
  if (out) {
    out.x = cx;
    out.z = cz;
    out.dist = dist;
    return out;
  }
  return {
    x: cx,
    z: cz,
    dist,
  };
}

function extractSecondTicked(val) {
  if (val && typeof val === 'object') {
    return Boolean(val.secondTicked);
  }
  return Boolean(val);
}

export class CombatSystem {
  constructor(state = null, config = null) {
    let resolvedState = null;
    if (state && typeof state === 'object') {
      if (state.terrain) {
        resolvedState = state;
      } else if (state.state && state.state.terrain) {
        resolvedState = state.state;
      } else if (config && config.terrain) {
        resolvedState = config;
      }
    }
    this.state = resolvedState;
    const w = resolvedState ? getGridWidth(resolvedState) : 120;
    const h = resolvedState ? getGridHeight(resolvedState) : 120;

    this.flowField = new FlowField(w, h);
    this._flowFieldInitialized = false;
    this._mapVersion = 1;

    // Pre-allocated LRU cache of auxiliary FlowFields for high-ground/obstacle goals (zero runtime allocs)
    this._auxFields = [];
    for (let i = 0; i < AUX_FLOW_CACHE_SIZE; i++) {
      this._auxFields.push({
        tx: -1,
        tz: -1,
        version: -1,
        lastUsedTick: 0,
        field: new FlowField(w, h),
      });
    }
    this._tickCounter = 0;
    this._auxRebuildsThisFrame = 0;

    this.infectedHash = new SpatialHash(w, h, 2.0, 4096);
    this.friendlyHash = new SpatialHash(w, h, 2.0, 1024);
    this.buildingHash = new SpatialHash(w, h, 4.0, 1024);

    // Zero-allocation scratch buffers
    this._queryScratch = [];
    this._coneScratch = [];
    this._bQueryScratch = [];
    this._sepScratch = [];
    this._sepEnemyScratch = [];
    this._coverScratch = [];
    this._wallBlockScratch = [];
    this._dirScratch = { x: 0, z: 0 };
    this._surfScratch = { x: 0, z: 0, dist: 0 };
    this._surfTargetScratch = { x: 0, z: 0, y: 0 };

    // Pre-allocated noisy tile extraction buffers (noise >= 20.0)
    const maxTiles = w * h;
    this._noisyTileX = new Int16Array(maxTiles);
    this._noisyTileZ = new Int16Array(maxTiles);
    this._noisyTileVal = new Float32Array(maxTiles);
  }

  _resolvePrimaryFlowTarget(state) {
    const cc =
      typeof state.findCommandCenter === 'function'
        ? state.findCommandCenter()
        : (state.buildings || []).find(
            (b) => b && !b._removed && (b.typeId === 'command_center' || b.type === 'command_center') && b.hp > 0
          );

    if (cc) {
      return { x: cc.cx, z: cc.cz };
    }

    // Fallback when running isolated combat scenarios without a command_center (e.g. high-ground tower test)
    const buildings = state.buildings || [];
    for (let i = 0; i < buildings.length; i++) {
      const b = buildings[i];
      if (!b || b._removed || b.state === 'INFECTED_RUIN' || b.hp <= 0) continue;
      const bType = b.typeId || b.type;
      if (bType !== 'wall_wood' && bType !== 'wall_stone') {
        return { x: b.cx, z: b.cz };
      }
    }

    const spawn = state.config.world_config.command_center_spawn;
    return { x: spawn.x, z: spawn.z };
  }

  _getGoalFlowField(state, gx, gz) {
    const w = getGridWidth(state);
    const h = getGridHeight(state);
    const tx = Math.max(0, Math.min(w - 1, Math.floor(gx)));
    const tz = Math.max(0, Math.min(h - 1, Math.floor(gz)));

    if (this._flowFieldInitialized && this.flowField.targetX === tx && this.flowField.targetZ === tz) {
      return this.flowField;
    }

    let oldestIdx = 0;
    let oldestTick = Infinity;

    for (let i = 0; i < this._auxFields.length; i++) {
      const slot = this._auxFields[i];
      if (slot.tx === tx && slot.tz === tz && slot.version === this._mapVersion) {
        slot.lastUsedTick = this._tickCounter;
        return slot.field;
      }
      if (slot.lastUsedTick < oldestTick) {
        oldestTick = slot.lastUsedTick;
        oldestIdx = i;
      }
    }

    if (this._auxRebuildsThisFrame >= 3) {
      // Return closest matching cached field if rebuild budget for this single frame is saturated
      for (let i = 0; i < this._auxFields.length; i++) {
        const slot = this._auxFields[i];
        if (slot.version === this._mapVersion && Math.abs(slot.tx - tx) <= 2 && Math.abs(slot.tz - tz) <= 2) {
          slot.lastUsedTick = this._tickCounter;
          return slot.field;
        }
      }
    }

    const chosen = this._auxFields[oldestIdx];
    chosen.field.rebuild(state, tx, tz);
    chosen.tx = tx;
    chosen.tz = tz;
    chosen.version = this._mapVersion;
    chosen.lastUsedTick = this._tickCounter;
    this._auxRebuildsThisFrame++;
    return chosen.field;
  }

  _needsPathfinding(state, x1, z1, x2, z2) {
    const w = getGridWidth(state);
    const h = getGridHeight(state);
    const tx1 = Math.floor(x1);
    const tz1 = Math.floor(z1);
    const tx2Goal = Math.floor(x2);
    const tz2Goal = Math.floor(z2);
    if (
      tx1 >= 0 &&
      tx1 < w &&
      tz1 >= 0 &&
      tz1 < h &&
      (state.terrain[tz1 * w + tx1] === 8 || state.terrain[tz1 * w + tx1] === 10)
    ) {
      return true;
    }
    if (
      tx2Goal >= 0 &&
      tx2Goal < w &&
      tz2Goal >= 0 &&
      tz2Goal < h &&
      (state.terrain[tz2Goal * w + tx2Goal] === 8 || state.terrain[tz2Goal * w + tx2Goal] === 10)
    ) {
      return true;
    }
    const y1 = getSmoothElevation(state, x1, z1);
    const y2 = getSmoothElevation(state, x2, z2);
    if (Math.abs(y1 - y2) > 0.05) {
      return true;
    }
    const dx = x2 - x1;
    const dz = z2 - z1;
    const dist = Math.hypot(dx, dz);
    if (dist < 0.25) return false;

    const probeDist = Math.min(dist, 1.25);
    const px = x1 + (dx / dist) * probeDist;
    const pz = z1 + (dz / dist) * probeDist;
    const tx2 = Math.floor(px);
    const tz2 = Math.floor(pz);

    if (!canStepBetween(state, tx1, tz1, tx2, tz2)) {
      return true;
    }
    if ((tx1 !== tx2 || tz1 !== tz2) && state.occupancy) {
      const occ = state.occupancy[tz2 * w + tx2];
      if (occ !== 0) {
        return true;
      }
    }
    return false;
  }

  _canEnterPosition(state, fromTx, fromTz, testX, testZ, w, h) {
    if (testX < 0.2 || testX >= w - 0.2 || testZ < 0.2 || testZ >= h - 0.2) {
      return false;
    }
    const toTx = Math.floor(testX);
    const toTz = Math.floor(testZ);

    if (!canStepBetween(state, fromTx, fromTz, toTx, toTz)) {
      return false;
    }

    if ((toTx !== fromTx || toTz !== fromTz) && state.occupancy) {
      if (state.occupancy[toTz * w + toTx] !== 0) {
        return false;
      }
    }

    return true;
  }

  _moveUnitWithCliffGuard(state, u, moveVx, moveVz, dt, w, h) {
    const totalDx = moveVx * dt;
    const totalDz = moveVz * dt;
    const stepLen = Math.hypot(totalDx, totalDz);
    if (stepLen < 1e-7) {
      u.vx = 0;
      u.vz = 0;
      return false;
    }

    // Sub-step if single frame displacement > 0.45 tiles so tile transitions never skip over intermediate tiles
    const subSteps = stepLen > 0.45 ? Math.ceil(stepLen / 0.45) : 1;
    const subDx = totalDx / subSteps;
    const subDz = totalDz / subSteps;
    const startX = u.x;
    const startZ = u.z;

    for (let s = 0; s < subSteps; s++) {
      const fromTx = Math.floor(u.x);
      const fromTz = Math.floor(u.z);
      const candX = u.x + subDx;
      const candZ = u.z + subDz;

      if (this._canEnterPosition(state, fromTx, fromTz, candX, candZ, w, h)) {
        u.x = candX;
        u.z = candZ;
      } else if (Math.abs(subDx) > 1e-6 && this._canEnterPosition(state, fromTx, fromTz, candX, u.z, w, h)) {
        u.x = candX;
      } else if (Math.abs(subDz) > 1e-6 && this._canEnterPosition(state, fromTx, fromTz, u.x, candZ, w, h)) {
        u.z = candZ;
      } else {
        break;
      }
    }

    u.y = getSmoothElevation(state, u.x, u.z);
    const actualDx = u.x - startX;
    const actualDz = u.z - startZ;
    const moved = Math.hypot(actualDx, actualDz) > 1e-5;
    u.vx = dt > 0 ? actualDx / dt : 0;
    u.vz = dt > 0 ? actualDz / dt : 0;
    return moved;
  }

  _findAdjacentSpawnSpot(state, b, bw, bh, serialOffset = 0) {
    if (typeof state._findPerimeterSpawnTile === 'function') {
      const spot = state._findPerimeterSpawnTile(b, serialOffset);
      if (spot) return spot;
    }

    const w = getGridWidth(state);
    const h = getGridHeight(state);
    const bx = Math.floor(b.x);
    const bz = Math.floor(b.z);
    const bIsHigh = getSmoothElevation(state, b.cx, b.cz) >= 2.0;

    for (let ring = 1; ring <= 3; ring++) {
      const spots = [];
      for (let z = bz - ring; z < bz + bh + ring; z++) {
        if (z < 0 || z >= h) continue;
        for (let x = bx - ring; x < bx + bw + ring; x++) {
          if (x < 0 || x >= w) continue;
          if (x >= bx && x < bx + bw && z >= bz && z < bz + bh) continue;
          const idx = z * w + x;
          const t = state.terrain[idx];
          if (t === 1 || t === 2 || t === 3) continue;
          if (state.occupancy && state.occupancy[idx] !== 0) continue;
          const tileIsHigh = t === 7 || getSmoothElevation(state, x + 0.5, z + 0.5) >= 2.0;
          if (tileIsHigh === bIsHigh) {
            spots.push({ x: x + 0.5, z: z + 0.5 });
          }
        }
      }
      if (spots.length > 0) {
        return spots[serialOffset % spots.length];
      }
    }

    return { x: b.cx, z: Math.min(h - 1.5, b.z + bh + 0.5) };
  }

  _advanceColonyProductionAndResearch(state, dt) {
    const buildings = state.buildings || [];
    let stateChanged = false;

    for (let i = 0; i < buildings.length; i++) {
      const b = buildings[i];
      if (!b || b._removed || b.state === 'INFECTED_RUIN') continue;
      const bType = b.typeId || b.type;
      const def = state.config.buildings[bType];
      if (!def) continue;

      if (b.state === 'UNDER_CONSTRUCTION' || b.state === 'CONSTRUCTING') {
        const buildTime = b.buildTime ?? def.build_time_sec ?? 10.0;
        if (b._csSeenProgress !== undefined && b.buildProgress > b._csSeenProgress + 1e-7) {
          // Already stepped by external state.updateColonyProgress on this tick
          b._csSeenProgress = b.buildProgress;
          continue;
        }

        if (b._constructStartHp === undefined) {
          b._constructStartHp = Math.min(b.hp, b.maxHp * 0.25);
        }
        const maxHp = b.maxHp || def.hp;
        const prevElapsed = typeof b.buildProgress === 'number' ? b.buildProgress : 0;
        const prevFrac = buildTime > 0 ? Math.min(1.0, prevElapsed / buildTime) : 1.0;
        const nextElapsed = Math.min(buildTime, prevElapsed + dt);
        const nextFrac = buildTime > 0 ? Math.min(1.0, nextElapsed / buildTime) : 1.0;

        b.buildProgress = nextElapsed;
        b._csSeenProgress = nextElapsed;

        const hpGain = (nextFrac - prevFrac) * (maxHp - b._constructStartHp);
        b.hp = Math.min(maxHp, b.hp + Math.max(0, hpGain));

        if (nextElapsed + 1e-6 >= buildTime) {
          b.buildProgress = buildTime;
          b._csSeenProgress = buildTime;
          b.isComplete = true;
          b.state = 'ACTIVE';
          if (b.hp > maxHp * 0.98) {
            b.hp = maxHp;
          }
          stateChanged = true;
          if (Array.isArray(state.audioEvents)) {
            state.audioEvents.push({ type: 'build', x: b.cx, z: b.cz });
          }
        }
      } else if (b.state === 'ACTIVE' && Array.isArray(b.trainQueue) && b.trainQueue.length > 0) {
        const head = b.trainQueue[0];
        if (!head) continue;
        const unitId = typeof head === 'string' ? head : head.unitId || head.unitType || head.type;
        const uSpec = state.config.units.friendly[unitId];
        if (!uSpec) {
          b.trainQueue.shift();
          continue;
        }

        const speedMult = b.isPowered === false ? 0.5 : 1.0;
        if (typeof head === 'object') {
          if (head._csSeenProgress !== undefined && head.progress > head._csSeenProgress + 1e-7) {
            head._csSeenProgress = head.progress;
            continue;
          }
          const duration = head.duration ?? uSpec.train_time_sec;
          head.progress = (head.progress || 0) + dt * speedMult;
          head._csSeenProgress = head.progress;
          if (head.progress + 1e-6 >= duration) {
            b.trainQueue.shift();
            const bw = b.w || def.footprint[0];
            const bh = b.h || def.footprint[1];
            const friendlyList = state.friendlyUnits || state.units || [];
            const spot = this._findAdjacentSpawnSpot(state, b, bw, bh, friendlyList.length);
            if (typeof state.spawnUnit === 'function') {
              state.spawnUnit('friendly', unitId, spot.x, spot.z);
            }
            stateChanged = true;
            if (Array.isArray(state.audioEvents)) {
              state.audioEvents.push({ type: 'order', x: spot.x, z: spot.z });
            }
          }
        }
      }
    }

    // Active research timer & immediate cancellation if required active building count === 0
    if (state.tech && state.tech.active) {
      const active = state.tech.active;
      const techId = active.id || active.techId || active;
      const techDef = (state.config.tech_tree || []).find((t) => t.id === techId);
      const reqBuilding = active.buildingType || active.building || (techDef ? techDef.building : null);

      let activeLabCount = 0;
      let hasPoweredLab = false;
      for (let i = 0; i < buildings.length; i++) {
        const b = buildings[i];
        if (!b || b._removed) continue;
        const bType = b.typeId || b.type;
        if (bType === reqBuilding && b.state === 'ACTIVE' && b.hp > 0) {
          activeLabCount++;
          if (b.isPowered !== false) hasPoweredLab = true;
        }
      }

      if (activeLabCount === 0) {
        state.tech.active = null;
      } else if (typeof active === 'object') {
        if (active._csSeenProgress !== undefined && active.progress > active._csSeenProgress + 1e-7) {
          active._csSeenProgress = active.progress;
        } else {
          const mult = hasPoweredLab ? 1.0 : 0.5;
          const duration = active.duration ?? (techDef ? techDef.research_time_sec : 20.0);
          active.progress = (active.progress || 0) + dt * mult;
          active._csSeenProgress = active.progress;
          if (active.progress + 1e-6 >= duration) {
            if (state.tech.completed instanceof Set) {
              state.tech.completed.add(techId);
            } else if (Array.isArray(state.tech.completed)) {
              if (!state.tech.completed.includes(techId)) state.tech.completed.push(techId);
            }
            state.tech.active = null;
            if (Array.isArray(state.audioEvents)) {
              state.audioEvents.push({ type: 'build', x: 60, z: 60 });
            }
          }
        }
      }
    }

    if (stateChanged) {
      if (typeof state.recomputeEnergyGrid === 'function') state.recomputeEnergyGrid();
      if (typeof state.recomputePoolsAndIncome === 'function') state.recomputePoolsAndIncome();
      if (typeof state.updateFogOfWar === 'function') state.updateFogOfWar();
      if (state.dirty) {
        state.dirty.flowField = true;
        state.dirty.buildings = true;
        state.dirty.fog = true;
      }
    }
  }

  _scanAmbientNoiseAggro(state) {
    if (!state.noiseGrid) return;
    const w = getGridWidth(state);
    const h = getGridHeight(state);
    const grid = state.noiseGrid;

    if (this._noisyTileVal.length < w * h) {
      this._noisyTileX = new Int16Array(w * h);
      this._noisyTileZ = new Int16Array(w * h);
      this._noisyTileVal = new Float32Array(w * h);
    }

    let noisyCount = 0;
    for (let tz = 0; tz < h; tz++) {
      const rowOff = tz * w;
      for (let tx = 0; tx < w; tx++) {
        const val = grid[rowOff + tx];
        if (val >= 20.0) {
          this._noisyTileX[noisyCount] = tx;
          this._noisyTileZ[noisyCount] = tz;
          this._noisyTileVal[noisyCount] = val;
          noisyCount++;
        }
      }
    }

    if (noisyCount === 0) return;

    const infectedList = state.infectedUnits || state.infected || [];
    for (let i = 0; i < infectedList.length; i++) {
      const u = infectedList[i];
      if (!u || u.hp <= 0 || u.isWave) continue;

      const uType = u.typeId || u.type;
      const spec = state.config.units.infected[uType];
      const listenR = u.noiseListenRadius ?? (spec ? spec.noise_listen_radius : 18.0);
      const listenRSq = listenR * listenR;

      let bestVal = 19.9999;
      let bestDistSq = Infinity;
      let bestTx = -1;
      let bestTz = -1;

      for (let n = 0; n < noisyCount; n++) {
        const nVal = this._noisyTileVal[n];
        if (nVal < bestVal) continue;
        const ntx = this._noisyTileX[n];
        const ntz = this._noisyTileZ[n];
        const dx = ntx + 0.5 - u.x;
        const dz = ntz + 0.5 - u.z;
        const dSq = dx * dx + dz * dz;
        if (dSq <= listenRSq) {
          if (nVal > bestVal || (nVal === bestVal && dSq < bestDistSq)) {
            bestVal = nVal;
            bestDistSq = dSq;
            bestTx = ntx;
            bestTz = ntz;
          }
        }
      }

      if (bestTx !== -1) {
        u.noiseTargetX = bestTx + 0.5;
        u.noiseTargetZ = bestTz + 0.5;
      }
    }
  }

  _recordBloodDecal(state, x, y, z, radius = 0.45) {
    if (!Array.isArray(state.bloodDecals)) return;
    if (state.bloodDecals.length >= MAX_BLOOD_DECALS_CAP) {
      state.bloodDecals.shift();
    }
    state.bloodDecals.push({
      x,
      y: y + 0.02,
      z,
      radius,
      ttl: 14.0,
      maxTtl: 14.0,
    });
  }

  _applyDamageToInfected(state, target, rawDamage) {
    if (!target || target.hp <= 0) return;
    const wasAlive = target.hp > 0;
    const armor = target.armor || 0;
    const dmg = Math.max(1, rawDamage - armor);
    target.hp = Math.max(0, target.hp - dmg);
    target.hitFlashTimer = 0.1;

    if (wasAlive && target.hp <= 0) {
      if (state.stats) {
        state.stats.infectedKilled = (state.stats.infectedKilled || 0) + 1;
      }
      this._recordBloodDecal(state, target.x, target.y || 0, target.z, (target.radius || 0.3) * 1.9);
    }
  }

  _applyDamageToFriendlyUnit(state, target, rawDamage) {
    if (!target || target.hp <= 0) return;
    const wasAlive = target.hp > 0;
    const armor = target.armor || 0;
    const dmg = Math.max(1, rawDamage - armor);
    target.hp = Math.max(0, target.hp - dmg);
    target.hitFlashTimer = 0.12;

    if (wasAlive && target.hp <= 0) {
      if (state.stats) {
        state.stats.unitsLost = (state.stats.unitsLost || 0) + 1;
      }
      this._recordBloodDecal(state, target.x, target.y || 0, target.z, (target.radius || 0.3) * 1.7);
      if (Array.isArray(state.audioEvents)) {
        state.audioEvents.push({ type: 'death', x: target.x, z: target.z });
      }
    }
  }

  _emitProjectile(state, sx, sy, sz, tx, ty, tz, speed, type) {
    if (!Array.isArray(state.projectiles)) return;
    const dx = tx - sx;
    const dy = ty - sy;
    const dz = tz - sz;
    const dist = Math.hypot(dx, dy, dz) || 1.0;
    const ttl = Math.max(0.08, Math.min(0.55, dist / speed));
    state.projectiles.push({
      x: sx,
      y: sy,
      z: sz,
      tx,
      ty,
      tz,
      vx: (dx / dist) * speed,
      vy: (dy / dist) * speed,
      vz: (dz / dist) * speed,
      type,
      kind: type,
      isAcid: type === 'acid',
      isArquebus: type === 'arquebus',
      ttl,
      maxTtl: ttl,
    });
  }

  _emitPikeThrustIndicator(state, u, targetEnemy, yaw) {
    if (!Array.isArray(state.projectiles)) return;
    const dirX = Math.sin(yaw);
    const dirZ = Math.cos(yaw);
    const sx = u.x + dirX * 0.95;
    const sy = u.y + 0.95;
    const sz = u.z + dirZ * 0.95;
    const enemyDist = Math.hypot(targetEnemy.x - u.x, targetEnemy.z - u.z);
    const reach = Math.min(2.2, Math.max(1.35, enemyDist - 0.15));
    const tx = u.x + dirX * reach;
    const ty = (targetEnemy.y || 0) + 0.85;
    const tz = u.z + dirZ * reach;
    const ttl = 0.08;
    state.projectiles.push({
      x: sx,
      y: sy,
      z: sz,
      tx,
      ty,
      tz,
      vx: (tx - sx) / ttl,
      vy: (ty - sy) / ttl,
      vz: (tz - sz) / ttl,
      type: 'pike_thrust',
      kind: 'pike_thrust',
      isAcid: false,
      isArquebus: false,
      isMelee: true,
      ttl,
      maxTtl: ttl,
    });
  }

  _isBlockedByFriendlyWall(state, ux, uz, tx, tz) {
    const dx = tx - ux;
    const dz = tz - uz;
    const dist = Math.hypot(dx, dz);
    if (dist < 1e-4) return false;

    const checkDist = Math.min(dist, 2.8);
    const invDist = 1.0 / dist;
    const dirX = dx * invDist;
    const dirZ = dz * invDist;

    let nearBlds;
    if (this.buildingHash && this.buildingHash.count > 0) {
      nearBlds = this.buildingHash.queryRadius(
        ux + dirX * (checkDist * 0.5),
        uz + dirZ * (checkDist * 0.5),
        checkDist * 0.5 + 1.5,
        this._wallBlockScratch
      );
    } else {
      nearBlds = state.buildings;
    }
    if (!nearBlds || nearBlds.length === 0) return false;

    for (let s = 0.45; s <= checkDist; s += 0.45) {
      const px = ux + dirX * s;
      const pz = uz + dirZ * s;
      for (let i = 0; i < nearBlds.length; i++) {
        const b = nearBlds[i];
        if (!b || b._removed || b.hp <= 0 || b.state === 'INFECTED_RUIN') continue;
        const bType = b.typeId || b.type;
        if (bType !== 'wall_wood' && bType !== 'wall_stone') continue;
        const bSpec = state.config.buildings && state.config.buildings[bType];
        const bw = b.w || (bSpec ? bSpec.footprint[0] : 1);
        const bh = b.h || (bSpec ? bSpec.footprint[1] : 1);
        if (px >= b.x - 0.1 && px <= b.x + bw + 0.1 && pz >= b.z - 0.1 && pz <= b.z + bh + 0.1) {
          return true;
        }
      }
    }
    return false;
  }

  /**
   * Computes historical Joseon fortress & high-ground mitigation against Japanese Teppo arquebus fire:
   * 1) Lowland arquebusier (shooterY < 1.2) firing uphill at HIGH_GROUND defender/structure (targetY >= 2.0) -> 0.25x.
   * 2) Intact Joseon granite battlement (wall_stone 여장·총안) within 2.2 tiles along ray toward shooter -> 0.25x.
   * 3) Otherwise -> 1.0x.
   */
  _computeArquebusCoverMultiplier(state, shooter, targetX, targetZ, targetY, excludeBuilding = null) {
    if (!shooter) return 1.0;
    const shooterY =
      typeof shooter.y === 'number' ? shooter.y : getSmoothElevation(state, shooter.x, shooter.z);
    const resolvedTargetY =
      typeof targetY === 'number' ? targetY : getSmoothElevation(state, targetX, targetZ);

    // 1) Uphill High-Ground Penalty (+5.5m 2-tier Inner Citadel -> 0.15x, +2.5m 1-tier Dondae/Wall -> 0.25x)
    const elevGain = resolvedTargetY - shooterY;
    if (elevGain >= 4.0) {
      return 0.15;
    }
    if (elevGain >= 1.8) {
      return ARQUEBUS_COVER_MULT;
    }

    // 2) Joseon Stone Rampart (wall_stone 여장·총안) Cover
    const dx = shooter.x - targetX;
    const dz = shooter.z - targetZ;
    const dist = Math.hypot(dx, dz);
    if (dist < 0.25) return 1.0;

    const invDist = 1.0 / dist;
    const ux = dx * invDist;
    const uz = dz * invDist;
    const maxSampleDist = Math.min(2.2, dist - 0.05);
    if (maxSampleDist <= 0.15) return 1.0;

    let candidates;
    if (this.buildingHash && this.buildingHash.count > 0) {
      candidates = this.buildingHash.queryRadius(
        targetX + ux * (maxSampleDist * 0.5),
        targetZ + uz * (maxSampleDist * 0.5),
        maxSampleDist * 0.5 + 1.5,
        this._coverScratch
      );
    } else {
      candidates = state.buildings;
    }
    if (!candidates || candidates.length === 0) return 1.0;

    for (let sIdx = 0; sIdx < 3; sIdx++) {
      const stepD = sIdx === 0 ? 0.65 : sIdx === 1 ? 1.4 : Math.min(2.2, maxSampleDist);
      if (stepD > maxSampleDist + 1e-5) break;
      if (sIdx === 2 && maxSampleDist <= 1.4) break;
      const sx = targetX + ux * stepD;
      const sz = targetZ + uz * stepD;
      const stx = Math.floor(sx);
      const stz = Math.floor(sz);

      for (let i = 0; i < candidates.length; i++) {
        const b = candidates[i];
        if (!b || b === excludeBuilding || b._removed || b.hp <= 0 || b.state === 'INFECTED_RUIN') continue;
        const bType = b.typeId || b.type;
        if (bType !== 'wall_stone') continue;

        const bSpec = state.config.buildings && state.config.buildings[bType];
        const bw = b.w || (bSpec ? bSpec.footprint[0] : 1);
        const bh = b.h || (bSpec ? bSpec.footprint[1] : 1);

        // Exclude when the wall_stone itself is the target being shot
        if (
          targetX > b.x + 1e-4 &&
          targetX < b.x + bw - 1e-4 &&
          targetZ > b.z + 1e-4 &&
          targetZ < b.z + bh - 1e-4
        ) {
          continue;
        }

        if (stx >= b.x && stx < b.x + bw && stz >= b.z && stz < b.z + bh) {
          return ARQUEBUS_COVER_MULT;
        }
      }
    }

    return 1.0;
  }

  _emitFlameEvent(state, x, y, z, yaw, range, coneDeg) {
    if (!Array.isArray(state.flameEvents)) return;
    state.flameEvents.push({
      type: 'flame_cone',
      x,
      y,
      z,
      angle: yaw,
      dirX: Math.sin(yaw),
      dirZ: Math.cos(yaw),
      range,
      coneAngleDeg: coneDeg,
      ttl: 0.24,
      maxTtl: 0.24,
    });
  }

  _computeFriendlyPersonalSpace(state, u, uIdx, myRadius, friendlyList, infectedList, out) {
    let sepX = 0;
    let sepZ = 0;
    let count = 0;

    const mates = this.friendlyHash.queryRadius(u.x, u.z, myRadius * 3.4 + 0.45, this._sepScratch);
    for (let m = 0; m < mates.length && count < 10; m++) {
      const mIdx = mates[m];
      if (mIdx === uIdx) continue;
      const mate = friendlyList[mIdx];
      if (!mate || mate.hp <= 0) continue;
      if (Math.abs((u.y || 0) - (mate.y || 0)) > 0.75) continue;

      const minSep = (myRadius + (mate.radius || 0.28)) * 1.62;
      const dx = u.x - mate.x;
      const dz = u.z - mate.z;
      const dSq = dx * dx + dz * dz;
      if (dSq < minSep * minSep) {
        count++;
        if (dSq > 1e-6) {
          const d = Math.sqrt(dSq);
          const push = (minSep - d) / minSep;
          sepX += (dx / d) * push;
          sepZ += (dz / d) * push;
        } else {
          const ang = (((uIdx + 1) * 137.508) * Math.PI) / 180.0;
          sepX += Math.cos(ang) * 0.75;
          sepZ += Math.sin(ang) * 0.75;
        }
      }
    }

    const foes = this.infectedHash.queryRadius(u.x, u.z, myRadius * 3.0 + 0.45, this._sepEnemyScratch);
    let foeCount = 0;
    for (let f = 0; f < foes.length && foeCount < 6; f++) {
      const foe = infectedList[foes[f]];
      if (!foe || foe.hp <= 0) continue;
      if (Math.abs((u.y || 0) - (foe.y || 0)) > 0.75) continue;

      const minSep = (myRadius + (foe.radius || 0.28)) * 1.44;
      const dx = u.x - foe.x;
      const dz = u.z - foe.z;
      const dSq = dx * dx + dz * dz;
      if (dSq < minSep * minSep && dSq > 1e-6) {
        foeCount++;
        const d = Math.sqrt(dSq);
        const push = ((minSep - d) / minSep) * 0.28;
        sepX += (dx / d) * push;
        sepZ += (dz / d) * push;
      }
    }

    out.x = sepX;
    out.z = sepZ;
    return out;
  }

  _doesFlowBreachWall(state, u, wallBld, flowX, flowZ, w, h) {
    if (!wallBld) return false;
    const fLen = Math.hypot(flowX, flowZ);
    if (fLen < 1e-4) return false;
    const fx = flowX / fLen;
    const fz = flowZ / fLen;

    // Wall must lie generally ahead of the unit's desired navigation vector, never behind/beside an open gate
    const toWallX = wallBld.cx - u.x;
    const toWallZ = wallBld.cz - u.z;
    const toWallDist = Math.hypot(toWallX, toWallZ);
    if (toWallDist > 0.12) {
      const align = (toWallX * fx + toWallZ * fz) / toWallDist;
      if (align < 0.22) {
        return false;
      }
    }

    if (!state.occupancy) return false;

    // Probe 1..2 tiles forward along FlowField vector: only attack walls when the FlowField itself routes THROUGH a wall!
    for (let step = 1; step <= 3; step++) {
      const dist = step === 1 ? 0.62 : step === 2 ? 1.18 : 1.75;
      const ptx = Math.floor(u.x + fx * dist);
      const ptz = Math.floor(u.z + fz * dist);
      if (ptx < 0 || ptx >= w || ptz < 0 || ptz >= h) continue;
      const occId = state.occupancy[ptz * w + ptx];
      if (occId === 0) continue;
      if (occId === wallBld.id) return true;
      const ob =
        typeof state.findBuildingById === 'function' ? state.findBuildingById(occId) : null;
      if (ob && !ob._removed && ob.hp > 0) {
        const obType = ob.typeId || ob.type;
        if (obType === 'wall_wood' || obType === 'wall_stone') {
          return true;
        }
      }
    }

    return false;
  }

  _stepFriendlyUnits(state, dt, w, h) {
    const friendlyList = state.friendlyUnits || state.units || [];
    const infectedList = state.infectedUnits || state.infected || [];
    const hgBonus = state.config.world_config.high_ground_range_bonus || 2.0;
    const sepVec = { x: 0, z: 0 };
    let fogDirty = false;

    for (let i = 0; i < friendlyList.length; i++) {
      const u = friendlyList[i];
      if (!u || u.hp <= 0) continue;

      const uType = u.typeId || u.type;
      const spec = state.config.units.friendly[uType];
      if (!spec) continue;

      u.y = getSmoothElevation(state, u.x, u.z);
      u.attackTimer = Math.max(0, (u.attackTimer || 0) - dt);
      u.attackFlashTimer = Math.max(0, (u.attackFlashTimer || 0) - dt);
      u.attackAnimTimer = u.attackFlashTimer;
      if (u.flameTimer !== undefined) {
        u.flameTimer = Math.max(0, u.flameTimer - dt);
        u.isFiring = u.flameTimer > 0;
      }

      const speed = u.speed ?? spec.speed_tiles_per_sec;
      const myRadius = u.radius ?? spec.radius ?? 0.28;
      const baseRange = u.range ?? spec.range;
      const cooldownSec = u.cooldownSec ?? spec.cooldown_sec;
      const damage = u.damage ?? spec.damage;
      const noisePerShot = u.noisePerShot ?? spec.noise_per_shot ?? 0;

      this._computeFriendlyPersonalSpace(state, u, i, myRadius, friendlyList, infectedList, sepVec);

      const order = u.order || 'IDLE';
      let didMove = false;
      let didAttack = false;

      // 1. Pure MOVE order: travel at full speed directly (or via RAMP FlowField if across cliff/obstacle)
      if (order === 'MOVE' && Number.isFinite(u.targetX) && Number.isFinite(u.targetZ)) {
        u._pikeCharging = false;
        const dx = u.targetX - u.x;
        const dz = u.targetZ - u.z;
        const dist = Math.hypot(dx, dz);

        if (dist <= 0.14) {
          u.order = 'IDLE';
          u.state = 'IDLE';
          u.targetX = undefined;
          u.targetZ = undefined;
          u.vx = 0;
          u.vz = 0;
        } else {
          let dirX = dx / dist;
          let dirZ = dz / dist;

          if (this._needsPathfinding(state, u.x, u.z, u.targetX, u.targetZ)) {
            const ff = this._getGoalFlowField(state, u.targetX, u.targetZ);
            ff.sampleDirection(u.x, u.z, this._dirScratch);
            if (this._dirScratch.x !== 0 || this._dirScratch.z !== 0) {
              dirX = this._dirScratch.x;
              dirZ = this._dirScratch.z;
            }
          }

          let steerX = dirX + sepVec.x * 0.75;
          let steerZ = dirZ + sepVec.z * 0.75;
          const sLen = Math.hypot(steerX, steerZ);
          if (sLen > 1e-5) {
            steerX /= sLen;
            steerZ /= sLen;
          }

          const stepSpeed = Math.min(speed, dist / dt);
          didMove = this._moveUnitWithCliffGuard(state, u, steerX * stepSpeed, steerZ * stepSpeed, dt, w, h);
          const yaw = Math.atan2(dirX, dirZ);
          u.facingYaw = yaw;
          u.facingAngle = yaw;
          u.rotY = yaw;

          if (Math.hypot(u.targetX - u.x, u.targetZ - u.z) <= 0.14) {
            u.order = 'IDLE';
            u.state = 'IDLE';
            u.targetX = undefined;
            u.targetZ = undefined;
            u.vx = 0;
            u.vz = 0;
          }
        }
      } else {
        // 2. Combat target acquisition (explicit ATTACK targetId, ATTACK_MOVE, or IDLE defensive stance)
        let targetEnemy = null;

        if (order === 'ATTACK' && u.targetId != null) {
          for (let j = 0; j < infectedList.length; j++) {
            const cand = infectedList[j];
            if (cand && cand.id === u.targetId && cand.hp > 0) {
              targetEnemy = cand;
              break;
            }
          }
          if (!targetEnemy) {
            u.order = 'IDLE';
            u.state = 'IDLE';
            u.targetId = null;
            u.targetX = undefined;
            u.targetZ = undefined;
          }
        }

        let targetInFireRange = false;
        if (targetEnemy) {
          const d = Math.hypot(targetEnemy.x - u.x, targetEnemy.z - u.z);
          const effR = getEffectiveRange(u, targetEnemy, state);
          if (d <= effR && hasLineOfSight(u, targetEnemy, state)) {
            targetInFireRange = true;
          }
        } else {
          // Query nearest valid infected within max possible effective range (+3.5 on +5.5m citadel)
          const maxQueryR = baseRange + hgBonus + 2.0;
          const nearby = this.infectedHash.queryRadius(u.x, u.z, maxQueryR, this._queryScratch);
          let bestDist = Infinity;

          for (let k = 0; k < nearby.length; k++) {
            const eIdx = nearby[k];
            const cand = infectedList[eIdx];
            if (!cand || cand.hp <= 0) continue;
            const d = Math.hypot(cand.x - u.x, cand.z - u.z);
            if (d >= bestDist) continue;
            const effR = getEffectiveRange(u, cand, state);
            if (d <= effR && hasLineOfSight(u, cand, state)) {
              bestDist = d;
              targetEnemy = cand;
              targetInFireRange = true;
            }
          }
        }

        if (targetEnemy && targetInFireRange) {
          if (uType === 'soldier') {
            // Joseon Long Pike & Shield Infantry (관군 장창·환도방패병):
            // a) Within <= 2.70 tiles (+0.40 on HIGH_GROUND stabbing down): plant feet in shield-wall stance & thrust pike.
            // b) Within 2.70 < dist <= effRange: automatically charge into <= 2.35 melee reach unless holdPosition or behind friendly wall.
            const enemyDist = Math.hypot(targetEnemy.x - u.x, targetEnemy.z - u.z);
            const targetY =
              typeof targetEnemy.y === 'number'
                ? targetEnemy.y
                : getSmoothElevation(state, targetEnemy.x, targetEnemy.z);
            const highGroundStabDown = u.y >= 2.0 && targetY < 2.0;
            const pikeReach = highGroundStabDown
              ? SOLDIER_PIKE_REACH + SOLDIER_PIKE_HIGH_GROUND_BONUS
              : SOLDIER_PIKE_REACH;
            const chargeStopReach = highGroundStabDown
              ? SOLDIER_CHARGE_STOP_REACH + SOLDIER_PIKE_HIGH_GROUND_BONUS
              : SOLDIER_CHARGE_STOP_REACH;
            const holdingPos = Boolean(u.holdPosition) || order === 'HOLD' || u.stance === 'HOLD';

            if (u._pikeCharging) {
              if (
                enemyDist <= chargeStopReach ||
                holdingPos ||
                speed <= 0 ||
                this._isBlockedByFriendlyWall(state, u.x, u.z, targetEnemy.x, targetEnemy.z)
              ) {
                u._pikeCharging = false;
              }
            } else if (
              enemyDist > pikeReach &&
              !holdingPos &&
              speed > 0 &&
              !this._isBlockedByFriendlyWall(state, u.x, u.z, targetEnemy.x, targetEnemy.z)
            ) {
              u._pikeCharging = true;
            }

            if (u._pikeCharging && enemyDist > chargeStopReach) {
              let dirX = (targetEnemy.x - u.x) / enemyDist;
              let dirZ = (targetEnemy.z - u.z) / enemyDist;

              // Explicit player ATTACK order can pathfind across ramps; automatic forward charge uses zero-alloc direct vector + cliff guard
              if (order === 'ATTACK' && this._needsPathfinding(state, u.x, u.z, targetEnemy.x, targetEnemy.z)) {
                const ff = this._getGoalFlowField(state, targetEnemy.x, targetEnemy.z);
                ff.sampleDirection(u.x, u.z, this._dirScratch);
                if (this._dirScratch.x !== 0 || this._dirScratch.z !== 0) {
                  dirX = this._dirScratch.x;
                  dirZ = this._dirScratch.z;
                }
              }

              // Subtle shoulder-to-shoulder shield-wall spacing among charging friendly infantry
              let sepX = 0;
              let sepZ = 0;
              const mates = this.friendlyHash.queryRadius(u.x, u.z, 0.7, this._sepScratch);
              let sepCount = 0;
              for (let m = 0; m < mates.length && sepCount < 6; m++) {
                const mIdx = mates[m];
                if (mIdx === i) continue;
                const mate = friendlyList[mIdx];
                if (!mate || mate.hp <= 0) continue;
                const mdx = u.x - mate.x;
                const mdz = u.z - mate.z;
                const mdSq = mdx * mdx + mdz * mdz;
                const minSep = 0.52;
                if (mdSq < minSep * minSep && mdSq > 1e-6) {
                  sepCount++;
                  const md = Math.sqrt(mdSq);
                  const push = (minSep - md) / minSep;
                  sepX += (mdx / md) * push;
                  sepZ += (mdz / md) * push;
                }
              }

              let steerX = dirX + sepX * 0.45;
              let steerZ = dirZ + sepZ * 0.45;
              const steerLen = Math.hypot(steerX, steerZ);
              if (steerLen > 1e-5) {
                steerX /= steerLen;
                steerZ /= steerLen;
              }

              const desiredAdvance = Math.max(0.05, enemyDist - (chargeStopReach - 0.05));
              const stepSpeed = Math.min(speed, desiredAdvance / dt);
              didMove = this._moveUnitWithCliffGuard(state, u, steerX * stepSpeed, steerZ * stepSpeed, dt, w, h);

              const yaw = Math.atan2(targetEnemy.x - u.x, targetEnemy.z - u.z);
              u.facingYaw = yaw;
              u.facingAngle = yaw;
              u.rotY = yaw;
              u.dirX = Math.sin(yaw);
              u.dirZ = Math.cos(yaw);

              const postMoveDist = Math.hypot(targetEnemy.x - u.x, targetEnemy.z - u.z);
              if (!didMove || postMoveDist <= chargeStopReach) {
                u._pikeCharging = false;
              }

              // If blocked from advancing further (e.g. cliff lip or obstacle) while already within pikeReach, thrust immediately
              if (!didMove && postMoveDist <= pikeReach) {
                didAttack = true;
                if (u.attackTimer <= 0) {
                  u.attackTimer = cooldownSec;
                  u.cooldown = cooldownSec;
                  u.attackFlashTimer = 0.18;
                  u.attackAnimTimer = 0.18;
                  if (noisePerShot > 0) {
                    addNoise(state, Math.floor(u.x), Math.floor(u.z), noisePerShot);
                  }
                  this._applyDamageToInfected(state, targetEnemy, damage);
                  this._emitPikeThrustIndicator(state, u, targetEnemy, yaw);
                  if (Array.isArray(state.audioEvents)) {
                    state.audioEvents.push({ type: 'pike_thrust', x: u.x, z: u.z });
                  }
                }
              }
            } else if (enemyDist <= pikeReach) {
              // Plant feet in 등패 shield-wall stance — never steps off current tile!
              u._pikeCharging = false;
              u.vx = 0;
              u.vz = 0;
              const yaw = Math.atan2(targetEnemy.x - u.x, targetEnemy.z - u.z);
              u.facingYaw = yaw;
              u.facingAngle = yaw;
              u.rotY = yaw;
              u.dirX = Math.sin(yaw);
              u.dirZ = Math.cos(yaw);
              didAttack = true;

              if (u.attackTimer <= 0) {
                u.attackTimer = cooldownSec;
                u.cooldown = cooldownSec;
                u.attackFlashTimer = 0.18;
                u.attackAnimTimer = 0.18;

                if (noisePerShot > 0) {
                  addNoise(state, Math.floor(u.x), Math.floor(u.z), noisePerShot);
                }

                this._applyDamageToInfected(state, targetEnemy, damage);
                this._emitPikeThrustIndicator(state, u, targetEnemy, yaw);
                if (Array.isArray(state.audioEvents)) {
                  state.audioEvents.push({ type: 'pike_thrust', x: u.x, z: u.z });
                }
              }
            } else {
              // Holding position or braced behind friendly palisade/stone wall waiting for enemy to enter <= 2.70 pike reach
              u.vx = 0;
              u.vz = 0;
              const yaw = Math.atan2(targetEnemy.x - u.x, targetEnemy.z - u.z);
              u.facingYaw = yaw;
              u.facingAngle = yaw;
              u.rotY = yaw;
              u.dirX = Math.sin(yaw);
              u.dirZ = Math.cos(yaw);
            }
          } else {
            u.vx = 0;
            u.vz = 0;
            const yaw = Math.atan2(targetEnemy.x - u.x, targetEnemy.z - u.z);
            u.facingYaw = yaw;
            u.facingAngle = yaw;
            u.rotY = yaw;
            u.dirX = Math.sin(yaw);
            u.dirZ = Math.cos(yaw);
            didAttack = true;

            if (u.attackTimer <= 0) {
              u.attackTimer = cooldownSec;
              u.cooldown = cooldownSec;
              u.attackFlashTimer = 0.14;
              u.attackAnimTimer = 0.14;

              if (noisePerShot > 0) {
                addNoise(state, Math.floor(u.x), Math.floor(u.z), noisePerShot);
              }

              const aoeType = spec.aoe_type || u.aoeType || 'single';
              if (aoeType === 'cone') {
                const coneDeg = spec.cone_angle_deg || u.coneAngleDeg || 50;
                const halfConeRad = (coneDeg * 0.5 * Math.PI) / 180.0;
                const maxConeR = baseRange + hgBonus + 0.5;
                const inArea = this.infectedHash.queryRadius(u.x, u.z, maxConeR, this._coneScratch);

                for (let c = 0; c < inArea.length; c++) {
                  const foe = infectedList[inArea[c]];
                  if (!foe || foe.hp <= 0) continue;
                  const fd = Math.hypot(foe.x - u.x, foe.z - u.z);
                  const effR = getEffectiveRange(u, foe, state);
                  if (fd > effR) continue;
                  const angToFoe = Math.atan2(foe.x - u.x, foe.z - u.z);
                  if (fd > 0.35 && angleDiff(angToFoe, yaw) > halfConeRad) continue;
                  if (!hasLineOfSight(u, foe, state)) continue;
                  this._applyDamageToInfected(state, foe, damage);
                }

                const fireRange = getEffectiveRange(u, targetEnemy, state);
                u.flameTimer = 0.24;
                u.isFiring = true;
                this._emitFlameEvent(state, u.x, u.y + 1.05, u.z, yaw, fireRange, coneDeg);
                if (Array.isArray(state.audioEvents)) {
                  state.audioEvents.push({ type: 'flame', x: u.x, z: u.z });
                }
              } else {
                this._applyDamageToInfected(state, targetEnemy, damage);
                const projSpeed = uType === 'sniper' ? 44 : 24;
                this._emitProjectile(
                  state,
                  u.x,
                  u.y + 1.0,
                  u.z,
                  targetEnemy.x,
                  (targetEnemy.y || 0) + 0.75,
                  targetEnemy.z,
                  projSpeed,
                  uType
                );
                if (Array.isArray(state.audioEvents)) {
                  const sfx = uType === 'sniper' ? 'sniper' : 'bow';
                  state.audioEvents.push({ type: sfx, x: u.x, z: u.z });
                }
              }
            }
          }
        } else if (
          (order === 'ATTACK_MOVE' && Number.isFinite(u.targetX) && Number.isFinite(u.targetZ)) ||
          (order === 'ATTACK' && targetEnemy)
        ) {
          u._pikeCharging = false;
          const destX = order === 'ATTACK' && targetEnemy ? targetEnemy.x : u.targetX;
          const destZ = order === 'ATTACK' && targetEnemy ? targetEnemy.z : u.targetZ;
          const dx = destX - u.x;
          const dz = destZ - u.z;
          const dist = Math.hypot(dx, dz);

          if (dist <= 0.16 && order === 'ATTACK_MOVE') {
            u.order = 'IDLE';
            u.state = 'IDLE';
            u.targetX = undefined;
            u.targetZ = undefined;
            u.vx = 0;
            u.vz = 0;
          } else if (dist > 0.05) {
            let dirX = dx / dist;
            let dirZ = dz / dist;
            if (this._needsPathfinding(state, u.x, u.z, destX, destZ)) {
              const ff = this._getGoalFlowField(state, destX, destZ);
              ff.sampleDirection(u.x, u.z, this._dirScratch);
              if (this._dirScratch.x !== 0 || this._dirScratch.z !== 0) {
                dirX = this._dirScratch.x;
                dirZ = this._dirScratch.z;
              }
            }
            let steerX = dirX + sepVec.x * 0.8;
            let steerZ = dirZ + sepVec.z * 0.8;
            const sLen = Math.hypot(steerX, steerZ);
            if (sLen > 1e-5) {
              steerX /= sLen;
              steerZ /= sLen;
            }
            const stepSpeed = Math.min(speed, dist / dt);
            didMove = this._moveUnitWithCliffGuard(state, u, steerX * stepSpeed, steerZ * stepSpeed, dt, w, h);
            const yaw = Math.atan2(dirX, dirZ);
            u.facingYaw = yaw;
            u.facingAngle = yaw;
            u.rotY = yaw;
          }
        } else {
          u._pikeCharging = false;
          u.vx = 0;
          u.vz = 0;
          if (u.targetX === null) u.targetX = undefined;
          if (u.targetZ === null) u.targetZ = undefined;
        }
      }

      // Personal-space physical relaxation even when IDLE or ATTACKING so friendly soldiers never overlap in one spot!
      if (!didMove && (Math.abs(sepVec.x) > 0.02 || Math.abs(sepVec.z) > 0.02)) {
        const sepMag = Math.hypot(sepVec.x, sepVec.z);
        const slideSpeed = Math.min(2.1, sepMag * 3.4);
        const savedVx = u.vx;
        const savedVz = u.vz;
        const slid = this._moveUnitWithCliffGuard(
          state,
          u,
          (sepVec.x / sepMag) * slideSpeed,
          (sepVec.z / sepMag) * slideSpeed,
          dt,
          w,
          h
        );
        if (slid) {
          fogDirty = true;
        }
        if (didAttack || u.attackFlashTimer > 0) {
          u.vx = savedVx;
          u.vz = savedVz;
        }
      }

      if (didMove) {
        fogDirty = true;
        u.animState = 'MOVE';
        u.state = 'MOVING';
        u.animPhase = ((u.animPhase || 0) + dt * speed * 2.6) % (Math.PI * 2);
      } else if (didAttack || u.attackFlashTimer > 0) {
        u.animState = 'ATTACK';
        u.state = 'ATTACKING';
        u.animPhase = ((u.animPhase || 0) + dt * 6.0) % (Math.PI * 2);
      } else {
        u.animState = 'IDLE';
        if (u.order === 'IDLE') u.state = 'IDLE';
        u.animPhase = ((u.animPhase || 0) + dt * 1.6) % (Math.PI * 2);
      }
      u.animTime = (u.animTime || 0) + dt;
    }

    if (fogDirty && typeof state.updateFogOfWar === 'function') {
      state.updateFogOfWar();
    }
  }

  _stepDefenseTowers(state, dt) {
    const buildings = state.buildings || [];
    const infectedList = state.infectedUnits || state.infected || [];
    const hgBonus = state.config.world_config.high_ground_range_bonus || 2.0;

    for (let i = 0; i < buildings.length; i++) {
      const b = buildings[i];
      if (!b || b._removed || b.state !== 'ACTIVE' || b.hp <= 0) continue;

      const bType = b.typeId || b.type;
      const spec = state.config.buildings[bType];
      if (!spec || !spec.combat) continue;

      const combat = spec.combat;
      const unpowered = b.isPowered === false;
      const effCooldown = unpowered ? combat.cooldown_sec * 2.0 : combat.cooldown_sec;
      b.baseCooldownSec = combat.cooldown_sec;
      b.effectiveCooldownSec = effCooldown;
      b.cooldownSec = effCooldown;

      b.attackTimer = Math.max(0, (b.attackTimer || 0) - dt);
      b.attackFlashTimer = Math.max(0, (b.attackFlashTimer || 0) - dt);
      b.attackAnimTimer = b.attackFlashTimer;
      if (b.flameTimer !== undefined) {
        b.flameTimer = Math.max(0, b.flameTimer - dt);
        b.isFiring = b.flameTimer > 0;
      }

      // Oil-starved flame_tower cannot ignite
      if (bType === 'flame_tower' && b.starved) {
        b.isFiring = false;
        b.targetX = undefined;
        b.targetZ = undefined;
        continue;
      }

      const cx = b.cx;
      const cz = b.cz;
      const by = getSmoothElevation(state, cx, cz);
      b.y = by;

      const maxQueryR = combat.range + hgBonus + 2.0;
      const nearby = this.infectedHash.queryRadius(cx, cz, maxQueryR, this._queryScratch);
      let bestTarget = null;
      let bestDist = Infinity;

      for (let k = 0; k < nearby.length; k++) {
        const cand = infectedList[nearby[k]];
        if (!cand || cand.hp <= 0) continue;
        const d = Math.hypot(cand.x - cx, cand.z - cz);
        if (d >= bestDist) continue;
        const effR = getEffectiveRange(b, cand, state);
        if (d <= effR && hasLineOfSight(b, cand, state)) {
          bestDist = d;
          bestTarget = cand;
        }
      }

      if (!bestTarget) {
        b.targetX = undefined;
        b.targetZ = undefined;
        continue;
      }

      const yaw = Math.atan2(bestTarget.x - cx, bestTarget.z - cz);
      b.facingYaw = yaw;
      b.facingAngle = yaw;
      b.aimAngle = yaw;
      b.rotY = yaw;
      b.dirX = Math.sin(yaw);
      b.dirZ = Math.cos(yaw);
      b.targetX = bestTarget.x;
      b.targetZ = bestTarget.z;

      if (b.attackTimer <= 0) {
        b.attackTimer = effCooldown;
        b.cooldown = effCooldown;
        b.attackFlashTimer = 0.16;
        b.attackAnimTimer = 0.16;

        if (combat.noise_per_shot > 0) {
          addNoise(state, Math.floor(cx), Math.floor(cz), combat.noise_per_shot);
        }

        if (combat.aoe_type === 'cone') {
          const coneDeg = combat.cone_angle_deg || 60;
          const halfConeRad = (coneDeg * 0.5 * Math.PI) / 180.0;
          const inArea = this.infectedHash.queryRadius(cx, cz, maxQueryR, this._coneScratch);

          for (let c = 0; c < inArea.length; c++) {
            const foe = infectedList[inArea[c]];
            if (!foe || foe.hp <= 0) continue;
            const fd = Math.hypot(foe.x - cx, foe.z - cz);
            const effR = getEffectiveRange(b, foe, state);
            if (fd > effR) continue;
            const angToFoe = Math.atan2(foe.x - cx, foe.z - cz);
            if (fd > 0.4 && angleDiff(angToFoe, yaw) > halfConeRad) continue;
            if (!hasLineOfSight(b, foe, state)) continue;
            this._applyDamageToInfected(state, foe, combat.damage);
          }

          const fireRange = getEffectiveRange(b, bestTarget, state);
          b.flameTimer = 0.28;
          b.isFiring = true;
          this._emitFlameEvent(state, cx, by + 1.35, cz, yaw, fireRange, coneDeg);
          if (Array.isArray(state.audioEvents)) {
            state.audioEvents.push({ type: 'flame', x: cx, z: cz });
          }
        } else {
          this._applyDamageToInfected(state, bestTarget, combat.damage);
          this._emitProjectile(
            state,
            cx,
            by + 1.65,
            cz,
            bestTarget.x,
            (bestTarget.y || 0) + 0.75,
            bestTarget.z,
            32,
            'ballista'
          );
          if (Array.isArray(state.audioEvents)) {
            state.audioEvents.push({ type: 'ballista', x: cx, z: cz });
          }
        }
      }
    }
  }

  _executeSpitterAoE(state, spitter, impactX, impactY, impactZ, damage, aoeRadius) {
    const isArquebus = (spitter.typeId || spitter.type) === 'spitter';
    const friendlyList = state.friendlyUnits || state.units || [];
    const nearUnits = this.friendlyHash.queryRadius(impactX, impactZ, aoeRadius + 0.4, this._coneScratch);
    for (let i = 0; i < nearUnits.length; i++) {
      const fu = friendlyList[nearUnits[i]];
      if (!fu || fu.hp <= 0) continue;
      if (Math.hypot(fu.x - impactX, fu.z - impactZ) <= aoeRadius + (fu.radius || 0.25)) {
        let unitDmg = damage;
        if (isArquebus) {
          const fuY = typeof fu.y === 'number' ? fu.y : getSmoothElevation(state, fu.x, fu.z);
          unitDmg *= this._computeArquebusCoverMultiplier(state, spitter, fu.x, fu.z, fuY, null);
          if ((fu.typeId || fu.type) === 'soldier') {
            unitDmg *= SOLDIER_SHIELD_ARQUEBUS_MULT;
          }
        }
        this._applyDamageToFriendlyUnit(state, fu, unitDmg);
      }
    }

    const nearBlds = this.buildingHash.queryRadius(impactX, impactZ, aoeRadius + 3.0, this._bQueryScratch);
    for (let i = 0; i < nearBlds.length; i++) {
      const b = nearBlds[i];
      if (!b || b._removed || b.state === 'INFECTED_RUIN' || b.hp <= 0) continue;
      const bType = b.typeId || b.type;
      const bSpec = state.config.buildings[bType];
      const bw = b.w || (bSpec ? bSpec.footprint[0] : 1);
      const bh = b.h || (bSpec ? bSpec.footprint[1] : 1);
      const surf = pointToBuildingSurface(impactX, impactZ, b, bw, bh, this._surfScratch);
      if (surf.dist <= aoeRadius) {
        let bldDmg = damage;
        if (isArquebus && bType !== 'wall_wood' && bType !== 'wall_stone') {
          const bY = typeof b.y === 'number' ? b.y : getSmoothElevation(state, b.cx, b.cz);
          const clampX = spitter.x < b.x ? b.x : spitter.x > b.x + bw ? b.x + bw : spitter.x;
          const clampZ = spitter.z < b.z ? b.z : spitter.z > b.z + bh ? b.z + bh : spitter.z;
          bldDmg *= this._computeArquebusCoverMultiplier(state, spitter, clampX, clampZ, bY, b);
        }
        damageBuilding(state, b, bldDmg);
      }
    }

    this._emitProjectile(
      state,
      spitter.x,
      spitter.y + 0.95,
      spitter.z,
      impactX,
      impactY + 0.4,
      impactZ,
      34,
      'arquebus'
    );
    if (Array.isArray(state.audioEvents)) {
      state.audioEvents.push({ type: 'arquebus', x: spitter.x, z: spitter.z });
    }
  }

  _stepInfectedHorde(state, dt, w, h, primaryTarget) {
    const infectedList = state.infectedUnits || state.infected || [];
    const friendlyList = state.friendlyUnits || state.units || [];

    for (let i = 0; i < infectedList.length; i++) {
      const u = infectedList[i];
      if (!u || u.hp <= 0) continue;

      const uType = u.typeId || u.type;
      const spec = state.config.units.infected[uType];
      if (!spec) continue;

      u.y = getSmoothElevation(state, u.x, u.z);
      u.attackTimer = Math.max(0, (u.attackTimer || 0) - dt);
      u.attackFlashTimer = Math.max(0, (u.attackFlashTimer || 0) - dt);
      u.attackAnimTimer = u.attackFlashTimer;

      const speed = u.speed ?? spec.speed_tiles_per_sec;
      const range = u.range ?? spec.range;
      const isRanged = range > 2.0;
      const aggroR = u.aggroRange ?? spec.aggro_range ?? 7.0;
      const radius = u.radius ?? spec.radius ?? 0.28;
      const cooldownSec = u.cooldownSec ?? spec.cooldown_sec;
      const damage = u.damage ?? spec.damage;
      const aoeRadius = u.aoeRadius ?? spec.aoe_radius ?? 0;

      // 1. Scan friendly units & buildings within aggro/attack range
      let attackUnit = null;
      let attackUnitDist = Infinity;
      let chaseUnit = null;
      let chaseUnitDist = Infinity;

      const uTerrain = state.terrain[Math.floor(u.z) * w + Math.floor(u.x)];

      const nearUnits = this.friendlyHash.queryRadius(u.x, u.z, Math.max(aggroR, range) + 0.5, this._queryScratch);
      for (let k = 0; k < nearUnits.length; k++) {
        const fu = friendlyList[nearUnits[k]];
        if (!fu || fu.hp <= 0) continue;
        const d = Math.hypot(fu.x - u.x, fu.z - u.z);
        const fuY = getSmoothElevation(state, fu.x, fu.z);

        // Check if immediately attackable (allow front-rank melee contact across ~0.82m personal-space body boundary)
        if (isRanged) {
          const effR = getEffectiveRange(u, fu, state);
          if (d <= effR && d < attackUnitDist && hasLineOfSight(u, fu, state)) {
            attackUnit = fu;
            attackUnitDist = d;
          }
        } else {
          const maxRange =
            (uTerrain === 8 || uTerrain === 10) && fuY >= u.y + 0.9
              ? 0.55
              : range + (fu.radius || 0.28) * 0.75;
          if (d <= maxRange && Math.abs(u.y - fuY) <= 0.28) {
            if (d < attackUnitDist) {
              attackUnit = fu;
              attackUnitDist = d;
            }
          }
        }

        if (d <= aggroR && d < chaseUnitDist) {
          chaseUnit = fu;
          chaseUnitDist = d;
        }
      }

      let attackNonWallBld = null;
      let attackNonWallSurfX = 0;
      let attackNonWallSurfZ = 0;
      let attackNonWallDist = Infinity;

      let candidateWall = null;
      let candidateWallSurfX = 0;
      let candidateWallSurfZ = 0;
      let candidateWallDist = Infinity;

      let chaseBuilding = null;
      let chaseBldDist = Infinity;

      const nearBlds = this.buildingHash.queryRadius(u.x, u.z, Math.max(aggroR, range) + 3.0, this._bQueryScratch);
      for (let k = 0; k < nearBlds.length; k++) {
        const b = nearBlds[k];
        if (!b || b._removed || b.state === 'INFECTED_RUIN' || b.hp <= 0) continue;
        const bType = b.typeId || b.type;
        const isWall = bType === 'wall_wood' || bType === 'wall_stone';
        const bSpec = state.config.buildings[bType];
        const bw = b.w || (bSpec ? bSpec.footprint[0] : 1);
        const bh = b.h || (bSpec ? bSpec.footprint[1] : 1);
        const surf = pointToBuildingSurface(u.x, u.z, b, bw, bh, this._surfScratch);
        const bY = b.y !== undefined ? b.y : getSmoothElevation(state, b.cx, b.cz);

        if (isWall) {
          // Walls are ONLY candidate obstacles to breach when blocking the FlowField path (never chased or randomly shot!)
          const wallReach = isRanged ? Math.min(2.1, range) : range + 0.14;
          if (surf.dist <= wallReach && Math.abs(u.y - bY) <= 0.35 && surf.dist < candidateWallDist) {
            if (!isRanged || hasLineOfSight(u, b, state)) {
              candidateWall = b;
              candidateWallDist = surf.dist;
              candidateWallSurfX = surf.x;
              candidateWallSurfZ = surf.z;
            }
          }
          continue;
        }

        if (isRanged) {
          const surfTarget = this._surfTargetScratch;
          surfTarget.x = surf.x;
          surfTarget.z = surf.z;
          surfTarget.y = bY;
          const effR = getEffectiveRange(u, surfTarget, state);
          if (surf.dist <= effR && surf.dist < attackNonWallDist && hasLineOfSight(u, surfTarget, state)) {
            attackNonWallBld = b;
            attackNonWallDist = surf.dist;
            attackNonWallSurfX = surf.x;
            attackNonWallSurfZ = surf.z;
          }
        } else {
          const effMeleeRange =
            (uTerrain === 8 || uTerrain === 10) && bY >= u.y + 0.9 ? 0.25 : range + 0.14;
          if (surf.dist <= effMeleeRange && Math.abs(u.y - bY) <= 0.28) {
            if (surf.dist < attackNonWallDist) {
              attackNonWallBld = b;
              attackNonWallDist = surf.dist;
              attackNonWallSurfX = surf.x;
              attackNonWallSurfZ = surf.z;
            }
          }
        }

        // Aggro-chase ONLY real colony/defense structures — NEVER turn off an open gate path to chase empty walls!
        if (surf.dist <= aggroR && surf.dist < chaseBldDist) {
          chaseBuilding = b;
          chaseBldDist = surf.dist;
        }
      }

      // 2. Determine navigation goal & FlowField direction FIRST so we know whether any wall actually blocks our route
      let goalX = null;
      let goalZ = null;
      let usePrimaryFlow = false;

      if (chaseUnit && (!chaseBuilding || chaseUnitDist <= chaseBldDist)) {
        goalX = chaseUnit.x;
        goalZ = chaseUnit.z;
      } else if (chaseBuilding) {
        goalX = chaseBuilding.cx;
        goalZ = chaseBuilding.cz;
      } else if (
        Number.isFinite(u.targetX) &&
        Number.isFinite(u.targetZ) &&
        (!u.isWave ||
          Math.abs(u.targetX - primaryTarget.x) > 1.5 ||
          Math.abs(u.targetZ - primaryTarget.z) > 1.5)
      ) {
        goalX = u.targetX;
        goalZ = u.targetZ;
      } else if (u.isWave || u.marchToBase) {
        usePrimaryFlow = true;
        goalX = primaryTarget.x;
        goalZ = primaryTarget.z;
      } else if (Number.isFinite(u.noiseTargetX) && Number.isFinite(u.noiseTargetZ)) {
        const nd = Math.hypot(u.noiseTargetX - u.x, u.noiseTargetZ - u.z);
        if (nd <= 1.15) {
          u.noiseTargetX = null;
          u.noiseTargetZ = null;
        } else {
          goalX = u.noiseTargetX;
          goalZ = u.noiseTargetZ;
        }
      }

      let flowX = 0;
      let flowZ = 0;
      if (goalX !== null && goalZ !== null) {
        if (usePrimaryFlow) {
          this.flowField.sampleDirection(u.x, u.z, this._dirScratch);
          flowX = this._dirScratch.x;
          flowZ = this._dirScratch.z;
        } else if (this._needsPathfinding(state, u.x, u.z, goalX, goalZ)) {
          const auxField = this._getGoalFlowField(state, goalX, goalZ);
          auxField.sampleDirection(u.x, u.z, this._dirScratch);
          flowX = this._dirScratch.x;
          flowZ = this._dirScratch.z;
        } else {
          const gdx = goalX - u.x;
          const gdz = goalZ - u.z;
          const gDist = Math.hypot(gdx, gdz);
          if (gDist > 1e-4) {
            flowX = gdx / gDist;
            flowZ = gdz / gDist;
          }
        }

        if (flowX === 0 && flowZ === 0) {
          const gdx = goalX - u.x;
          const gdz = goalZ - u.z;
          const gDist = Math.hypot(gdx, gdz);
          if (gDist > 1e-4) {
            flowX = gdx / gDist;
            flowZ = gdz / gDist;
          }
        }
      }

      // Decide final building target: attack real colony buildings freely, or attack a wall ONLY if it blocks our FlowField path!
      let attackBuilding = attackNonWallBld;
      let attackBldSurfX = attackNonWallSurfX;
      let attackBldSurfZ = attackNonWallSurfZ;
      let attackBldDist = attackNonWallDist;

      if (
        !attackBuilding &&
        candidateWall &&
        this._doesFlowBreachWall(state, u, candidateWall, flowX, flowZ, w, h)
      ) {
        attackBuilding = candidateWall;
        attackBldSurfX = candidateWallSurfX;
        attackBldSurfZ = candidateWallSurfZ;
        attackBldDist = candidateWallDist;
      }

      // 3. Compute Personal-Space Separation against both Japanese comrades & Joseon defenders (active in BOTH attack & march!)
      let sepX = 0;
      let sepZ = 0;
      let flankBias = 0;
      const neighbors = this.infectedHash.queryRadius(u.x, u.z, radius * 3.4 + 0.45, this._sepScratch);
      let sepCount = 0;

      for (let n = 0; n < neighbors.length && sepCount < 12; n++) {
        const nIdx = neighbors[n];
        if (nIdx === i) continue;
        const other = infectedList[nIdx];
        if (!other || other.hp <= 0) continue;
        if (Math.abs((u.y || 0) - (other.y || 0)) > 0.75) continue;

        const minSep = (radius + (other.radius || 0.28)) * 1.5;
        const dx = u.x - other.x;
        const dz = u.z - other.z;
        const dSq = dx * dx + dz * dz;
        if (dSq < minSep * minSep) {
          sepCount++;
          if (dSq > 1e-6) {
            const d = Math.sqrt(dSq);
            const push = (minSep - d) / minSep;
            // Steep quadratic repulsion at close range so marching ranks never compress into 1 blob
            const weight = 1.0 + push * 2.2;
            sepX += (dx / d) * push * weight;
            sepZ += (dz / d) * push * weight;

            // If a comrade is directly ahead along our flow vector, cancel forward push through their back!
            const aheadX = -dx / d;
            const aheadZ = -dz / d;
            const flowIntoAhead = flowX * aheadX + flowZ * aheadZ;
            if (flowIntoAhead > 0.2 && d < minSep * 0.96) {
              const blockFrac = Math.min(1.0, push * 2.4);
              flowX -= aheadX * flowIntoAhead * blockFrac;
              flowZ -= aheadZ * flowIntoAhead * blockFrac;
              flankBias += (i & 1 ? 1 : -1) * (0.45 + push * 0.65);
            } else if (other.animState === 'ATTACK') {
              flankBias += (i & 1 ? 1 : -1) * push * 0.5;
            }
          } else {
            const ang = (((i + 1) * 137.508) * Math.PI) / 180.0;
            sepX += Math.cos(ang) * 0.8;
            sepZ += Math.sin(ang) * 0.8;
          }
        }
      }

      // Physical body collision against friendly Joseon soldiers so enemies cannot stack inside defenders!
      const closeDefenders = this.friendlyHash.queryRadius(u.x, u.z, radius * 3.0 + 0.45, this._sepEnemyScratch);
      for (let f = 0; f < closeDefenders.length && f < 6; f++) {
        const fu = friendlyList[closeDefenders[f]];
        if (!fu || fu.hp <= 0) continue;
        if (Math.abs((u.y || 0) - (fu.y || 0)) > 0.75) continue;
        const minSep = (radius + (fu.radius || 0.28)) * 1.44;
        const dx = u.x - fu.x;
        const dz = u.z - fu.z;
        const dSq = dx * dx + dz * dz;
        if (dSq < minSep * minSep && dSq > 1e-6) {
          const d = Math.sqrt(dSq);
          const push = ((minSep - d) / minSep) * 1.35;
          sepX += (dx / d) * push;
          sepZ += (dz / d) * push;
        }
      }

      // 4. Execute immediate attack if a valid unit or path-blocking wall/building is within weapon range
      const chooseUnitOverBld = attackUnit && (!attackBuilding || attackUnitDist <= attackBldDist + 0.35);
      if (chooseUnitOverBld || attackBuilding) {
        // Maintain personal-space separation even while attacking so 10 attackers spread into an arc instead of 1 blob!
        const sepMag = Math.hypot(sepX, sepZ);
        if (sepMag > 0.03) {
          const slideSpeed = Math.min(2.2, sepMag * 3.2);
          this._moveUnitWithCliffGuard(
            state,
            u,
            (sepX / sepMag) * slideSpeed,
            (sepZ / sepMag) * slideSpeed,
            dt,
            w,
            h
          );
        }
        u.vx = 0;
        u.vz = 0;
        const tx = chooseUnitOverBld ? attackUnit.x : attackBldSurfX;
        const tz = chooseUnitOverBld ? attackUnit.z : attackBldSurfZ;
        const ty = chooseUnitOverBld
          ? attackUnit.y || 0
          : attackBuilding.y !== undefined
            ? attackBuilding.y
            : getSmoothElevation(state, tx, tz);
        const yaw = Math.atan2(tx - u.x, tz - u.z);
        u.facingYaw = yaw;
        u.facingAngle = yaw;
        u.rotY = yaw;

        if (u.attackTimer <= 0) {
          u.attackTimer = cooldownSec;
          u.attackFlashTimer = 0.14;
          u.attackAnimTimer = 0.14;

          if (aoeRadius > 0) {
            this._executeSpitterAoE(state, u, tx, ty, tz, damage, aoeRadius);
          } else if (chooseUnitOverBld) {
            let unitDmg = damage;
            if (uType === 'spitter') {
              const fuY =
                typeof attackUnit.y === 'number'
                  ? attackUnit.y
                  : getSmoothElevation(state, attackUnit.x, attackUnit.z);
              unitDmg *= this._computeArquebusCoverMultiplier(state, u, attackUnit.x, attackUnit.z, fuY, null);
              if ((attackUnit.typeId || attackUnit.type) === 'soldier') {
                unitDmg *= SOLDIER_SHIELD_ARQUEBUS_MULT;
              }
              this._emitProjectile(state, u.x, u.y + 0.95, u.z, tx, ty + 0.4, tz, 34, 'arquebus');
              if (Array.isArray(state.audioEvents)) {
                state.audioEvents.push({ type: 'arquebus', x: u.x, z: u.z });
              }
            }
            this._applyDamageToFriendlyUnit(state, attackUnit, unitDmg);
          } else {
            let bldDmg = damage;
            if (uType === 'spitter') {
              const bType = attackBuilding.typeId || attackBuilding.type;
              if (bType !== 'wall_wood' && bType !== 'wall_stone') {
                bldDmg *= this._computeArquebusCoverMultiplier(
                  state,
                  u,
                  attackBldSurfX,
                  attackBldSurfZ,
                  ty,
                  attackBuilding
                );
              }
              this._emitProjectile(state, u.x, u.y + 0.95, u.z, tx, ty + 0.4, tz, 34, 'arquebus');
              if (Array.isArray(state.audioEvents)) {
                state.audioEvents.push({ type: 'arquebus', x: u.x, z: u.z });
              }
            }
            damageBuilding(state, attackBuilding, bldDmg);
          }
        }

        u.animState = 'ATTACK';
        u.state = 'ATTACKING';
        u.animPhase = ((u.animPhase || 0) + dt * 6.5) % (Math.PI * 2);
        u.animTime = (u.animTime || 0) + dt;
        continue;
      }

      if (goalX === null || goalZ === null) {
        if (Math.abs(sepX) > 0.03 || Math.abs(sepZ) > 0.03) {
          const sepMag = Math.hypot(sepX, sepZ);
          const slideSpeed = Math.min(1.8, sepMag * 2.8);
          this._moveUnitWithCliffGuard(
            state,
            u,
            (sepX / sepMag) * slideSpeed,
            (sepZ / sepMag) * slideSpeed,
            dt,
            w,
            h
          );
        }
        u.vx = 0;
        u.vz = 0;
        u.animState = 'IDLE';
        u.state = 'IDLE';
        u.animPhase = ((u.animPhase || 0) + dt * 1.4) % (Math.PI * 2);
        u.animTime = (u.animTime || 0) + dt;
        continue;
      }

      // Blend FlowField direction + strong personal-space Boids separation + flank wrap around engaged front rank
      const perpX = -flowZ * flankBias;
      const perpZ = flowX * flankBias;
      let steerX = flowX + sepX * 1.38 + perpX;
      let steerZ = flowZ + sepZ * 1.38 + perpZ;
      const steerLen = Math.hypot(steerX, steerZ);
      if (steerLen > 1e-5) {
        steerX /= steerLen;
        steerZ /= steerLen;
      }

      // 5. Move with strict canStepBetween cliff & occupancy guard (0 cliff violations!)
      const didMove = this._moveUnitWithCliffGuard(state, u, steerX * speed, steerZ * speed, dt, w, h);

      if (didMove) {
        const yaw = Math.atan2(u.vx, u.vz);
        u.facingYaw = yaw;
        u.facingAngle = yaw;
        u.rotY = yaw;
        u.animState = 'MOVE';
        u.state = u.isWave ? 'WAVE_ADVANCE' : 'MOVING';
        u.animPhase = ((u.animPhase || 0) + dt * speed * 2.8) % (Math.PI * 2);
      } else {
        u.animState = 'IDLE';
        u.animPhase = ((u.animPhase || 0) + dt * 1.5) % (Math.PI * 2);
      }
      u.animTime = (u.animTime || 0) + dt;
    }
  }

  _tryDisplaceUnitClamped(state, u, dx, dz, w, h) {
    if (Math.abs(dx) < 1e-5 && Math.abs(dz) < 1e-5) return false;
    const fromTx = Math.floor(u.x);
    const fromTz = Math.floor(u.z);
    const candX = u.x + dx;
    const candZ = u.z + dz;
    if (this._canEnterPosition(state, fromTx, fromTz, candX, candZ, w, h)) {
      u.x = candX;
      u.z = candZ;
      u.y = getSmoothElevation(state, u.x, u.z);
      return true;
    }
    if (Math.abs(dx) > 1e-5 && this._canEnterPosition(state, fromTx, fromTz, candX, u.z, w, h)) {
      u.x = candX;
      u.y = getSmoothElevation(state, u.x, u.z);
      return true;
    }
    if (Math.abs(dz) > 1e-5 && this._canEnterPosition(state, fromTx, fromTz, u.x, candZ, w, h)) {
      u.z = candZ;
      u.y = getSmoothElevation(state, u.x, u.z);
      return true;
    }
    return false;
  }

  _enforceHardPersonalSpace(state, w, h) {
    const friendlyList = state.friendlyUnits || state.units || [];
    const infectedList = state.infectedUnits || state.infected || [];

    // Refresh SpatialHashes at post-move coordinates (O(N), zero allocations)
    this.friendlyHash.clear();
    for (let i = 0; i < friendlyList.length; i++) {
      const u = friendlyList[i];
      if (u && u.hp > 0) this.friendlyHash.insert(i, u.x, u.z);
    }
    this.infectedHash.clear();
    for (let i = 0; i < infectedList.length; i++) {
      const u = infectedList[i];
      if (u && u.hp > 0) this.infectedHash.insert(i, u.x, u.z);
    }

    // 1. Friendly <-> Friendly hard spacing (~0.84m - 0.92m per soldier)
    for (let i = 0; i < friendlyList.length; i++) {
      const a = friendlyList[i];
      if (!a || a.hp <= 0) continue;
      const ra = a.radius || 0.28;
      const near = this.friendlyHash.queryRadius(a.x, a.z, 1.25, this._sepScratch);
      for (let k = 0; k < near.length && k < 8; k++) {
        const j = near[k];
        if (j <= i) continue;
        const b = friendlyList[j];
        if (!b || b.hp <= 0) continue;
        if (Math.abs((a.y || 0) - (b.y || 0)) > 0.75) continue;
        const minD = (ra + (b.radius || 0.28)) * 1.52;
        const dx = a.x - b.x;
        const dz = a.z - b.z;
        const dSq = dx * dx + dz * dz;
        if (dSq < minD * minD) {
          let nx;
          let nz;
          let overlap;
          if (dSq > 1e-6) {
            const d = Math.sqrt(dSq);
            nx = dx / d;
            nz = dz / d;
            overlap = minD - d;
          } else {
            const ang = (((i + 1) * 137.508) * Math.PI) / 180.0;
            nx = Math.cos(ang);
            nz = Math.sin(ang);
            overlap = minD * 0.5;
          }
          const corr = Math.min(0.16, overlap * 0.48);
          this._tryDisplaceUnitClamped(state, a, nx * corr, nz * corr, w, h);
          this._tryDisplaceUnitClamped(state, b, -nx * corr, -nz * corr, w, h);
        }
      }
    }

    // 2. Japanese <-> Japanese & Japanese <-> Friendly hard spacing (~0.75m - 1.02m per soldier)
    for (let i = 0; i < infectedList.length; i++) {
      const a = infectedList[i];
      if (!a || a.hp <= 0) continue;
      const ra = a.radius || 0.28;

      const nearInf = this.infectedHash.queryRadius(a.x, a.z, 1.22, this._sepScratch);
      for (let k = 0; k < nearInf.length && k < 8; k++) {
        const j = nearInf[k];
        if (j <= i) continue;
        const b = infectedList[j];
        if (!b || b.hp <= 0) continue;
        if (Math.abs((a.y || 0) - (b.y || 0)) > 0.75) continue;
        const minD = (ra + (b.radius || 0.28)) * 1.38;
        const dx = a.x - b.x;
        const dz = a.z - b.z;
        const dSq = dx * dx + dz * dz;
        if (dSq < minD * minD) {
          let nx;
          let nz;
          let overlap;
          if (dSq > 1e-6) {
            const d = Math.sqrt(dSq);
            nx = dx / d;
            nz = dz / d;
            overlap = minD - d;
          } else {
            const ang = (((i + 1) * 137.508) * Math.PI) / 180.0;
            nx = Math.cos(ang);
            nz = Math.sin(ang);
            overlap = minD * 0.5;
          }
          const corr = Math.min(0.18, overlap * 0.52);
          const aAttacking = a.animState === 'ATTACK';
          const bAttacking = b.animState === 'ATTACK';
          const wA = aAttacking && !bAttacking ? 0.22 : !aAttacking && bAttacking ? 0.78 : 0.5;
          const wB = 1.0 - wA;
          this._tryDisplaceUnitClamped(state, a, nx * corr * 2.0 * wA, nz * corr * 2.0 * wA, w, h);
          this._tryDisplaceUnitClamped(state, b, -nx * corr * 2.0 * wB, -nz * corr * 2.0 * wB, w, h);
        }
      }

      const nearFr = this.friendlyHash.queryRadius(a.x, a.z, 1.2, this._sepEnemyScratch);
      for (let k = 0; k < nearFr.length && k < 4; k++) {
        const fu = friendlyList[nearFr[k]];
        if (!fu || fu.hp <= 0) continue;
        if (Math.abs((a.y || 0) - (fu.y || 0)) > 0.75) continue;
        const minD = (ra + (fu.radius || 0.28)) * 1.4;
        const dx = a.x - fu.x;
        const dz = a.z - fu.z;
        const dSq = dx * dx + dz * dz;
        if (dSq < minD * minD && dSq > 1e-6) {
          const d = Math.sqrt(dSq);
          const nx = dx / d;
          const nz = dz / d;
          const corr = Math.min(0.16, (minD - d) * 0.8);
          // Braced Joseon shield-wall holds ground while enemy stops cleanly outside shield radius
          this._tryDisplaceUnitClamped(state, a, nx * corr * 0.88, nz * corr * 0.88, w, h);
          this._tryDisplaceUnitClamped(state, fu, -nx * corr * 0.12, -nz * corr * 0.12, w, h);
        }
      }
    }
  }

  _compactDeadUnitsAndVfx(state, dt) {
    // 1. Compact dead infected in-place (O(N), zero allocations)
    const infectedList = state.infectedUnits || state.infected;
    if (Array.isArray(infectedList)) {
      let writeIdx = 0;
      for (let i = 0; i < infectedList.length; i++) {
        const u = infectedList[i];
        if (u && u.hp > 0) {
          infectedList[writeIdx++] = u;
        }
      }
      infectedList.length = writeIdx;
    }

    // 2. Compact dead friendly units in-place & refresh pools if any died
    const friendlyList = state.friendlyUnits || state.units;
    if (Array.isArray(friendlyList)) {
      const prevLen = friendlyList.length;
      let writeIdx = 0;
      for (let i = 0; i < friendlyList.length; i++) {
        const u = friendlyList[i];
        if (u && u.hp > 0) {
          friendlyList[writeIdx++] = u;
        } else if (u && state.selectedUnitIds instanceof Set) {
          state.selectedUnitIds.delete(u.id);
        }
      }
      friendlyList.length = writeIdx;
      if (writeIdx !== prevLen) {
        if (typeof state.recomputePoolsAndIncome === 'function') state.recomputePoolsAndIncome();
        if (typeof state.updateFogOfWar === 'function') state.updateFogOfWar();
      }
    }

    // 3. Step & compact projectiles
    if (Array.isArray(state.projectiles)) {
      let wIdx = 0;
      for (let i = 0; i < state.projectiles.length; i++) {
        const p = state.projectiles[i];
        if (!p) continue;
        p.ttl -= dt;
        if (p.ttl > 0) {
          p.x += (p.vx || 0) * dt;
          p.y += (p.vy || 0) * dt;
          p.z += (p.vz || 0) * dt;
          state.projectiles[wIdx++] = p;
        }
      }
      state.projectiles.length = wIdx;
    }

    // 4. Step & compact flameEvents
    if (Array.isArray(state.flameEvents)) {
      let wIdx = 0;
      for (let i = 0; i < state.flameEvents.length; i++) {
        const f = state.flameEvents[i];
        if (!f) continue;
        f.ttl -= dt;
        if (f.ttl > 0) {
          state.flameEvents[wIdx++] = f;
        }
      }
      state.flameEvents.length = wIdx;
    }

    // 5. Step & compact bloodDecals
    if (Array.isArray(state.bloodDecals)) {
      let wIdx = 0;
      for (let i = 0; i < state.bloodDecals.length; i++) {
        const b = state.bloodDecals[i];
        if (!b) continue;
        b.ttl = (b.ttl ?? 12.0) - dt;
        if (b.ttl > 0) {
          state.bloodDecals[wIdx++] = b;
        }
      }
      state.bloodDecals.length = wIdx;
    }
  }

  /**
   * Advances 1 fixed simulation step of colony construction/training/research, acoustic aggro & decay,
   * 120x120 Flow Field + Spatial Hash Boids horde navigation, friendly squad & defense tower combat.
   */
  step(dtOrState, secondTickedOrDt = false, maybeSecondTicked = false) {
    let state = this.state;
    let dt = dtOrState;
    let secondTicked = extractSecondTicked(secondTickedOrDt);

    if (dtOrState && typeof dtOrState === 'object') {
      state = dtOrState;
      this.state = state;
      dt = secondTickedOrDt;
      secondTicked = extractSecondTicked(maybeSecondTicked);
    }

    if (!state || typeof dt !== 'number' || dt <= 0) return;
    if ((state.clock && state.clock.isPaused) || state.isPaused || state.paused) return;
    if (state.gameStatus && state.gameStatus !== 'PLAYING') return;

    this._tickCounter++;
    this._auxRebuildsThisFrame = 0;

    if (!state.flowField) {
      state.flowField = this.flowField;
    }

    const w = getGridWidth(state);
    const h = getGridHeight(state);

    // 1. Advance constructing buildings, barracks trainQueue, and active research timer
    this._advanceColonyProductionAndResearch(state, dt);

    // 2. Evaluate wave warnings & scheduled wave spawns
    tickWaves(state);

    // 3. On 1.0s tick: FIRST scan noiseGrid >= 20.0 for ambient infected, THEN decay noiseGrid
    if (secondTicked) {
      this._scanAmbientNoiseAggro(state);
      tickNoise1Sec(state);
    }

    // 4. Rebuild primary 120x120 FlowField when dirty or uninitialized
    const primaryTarget = this._resolvePrimaryFlowTarget(state);
    if (
      !this._flowFieldInitialized ||
      (state.dirty && state.dirty.flowField) ||
      this.flowField.targetX !== Math.floor(primaryTarget.x) ||
      this.flowField.targetZ !== Math.floor(primaryTarget.z)
    ) {
      this.flowField.rebuild(state, primaryTarget.x, primaryTarget.z);
      this._flowFieldInitialized = true;
      this._mapVersion++;
      if (state.dirty) {
        state.dirty.flowField = false;
      }
    }

    // 5. Populate zero-allocation Spatial Hashes for infected, friendly units & buildings
    this.infectedHash.clear();
    const infectedList = state.infectedUnits || state.infected || [];
    for (let i = 0; i < infectedList.length; i++) {
      const u = infectedList[i];
      if (u && u.hp > 0) {
        this.infectedHash.insert(i, u.x, u.z);
      }
    }

    this.friendlyHash.clear();
    const friendlyList = state.friendlyUnits || state.units || [];
    for (let i = 0; i < friendlyList.length; i++) {
      const u = friendlyList[i];
      if (u && u.hp > 0) {
        this.friendlyHash.insert(i, u.x, u.z);
      }
    }

    this.buildingHash.clear();
    const buildings = state.buildings || [];
    for (let i = 0; i < buildings.length; i++) {
      const b = buildings[i];
      if (b && !b._removed && b.state !== 'INFECTED_RUIN' && b.hp > 0) {
        this.buildingHash.insert(b, b.cx, b.cz);
      }
    }

    // 6. Execute friendly unit combat & movement, defense tower combat, and infected horde AI
    this._stepFriendlyUnits(state, dt, w, h);
    this._stepDefenseTowers(state, dt);
    this._stepInfectedHorde(state, dt, w, h, primaryTarget);

    // 6b. Enforce hard personal-space collision spacing so every soldier occupies distinct ground space
    this._enforceHardPersonalSpace(state, w, h);

    // 7. Compact dead units & step transient VFX/decals
    this._compactDeadUnitsAndVfx(state, dt);

    // 8. Final Victory / Defeat evaluation
    if (typeof state.checkVictoryDefeat === 'function') {
      state.checkVictoryDefeat();
    } else {
      tickWaves(state);
    }
  }
}
