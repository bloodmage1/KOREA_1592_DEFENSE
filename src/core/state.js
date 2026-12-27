// src/core/state.js — Authoritative Deterministic 3D RTS Colony State Engine

import { loadLayoutConfig, loadBattleDemMap, loadBusanjin1592Map } from './config.js';
import { GameClock } from './clock.js';
import { recomputePoolsAndIncome } from './economy.js';
import { canStepBetween } from '../ai/elevation.js';

export const TERRAIN = Object.freeze({
  GROUND: 0,
  WATER: 1,
  ROCK: 2,
  FOREST: 3,
  STONE_VEIN: 4,
  IRON_VEIN: 5,
  OIL_POOL: 6,
  HIGH_GROUND: 7,
  RAMP: 8,
  UPPER_HIGH_GROUND: 9,
  UPPER_RAMP: 10,
});

export const TERRAFORM_COSTS = Object.freeze({
  DONDAE_GOLD_PER_TILE: 25,
  DONDAE_STONE_PER_TILE: 2,
  RAMP_GOLD: 60,
  RAMP_STONE: 4,
});

export function mulberry32(seed) {
  let a = (Number(seed) >>> 0) || 1;
  return function nextRandom() {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const _visionOffsetsCache = new Map();

function getVisionDiskOffsets(radius) {
  const qRadius = Math.max(1, Math.round(radius * 2) * 0.5);
  let cached = _visionOffsetsCache.get(qRadius);
  if (cached) return cached;

  const rCeil = Math.ceil(qRadius);
  const rSq = qRadius * qRadius;
  const pairs = [];
  for (let dz = -rCeil; dz <= rCeil; dz++) {
    for (let dx = -rCeil; dx <= rCeil; dx++) {
      if (dx * dx + dz * dz <= rSq) {
        pairs.push(dx, dz);
      }
    }
  }
  cached = new Int16Array(pairs);
  _visionOffsetsCache.set(qRadius, cached);
  return cached;
}

export class GameState {
  constructor(seed = null, config = null, opts = {}) {
    this.config = config || loadLayoutConfig();
    this.layout = this.config;

    const defaultBattleId =
      (this.config.joseon && this.config.joseon.default_battle_id) || '01_busanjin';
    this.battleId = String(opts.battleId || defaultBattleId).trim() || '01_busanjin';
    this.harnessCitadel = Boolean(opts.harnessCitadel);
    this.busanjin1592 = null;
    this.cameraInitialTarget = null;

    if (this.battleId === '01_busanjin' && !this.harnessCitadel) {
      const histMap = opts.busanjin1592Map || loadBusanjin1592Map();
      if (histMap && Array.isArray(histMap.terrain_grid_120)) {
        this.busanjin1592 = histMap;
        this.config = JSON.parse(JSON.stringify(this.config));
        this.layout = this.config;
        if (histMap.elevations) {
          this.config.three_scene_config.elevations = {
            ...this.config.three_scene_config.elevations,
            ...histMap.elevations,
          };
        }
        if (histMap.starting_resources) {
          this.config.world_config.starting_resources = {
            ...this.config.world_config.starting_resources,
            ...histMap.starting_resources,
          };
        }
        if (histMap.command_center_spawn) {
          this.config.world_config.command_center_spawn = { ...histMap.command_center_spawn };
        }
        if (Array.isArray(histMap.initial_units)) {
          this.config.world_config.initial_units = histMap.initial_units.map((u) => ({ ...u }));
        }
        if (histMap.wave_spawn_edges) {
          this.config.terrain_generation.wave_spawn_edges = JSON.parse(
            JSON.stringify(histMap.wave_spawn_edges)
          );
        }
        if (Array.isArray(histMap.waves)) {
          this.config.waves = JSON.parse(JSON.stringify(histMap.waves));
        }
        if (histMap.camera_initial_target) {
          this.cameraInitialTarget = { ...histMap.camera_initial_target };
        }
      }
    }

    const wc = this.config.world_config;
    const tg = this.config.terrain_generation;

    this.seed = seed !== null && seed !== undefined ? Number(seed) : tg.seed;
    this.rng = mulberry32(this.seed);
    const campaignBattles =
      this.config.joseon && Array.isArray(this.config.joseon.battles)
        ? this.config.joseon.battles
        : [];
    this.demMap = opts.demMap || loadBattleDemMap(this.battleId);
    this.battleMeta =
      campaignBattles.find((b) => b && b.battle_id === this.battleId) ||
      (this.demMap
        ? {
            battle_id: this.demMap.battle_id || this.battleId,
            name: this.demMap.name || this.battleId,
            mode: this.demMap.mode || 'siege_defense',
            location: this.demMap.location || null,
            grid_size: this.demMap.grid_size || 64,
          }
        : {
            battle_id: this.battleId,
            name: this.battleId,
            mode: 'siege_defense',
            location: null,
            grid_size: 64,
          });

    this.gridWidth = wc.grid_width;
    this.gridHeight = wc.grid_height;
    this.width = this.gridWidth;
    this.height = this.gridHeight;
    const totalTiles = this.gridWidth * this.gridHeight;

    this.terrain = new Uint8Array(totalTiles);
    this.elevation = new Float32Array(totalTiles);
    this.rampMeta = new Map();
    this.energyGrid = new Uint8Array(totalTiles);
    this.occupancy = new Int32Array(totalTiles);
    this.claimedTiles = new Int32Array(totalTiles);
    this.fogGrid = new Uint8Array(totalTiles);
    this.fog = this.fogGrid;
    this.noiseGrid = new Float32Array(totalTiles);
    this.noise = this.noiseGrid;

    this.resources = { ...wc.starting_resources };
    this.storageCaps = { ...wc.base_storage_caps };
    this.pools = { colonists: 0, workers: 0, food: 0, energy: 0 };
    this.incomePerTick = { gold: 0, wood: 0, stone: 0, iron: 0, oil: 0 };

    this.buildings = [];
    this.friendlyUnits = [];
    this.infectedUnits = [];
    this.infected = this.infectedUnits;
    this.selectedUnitIds = new Set();
    this.selectedBuildingId = null;
    this.nextEntityId = 1;

    this.tech = {
      completed: new Set(),
      active: null,
    };
    this.completedTechs = this.tech.completed;

    this.waveState = {
      spawnedWaves: new Set(),
      warnedWaves: new Set(),
      activeWarning: null,
      finalWaveSpawned: false,
      spawnedCounts: {},
    };

    this.projectiles = [];
    this.flameEvents = [];
    this.flameCones = this.flameEvents;
    this.flameEffects = this.flameEvents;
    this.bloodDecals = [];
    this.audioEvents = [];

    this.gameStatus = 'PLAYING';
    this.clock = new GameClock(this.config);
    this.stats = {
      cliffCrossViolations: 0,
      infectedKilled: 0,
      unitsLost: 0,
      buildingsInfected: 0,
    };
    this.dirty = {
      energy: true,
      flowField: true,
      fog: true,
      buildings: true,
      terrain: true,
    };

    this._bfsVisited = new Uint8Array(totalTiles);
    this._bfsQueue = new Int32Array(totalTiles);

    this._generateTerrain();

    if (!opts.empty) {
      this._spawnInitialColony(opts);
    } else {
      this.recomputeEnergyGrid();
      this.recomputePoolsAndIncome();
      this.updateFogOfWar();
    }
  }

  get activeWarning() {
    return this.waveState.activeWarning;
  }

  set activeWarning(val) {
    this.waveState.activeWarning = val;
  }

  idx(x, z) {
    return z * this.gridWidth + x;
  }

  inBounds(x, z) {
    return x >= 0 && x < this.gridWidth && z >= 0 && z < this.gridHeight;
  }

  getTerrain(x, z) {
    const tx = Math.floor(x);
    const tz = Math.floor(z);
    if (!this.inBounds(tx, tz)) return TERRAIN.ROCK;
    return this.terrain[this.idx(tx, tz)];
  }

  getFog(x, z) {
    const tx = Math.floor(x);
    const tz = Math.floor(z);
    if (!this.inBounds(tx, tz)) return 0;
    return this.fogGrid[this.idx(tx, tz)];
  }

  _tileElevationTier(terrainCode) {
    if (terrainCode === TERRAIN.UPPER_HIGH_GROUND) return 2;
    if (terrainCode === TERRAIN.HIGH_GROUND) return 1;
    return 0;
  }

  _terrainBaseElevation(terrainCode) {
    const elevs = this.config.three_scene_config.elevations;
    switch (terrainCode) {
      case TERRAIN.WATER:
        return elevs.WATER;
      case TERRAIN.OIL_POOL:
        return elevs.OIL_POOL;
      case TERRAIN.HIGH_GROUND:
        return elevs.HIGH_GROUND;
      case TERRAIN.UPPER_HIGH_GROUND:
        return elevs.UPPER_HIGH_GROUND ?? 5.5;
      case TERRAIN.ROCK:
        return elevs.ROCK;
      default:
        return elevs.GROUND;
    }
  }

  _computeRampElevationAt(wx, wz, meta, isUpper = false) {
    const elevs = this.config.three_scene_config.elevations;
    const lowY = isUpper || (meta && meta.isUpper) ? elevs.HIGH_GROUND : elevs.GROUND;
    const highY =
      isUpper || (meta && meta.isUpper) ? (elevs.UPPER_HIGH_GROUND ?? 5.5) : elevs.HIGH_GROUND;
    if (!meta) return (lowY + highY) * 0.5;
    let t = 0.5;
    const spanX = Math.max(1e-4, meta.maxX - meta.minX);
    const spanZ = Math.max(1e-4, meta.maxZ - meta.minZ);
    switch (meta.slopeDir) {
      case '+X':
        t = (wx - meta.minX) / spanX;
        break;
      case '-X':
        t = (meta.maxX - wx) / spanX;
        break;
      case '+Z':
        t = (wz - meta.minZ) / spanZ;
        break;
      case '-Z':
        t = (meta.maxZ - wz) / spanZ;
        break;
      default:
        t = 0.5;
    }
    const clamped = Math.max(0, Math.min(1, t));
    return lowY + (highY - lowY) * clamped;
  }

  getWorldElevation(wx, wz) {
    const tx = Math.floor(wx);
    const tz = Math.floor(wz);
    if (!this.inBounds(tx, tz)) return this.config.three_scene_config.elevations.ROCK;
    const tileIdx = this.idx(tx, tz);
    const code = this.terrain[tileIdx];
    if (code === TERRAIN.RAMP || code === TERRAIN.UPPER_RAMP) {
      return this._computeRampElevationAt(
        wx,
        wz,
        this.rampMeta.get(tileIdx),
        code === TERRAIN.UPPER_RAMP
      );
    }
    if (code === TERRAIN.OIL_POOL) {
      return this.config.three_scene_config.elevations.GROUND;
    }
    return this.elevation[tileIdx];
  }

  getElevation(x, z) {
    const isExactInt = Number.isInteger(x) && Number.isInteger(z);
    if (isExactInt) {
      if (!this.inBounds(x, z)) return this.config.three_scene_config.elevations.ROCK;
      return this.elevation[this.idx(x, z)];
    }
    return this.getWorldElevation(x, z);
  }

  isWalkableTerrainCode(code) {
    return (
      code === TERRAIN.GROUND ||
      code === TERRAIN.STONE_VEIN ||
      code === TERRAIN.IRON_VEIN ||
      code === TERRAIN.OIL_POOL ||
      code === TERRAIN.HIGH_GROUND ||
      code === TERRAIN.RAMP ||
      code === TERRAIN.UPPER_HIGH_GROUND ||
      code === TERRAIN.UPPER_RAMP
    );
  }

  isWalkableTile(tx, tz, ignoreWalls = false) {
    if (!this.inBounds(tx, tz)) return false;
    const tileIdx = this.idx(tx, tz);
    if (!this.isWalkableTerrainCode(this.terrain[tileIdx])) return false;
    const occId = this.occupancy[tileIdx];
    if (occId !== 0) {
      if (!ignoreWalls) return false;
      const b = this.findBuildingById(occId);
      if (!b || (b.typeId !== 'wall_wood' && b.typeId !== 'wall_stone')) {
        return false;
      }
    }
    return true;
  }

  _stampRect(x, z, w, h, code, fixedMask = null, slopeDir = null) {
    const isRampCode = code === TERRAIN.RAMP || code === TERRAIN.UPPER_RAMP;
    const isUpper = code === TERRAIN.UPPER_RAMP;
    const meta = isRampCode
      ? {
          slopeDir: slopeDir || '+X',
          isUpper,
          minX: x,
          maxX: x + w,
          minZ: z,
          maxZ: z + h,
          tileMinX: x,
          tileMaxX: x + w - 1,
          tileMinZ: z,
          tileMaxZ: z + h - 1,
          x,
          z,
          w,
          h,
        }
      : null;

    for (let tz = z; tz < z + h; tz++) {
      for (let tx = x; tx < x + w; tx++) {
        if (!this.inBounds(tx, tz)) continue;
        const i = this.idx(tx, tz);
        this.terrain[i] = code;
        if (isRampCode) {
          this.rampMeta.set(i, meta);
          this.elevation[i] = this._computeRampElevationAt(tx + 0.5, tz + 0.5, meta, isUpper);
        } else {
          this.rampMeta.delete(i);
          this.elevation[i] = this._terrainBaseElevation(code);
        }
        if (fixedMask) {
          fixedMask[i] = 1;
        }
      }
    }

    if (fixedMask) {
      const pad =
        isRampCode || code === TERRAIN.HIGH_GROUND || code === TERRAIN.UPPER_HIGH_GROUND ? 3 : 2;
      for (let tz = z - pad; tz < z + h + pad; tz++) {
        for (let tx = x - pad; tx < x + w + pad; tx++) {
          if (this.inBounds(tx, tz)) {
            fixedMask[this.idx(tx, tz)] = 1;
          }
        }
      }
    }
  }

  _sampleDemCode(demMap, tx, tz) {
    const grid = demMap && demMap.terrain_grid;
    if (!Array.isArray(grid) || grid.length === 0) return 2;
    const demSize = demMap.grid_size || grid.length || 64;
    const gx = Math.min(demSize - 1, Math.max(0, Math.floor(((tx + 0.5) / this.gridWidth) * demSize)));
    const gz = Math.min(demSize - 1, Math.max(0, Math.floor(((tz + 0.5) / this.gridHeight) * demSize)));
    const row = grid[gz];
    return Array.isArray(row) && row[gx] !== undefined ? Number(row[gx]) : 2;
  }

  _sampleDemHeight(demMap, tx, tz) {
    const hGrid = demMap && demMap.height_grid_m;
    if (!Array.isArray(hGrid) || hGrid.length === 0) return 12.0;
    const demSize = demMap.grid_size || hGrid.length || 64;
    const u = Math.max(0, Math.min(demSize - 1, ((tx + 0.5) / this.gridWidth) * (demSize - 1)));
    const v = Math.max(0, Math.min(demSize - 1, ((tz + 0.5) / this.gridHeight) * (demSize - 1)));
    const x0 = Math.floor(u);
    const x1 = Math.min(demSize - 1, x0 + 1);
    const z0 = Math.floor(v);
    const z1 = Math.min(demSize - 1, z0 + 1);
    const fx = u - x0;
    const fz = v - z0;
    const r0 = hGrid[z0] || [];
    const r1 = hGrid[z1] || r0;
    const h00 = Number(r0[x0] ?? 12.0);
    const h10 = Number(r0[x1] ?? h00);
    const h01 = Number(r1[x0] ?? h00);
    const h11 = Number(r1[x1] ?? h00);
    const top = h00 + (h10 - h00) * fx;
    const bot = h01 + (h11 - h01) * fx;
    return top + (bot - top) * fz;
  }

  _generateTerrain() {
    if (this.busanjin1592 && Array.isArray(this.busanjin1592.terrain_grid_120)) {
      const grid120 = this.busanjin1592.terrain_grid_120;
      const groundY = this._terrainBaseElevation(TERRAIN.GROUND);
      this.terrain.fill(TERRAIN.GROUND);
      this.elevation.fill(groundY);
      this.rampMeta.clear();

      for (let tz = 0; tz < this.gridHeight; tz++) {
        const row = grid120[tz] || [];
        for (let tx = 0; tx < this.gridWidth; tx++) {
          const code = Number(row[tx] ?? TERRAIN.GROUND);
          const i = this.idx(tx, tz);
          this.terrain[i] = code;
          this.elevation[i] = this._terrainBaseElevation(code);
        }
      }

      for (const r of this.busanjin1592.ramps || []) {
        const rampCode =
          r.code === TERRAIN.UPPER_RAMP || r.upper ? TERRAIN.UPPER_RAMP : TERRAIN.RAMP;
        this._stampRect(r.x, r.z, r.w, r.h, rampCode, null, r.slope_dir || '+X');
      }
      return;
    }

    const tg = this.config.terrain_generation;
    const wc = this.config.world_config;
    const center = wc.command_center_spawn;
    const total = this.gridWidth * this.gridHeight;
    const groundY = this._terrainBaseElevation(TERRAIN.GROUND);
    const waterY = this._terrainBaseElevation(TERRAIN.WATER);
    const rockY = this._terrainBaseElevation(TERRAIN.ROCK);
    const safeRadius = Math.max(22, tg.safe_zone_radius || 22);

    this.terrain.fill(TERRAIN.GROUND);
    this.elevation.fill(groundY);
    this.rampMeta.clear();

    // Dry approach mask: guarantees Wave 1..4 spawn pads (radius >= 10) + 4 cardinal march avenues + moat bypasses
    const approachMask = new Uint8Array(total);
    const edges = tg.wave_spawn_edges || {};
    for (const edge of Object.values(edges)) {
      const rad = Math.max(10, (edge.spread_radius || 6) + 5);
      const radSq = (rad + 0.5) * (rad + 0.5);
      for (let z = edge.z - rad - 1; z <= edge.z + rad + 1; z++) {
        for (let x = edge.x - rad - 1; x <= edge.x + rad + 1; x++) {
          if (!this.inBounds(x, z)) continue;
          const dx = x - edge.x;
          const dz = z - edge.z;
          if (dx * dx + dz * dz <= radSq) {
            approachMask[this.idx(x, z)] = 1;
          }
        }
      }
      // 7-tile wide (>= 5) cardinal march avenue from edge to fortress center (60,60)
      const steps = 120;
      for (let s = 0; s <= steps; s++) {
        const t = s / steps;
        const cx = Math.round(edge.x + (center.x - edge.x) * t);
        const cz = Math.round(edge.z + (center.z - edge.z) * t);
        for (let dz = -3; dz <= 3; dz++) {
          for (let dx = -3; dx <= 3; dx++) {
            if (this.inBounds(cx + dx, cz + dz)) {
              approachMask[this.idx(cx + dx, cz + dz)] = 1;
            }
          }
        }
      }
    }

    // Bypass collars around west moat WATER (38,40,12,40) & east gate battle plain (x=75..96, z=51..67)
    for (let z = 35; z <= 84; z++) {
      for (let x = 33; x <= 54; x++) {
        const isWestConnector = x <= 37 && z >= 35 && z <= 84;
        const isNorthBypass = z >= 35 && z <= 39;
        const isSouthBypass = z >= 80 && z <= 84;
        if ((isWestConnector || isNorthBypass || isSouthBypass) && this.inBounds(x, z)) {
          approachMask[this.idx(x, z)] = 1;
        }
      }
    }
    for (let z = 51; z <= 67; z++) {
      for (let x = 75; x <= 96; x++) {
        if (this.inBounds(x, z)) {
          approachMask[this.idx(x, z)] = 1;
        }
      }
    }

    // Reserve mask around fixed_chokepoints_and_features so outer DEM features never collide with inner chokepoints
    const fixedList = tg.fixed_chokepoints_and_features || [];
    const fixedReserveMask = new Uint8Array(total);
    for (const feat of fixedList) {
      const r = feat.rect;
      const pad = feat.code === TERRAIN.RAMP || feat.code === TERRAIN.HIGH_GROUND ? 3 : 2;
      for (let tz = r.z - pad; tz < r.z + r.h + pad; tz++) {
        for (let tx = r.x - pad; tx < r.x + r.w + pad; tx++) {
          if (this.inBounds(tx, tz)) {
            fixedReserveMask[this.idx(tx, tz)] = 1;
          }
        }
      }
    }

    const hasDem = Boolean(
      this.demMap &&
        Array.isArray(this.demMap.terrain_grid) &&
        this.demMap.terrain_grid.length > 0 &&
        Array.isArray(this.demMap.height_grid_m) &&
        this.demMap.height_grid_m.length > 0
    );

    if (hasDem) {
      const demCodes = new Uint8Array(total);
      const demHeights = new Float32Array(total);
      const distGrid = new Float32Array(total);

      for (let tz = 0; tz < this.gridHeight; tz++) {
        for (let tx = 0; tx < this.gridWidth; tx++) {
          const i = this.idx(tx, tz);
          demCodes[i] = this._sampleDemCode(this.demMap, tx, tz);
          demHeights[i] = this._sampleDemHeight(this.demMap, tx, tz);
          distGrid[i] = Math.hypot(tx + 0.5 - center.x, tz + 0.5 - center.z);
        }
      }

      // 1. Sea / Coastal Bay / River (Busanjin Bay 부산포 앞바다 & rivers): demCode === 0 or demHeight <= 1.0
      for (let tz = 0; tz < this.gridHeight; tz++) {
        for (let tx = 0; tx < this.gridWidth; tx++) {
          const i = this.idx(tx, tz);
          if (distGrid[i] < 24.5 || approachMask[i] || fixedReserveMask[i]) continue;
          if (demCodes[i] === 0 || demHeights[i] <= 1.0) {
            this.terrain[i] = TERRAIN.WATER;
            this.elevation[i] = waterY;
          }
        }
      }

      // Smooth isolated single-tile water puddles
      for (let tz = 1; tz < this.gridHeight - 1; tz++) {
        for (let tx = 1; tx < this.gridWidth - 1; tx++) {
          const i = this.idx(tx, tz);
          if (this.terrain[i] !== TERRAIN.WATER) continue;
          let neighbors = 0;
          if (this.terrain[this.idx(tx - 1, tz)] === TERRAIN.WATER) neighbors++;
          if (this.terrain[this.idx(tx + 1, tz)] === TERRAIN.WATER) neighbors++;
          if (this.terrain[this.idx(tx, tz - 1)] === TERRAIN.WATER) neighbors++;
          if (this.terrain[this.idx(tx, tz + 1)] === TERRAIN.WATER) neighbors++;
          if (neighbors === 0) {
            this.terrain[i] = TERRAIN.GROUND;
            this.elevation[i] = groundY;
          }
        }
      }

      // 2. Stepped Mountain HIGH_GROUND Plateaus (paired with 2x2 RAMP + rampMeta + clear ramp entry apron)
      const plateauMask = new Uint8Array(total);
      const placedPlateauAprons = [];
      let placedPlateaus = 0;
      const maxPlateaus = 6;
      for (let gz = 6; gz <= this.gridHeight - 14 && placedPlateaus < maxPlateaus; gz += 10) {
        for (let gx = 6; gx <= this.gridWidth - 14 && placedPlateaus < maxPlateaus; gx += 10) {
          const rx = gx + Math.floor(this.rng() * 3);
          const rz = gz + Math.floor(this.rng() * 3);
          const w = 4 + Math.floor(this.rng() * 2); // 4..5
          const h = 4 + Math.floor(this.rng() * 2); // 4..5
          const midX = rx + w * 0.5;
          const midZ = rz + h * 0.5;
          const dCenter = Math.hypot(midX - center.x, midZ - center.z);
          if (dCenter < 28.0) continue;

          const cIdx = this.idx(Math.floor(midX), Math.floor(midZ));
          if (!(demHeights[cIdx] >= 155 || demCodes[cIdx] === 5)) continue;

          // Determine 2x2 ramp facing center (60,60) plus 2x2 low-end entry apron
          const dx = center.x - midX;
          const dz = center.z - midZ;
          let rampX = rx;
          let rampZ = rz;
          let apronX = rx;
          let apronZ = rz;
          let slopeDir = '+X';
          if (Math.abs(dx) >= Math.abs(dz)) {
            const midRow = rz + Math.max(0, Math.floor((h - 2) * 0.5));
            rampZ = midRow;
            apronZ = midRow;
            if (dx < 0) {
              rampX = rx - 2;
              apronX = rx - 4;
              slopeDir = '+X';
            } else {
              rampX = rx + w;
              apronX = rx + w + 2;
              slopeDir = '-X';
            }
          } else {
            const midCol = rx + Math.max(0, Math.floor((w - 2) * 0.5));
            rampX = midCol;
            apronX = midCol;
            if (dz < 0) {
              rampZ = rz - 2;
              apronZ = rz - 4;
              slopeDir = '+Z';
            } else {
              rampZ = rz + h;
              apronZ = rz + h + 2;
              slopeDir = '-Z';
            }
          }

          const boxMinX = Math.min(rx - 2, rampX - 1, apronX);
          const boxMaxX = Math.max(rx + w + 1, rampX + 2, apronX + 1);
          const boxMinZ = Math.min(rz - 2, rampZ - 1, apronZ);
          const boxMaxZ = Math.max(rz + h + 1, rampZ + 2, apronZ + 1);

          if (
            boxMinX < 3 ||
            boxMaxX >= this.gridWidth - 3 ||
            boxMinZ < 3 ||
            boxMaxZ >= this.gridHeight - 3
          ) {
            continue;
          }

          let areaClear = true;
          let mountainCells = 0;
          for (let tz = boxMinZ; tz <= boxMaxZ && areaClear; tz++) {
            for (let tx = boxMinX; tx <= boxMaxX; tx++) {
              const ti = this.idx(tx, tz);
              if (
                distGrid[ti] < 26.0 ||
                approachMask[ti] ||
                fixedReserveMask[ti] ||
                plateauMask[ti] ||
                this.terrain[ti] !== TERRAIN.GROUND
              ) {
                areaClear = false;
                break;
              }
              if (tx >= rx && tx < rx + w && tz >= rz && tz < rz + h) {
                if (demHeights[ti] >= 140 || demCodes[ti] === 5) mountainCells++;
              }
            }
          }
          if (!areaClear || mountainCells < Math.ceil(w * h * 0.5)) continue;

          this._stampRect(rx, rz, w, h, TERRAIN.HIGH_GROUND, plateauMask);
          this._stampRect(rampX, rampZ, 2, 2, TERRAIN.RAMP, plateauMask, slopeDir);
          for (let tz = boxMinZ; tz <= boxMaxZ; tz++) {
            for (let tx = boxMinX; tx <= boxMaxX; tx++) {
              plateauMask[this.idx(tx, tz)] = 1;
            }
          }
          placedPlateauAprons.push({ tx: apronX, tz: apronZ });
          placedPlateaus++;
        }
      }

      // 3. High Mountain Peaks -> Granite ROCK Crags (e.g., 증산 NW massif & 황령산 NE peaks)
      const seedPhase = ((this.seed % 997) + 1) * 0.0137;
      for (let tz = 2; tz < this.gridHeight - 2; tz++) {
        for (let tx = 2; tx < this.gridWidth - 2; tx++) {
          const i = this.idx(tx, tz);
          if (
            distGrid[i] < 27.0 ||
            approachMask[i] ||
            fixedReserveMask[i] ||
            plateauMask[i] ||
            this.terrain[i] !== TERRAIN.GROUND
          ) {
            continue;
          }
          const hVal = demHeights[i];
          const cVal = demCodes[i];
          if (hVal >= 155 || cVal === 5) {
            const ridge =
              Math.sin(tx * 0.24 + tz * 0.17 + seedPhase) * 0.52 +
              Math.cos(tx * 0.15 - tz * 0.28 - seedPhase * 1.4) * 0.48;
            const thresh = hVal >= 280 ? -0.28 : hVal >= 200 ? -0.02 : 0.20;
            if (ridge > thresh) {
              this.terrain[i] = TERRAIN.ROCK;
              this.elevation[i] = rockY;
            }
          }
        }
      }

      // Remove isolated 1x1 rock speckles
      for (let tz = 2; tz < this.gridHeight - 2; tz++) {
        for (let tx = 2; tx < this.gridWidth - 2; tx++) {
          const i = this.idx(tx, tz);
          if (this.terrain[i] !== TERRAIN.ROCK) continue;
          let neighbors = 0;
          if (this.terrain[this.idx(tx - 1, tz)] === TERRAIN.ROCK) neighbors++;
          if (this.terrain[this.idx(tx + 1, tz)] === TERRAIN.ROCK) neighbors++;
          if (this.terrain[this.idx(tx, tz - 1)] === TERRAIN.ROCK) neighbors++;
          if (this.terrain[this.idx(tx, tz + 1)] === TERRAIN.ROCK) neighbors++;
          if (neighbors === 0) {
            this.terrain[i] = TERRAIN.GROUND;
            this.elevation[i] = groundY;
          }
        }
      }

      // 4. Deterministic Foothill Resource Clusters: STONE_VEIN, IRON_VEIN, OIL_POOL (염초·유황지)
      const resourceMask = new Uint8Array(total);
      const resourceSpecs = [
        {
          code: TERRAIN.STONE_VEIN,
          count: 6,
          w: 3,
          h: 3,
          matchDem: (c, hm) => (c === 4 || c === 5) && hm >= 45 && hm < 180,
        },
        {
          code: TERRAIN.IRON_VEIN,
          count: 6,
          w: 3,
          h: 3,
          matchDem: (c, hm) => c === 4 && hm > 20 && hm < 155,
        },
        {
          code: TERRAIN.OIL_POOL,
          count: 5,
          w: 3,
          h: 3,
          matchDem: (c, hm) => (c === 4 || c === 2) && hm > 8 && hm < 110,
        },
      ];

      for (const rSpec of resourceSpecs) {
        let placed = 0;
        for (let pass = 0; pass < 2 && placed < rSpec.count; pass++) {
          for (let attempt = 0; attempt < 90 && placed < rSpec.count; attempt++) {
            const rx = 5 + Math.floor(this.rng() * (this.gridWidth - rSpec.w - 10));
            const rz = 5 + Math.floor(this.rng() * (this.gridHeight - rSpec.h - 10));
            const midIdx = this.idx(rx + 1, rz + 1);
            if (distGrid[midIdx] < 25.5) continue;
            if (pass === 0 && !rSpec.matchDem(demCodes[midIdx], demHeights[midIdx])) continue;

            let clear = true;
            for (let tz = rz - 1; tz <= rz + rSpec.h && clear; tz++) {
              for (let tx = rx - 1; tx <= rx + rSpec.w; tx++) {
                if (!this.inBounds(tx, tz)) {
                  clear = false;
                  break;
                }
                const ti = this.idx(tx, tz);
                if (
                  distGrid[ti] < 24.5 ||
                  approachMask[ti] ||
                  fixedReserveMask[ti] ||
                  plateauMask[ti] ||
                  resourceMask[ti] ||
                  this.terrain[ti] !== TERRAIN.GROUND
                ) {
                  clear = false;
                  break;
                }
              }
            }
            if (!clear) continue;

            this._stampRect(rx, rz, rSpec.w, rSpec.h, rSpec.code, null);
            for (let tz = rz - 1; tz <= rz + rSpec.h; tz++) {
              for (let tx = rx - 1; tx <= rx + rSpec.w; tx++) {
                resourceMask[this.idx(tx, tz)] = 1;
              }
            }
            placed++;
          }
        }
      }

      // 5. Forested Foothills (demCode === 4, 20 < demHeight < 155) -> Korean Red Pine (적송) FOREST Groves
      for (let tz = 2; tz < this.gridHeight - 2; tz++) {
        for (let tx = 2; tx < this.gridWidth - 2; tx++) {
          const i = this.idx(tx, tz);
          if (
            distGrid[i] < 24.5 ||
            approachMask[i] ||
            fixedReserveMask[i] ||
            plateauMask[i] ||
            resourceMask[i] ||
            this.terrain[i] !== TERRAIN.GROUND
          ) {
            continue;
          }
          const hVal = demHeights[i];
          if (demCodes[i] === 4 && hVal > 20 && hVal < 155) {
            const grove =
              Math.sin(tx * 0.26 - tz * 0.21 + seedPhase * 0.9) * 0.52 +
              Math.cos(tx * 0.19 + tz * 0.29 + seedPhase * 1.6) * 0.48;
            if (grove > 0.06) {
              this.terrain[i] = TERRAIN.FOREST;
              this.elevation[i] = groundY;
            }
          }
        }
      }

      // 6. Guarantee every outer mountain HIGH_GROUND plateau ramp connects via walkable pass trail to center (60,60)
      for (const apron of placedPlateauAprons) {
        const steps = 96;
        for (let s = 0; s <= steps; s++) {
          const t = s / steps;
          const px = Math.round(apron.tx + (center.x - apron.tx) * t);
          const pz = Math.round(apron.tz + (center.z - apron.tz) * t);
          const d = Math.hypot(px + 0.5 - center.x, pz + 0.5 - center.z);
          if (d <= safeRadius + 1.0) break;
          for (let dz = 0; dz <= 1; dz++) {
            for (let dx = 0; dx <= 1; dx++) {
              const tx = px + dx;
              const tz = pz + dz;
              if (!this.inBounds(tx, tz)) continue;
              const ti = this.idx(tx, tz);
              if (
                plateauMask[ti] ||
                fixedReserveMask[ti] ||
                this.terrain[ti] === TERRAIN.HIGH_GROUND ||
                this.terrain[ti] === TERRAIN.RAMP
              ) {
                continue;
              }
              if (!this.isWalkableTerrainCode(this.terrain[ti])) {
                this.terrain[ti] = TERRAIN.GROUND;
                this.elevation[ti] = groundY;
              }
            }
          }
        }
      }
    } else {
      // Fallback procedural outer clusters if no DEM JSON is loaded
      const protectedMask = new Uint8Array(total);
      for (let i = 0; i < total; i++) {
        if (approachMask[i] || fixedReserveMask[i]) protectedMask[i] = 1;
      }
      const clusters = tg.outer_scatter_clusters || {};
      const clusterTypeMap = {
        ROCK: TERRAIN.ROCK,
        WATER: TERRAIN.WATER,
        FOREST: TERRAIN.FOREST,
        STONE_VEIN: TERRAIN.STONE_VEIN,
        IRON_VEIN: TERRAIN.IRON_VEIN,
        OIL_POOL: TERRAIN.OIL_POOL,
      };

      for (const [key, spec] of Object.entries(clusters)) {
        const count = spec.count || 0;
        const minSize = spec.min_size || 3;
        const maxSize = spec.max_size || 6;
        const minDist = spec.min_dist_from_center || 24;

        for (let c = 0; c < count; c++) {
          const w = minSize + Math.floor(this.rng() * (maxSize - minSize + 1));
          const h = minSize + Math.floor(this.rng() * (maxSize - minSize + 1));

          for (let attempt = 0; attempt < 40; attempt++) {
            const rx = 4 + Math.floor(this.rng() * (this.gridWidth - w - 8));
            const rz = 4 + Math.floor(this.rng() * (this.gridHeight - h - 8));
            const midX = rx + w * 0.5;
            const midZ = rz + h * 0.5;
            const dist = Math.hypot(midX - center.x, midZ - center.z);
            if (dist < minDist) continue;

            const margin = key === 'HIGH_GROUND_WITH_RAMP' ? 3 : 1;
            let clear = true;
            for (let tz = rz - margin; tz < rz + h + margin && clear; tz++) {
              for (let tx = rx - margin; tx < rx + w + margin; tx++) {
                if (!this.inBounds(tx, tz)) {
                  clear = false;
                  break;
                }
                const ti = this.idx(tx, tz);
                if (protectedMask[ti] || this.terrain[ti] !== TERRAIN.GROUND) {
                  clear = false;
                  break;
                }
              }
            }
            if (!clear) continue;

            if (key === 'HIGH_GROUND_WITH_RAMP') {
              this._stampRect(rx, rz, w, h, TERRAIN.HIGH_GROUND, protectedMask);
              const dx = center.x - midX;
              const dz = center.z - midZ;
              if (Math.abs(dx) >= Math.abs(dz)) {
                const midRow = rz + Math.max(0, Math.floor((h - 2) * 0.5));
                if (dx < 0) {
                  this._stampRect(rx - 2, midRow, 2, 2, TERRAIN.RAMP, protectedMask, '+X');
                } else {
                  this._stampRect(rx + w, midRow, 2, 2, TERRAIN.RAMP, protectedMask, '-X');
                }
              } else {
                const midCol = rx + Math.max(0, Math.floor((w - 2) * 0.5));
                if (dz < 0) {
                  this._stampRect(midCol, rz - 2, 2, 2, TERRAIN.RAMP, protectedMask, '+Z');
                } else {
                  this._stampRect(midCol, rz + h, 2, 2, TERRAIN.RAMP, protectedMask, '-Z');
                }
              }
            } else {
              const tCode = clusterTypeMap[key];
              if (tCode !== undefined) {
                this._stampRect(rx, rz, w, h, tCode, null);
              }
            }
            break;
          }
        }
      }
    }

    // CRITICAL INNER CITADEL & HARNESS GUARANTEE:
    // 1. Enforce flat walkable GROUND across inner safe zone (dist <= 22) and all 4 wave march corridors
    for (let tz = 0; tz < this.gridHeight; tz++) {
      for (let tx = 0; tx < this.gridWidth; tx++) {
        const i = this.idx(tx, tz);
        const d = Math.hypot(tx + 0.5 - center.x, tz + 0.5 - center.z);
        if (d <= safeRadius + 0.5 || approachMask[i]) {
          this.terrain[i] = TERRAIN.GROUND;
          this.elevation[i] = groundY;
          this.rampMeta.delete(i);
        }
      }
    }

    // 2. Stamp EVERY fixed_chokepoints_and_features rectangle from layout.json AFTER the DEM pass
    for (const feat of fixedList) {
      const r = feat.rect;
      this._stampRect(r.x, r.z, r.w, r.h, feat.code, null, feat.slope_dir || null);
    }
  }

  _placePrebuiltScenarioStructure(typeId, tx, tz) {
    const spec = this.config.buildings[typeId];
    if (!spec) return null;
    tx = Math.floor(tx);
    tz = Math.floor(tz);
    const [w, h] = spec.footprint;
    let expectedTier = null;
    for (let z = tz; z < tz + h; z++) {
      for (let x = tx; x < tx + w; x++) {
        if (!this.inBounds(x, z) || this.occupancy[this.idx(x, z)] !== 0) return null;
        const t = this.terrain[this.idx(x, z)];
        if (
          t === TERRAIN.WATER ||
          t === TERRAIN.ROCK ||
          t === TERRAIN.FOREST ||
          t === TERRAIN.RAMP ||
          t === TERRAIN.UPPER_RAMP
        ) {
          return null;
        }
        const tier = this._tileElevationTier(t);
        if (expectedTier === null) expectedTier = tier;
        else if (tier !== expectedTier) return null;
      }
    }

    const tileCode = this.terrain[this.idx(tx, tz)];
    const expectedLevel = this._tileElevationTier(tileCode);
    const y = this._terrainBaseElevation(
      expectedLevel === 2
        ? TERRAIN.UPPER_HIGH_GROUND
        : expectedLevel === 1
          ? TERRAIN.HIGH_GROUND
          : TERRAIN.GROUND
    );
    const buildTime = spec.build_time_sec || 0;

    const claimedList = [];
    const rule = spec.harvest_rule;
    if (rule && Array.isArray(rule.required_adjacent_terrain)) {
      const maxClaim = rule.max_tiles || 8;
      for (let z = tz - 1; z <= tz + h && claimedList.length < maxClaim; z++) {
        for (let x = tx - 1; x <= tx + w && claimedList.length < maxClaim; x++) {
          const inside = x >= tx && x < tx + w && z >= tz && z < tz + h;
          if (inside || !this.inBounds(x, z)) continue;
          const ni = this.idx(x, z);
          const nTerrain = this.terrain[ni];
          const nLevel = this._tileElevationTier(nTerrain);
          if (
            nLevel === expectedLevel &&
            rule.required_adjacent_terrain.includes(nTerrain) &&
            this.claimedTiles[ni] === 0
          ) {
            claimedList.push(ni);
          }
        }
      }
    }

    const building = {
      id: this.nextEntityId++,
      type: typeId,
      typeId,
      name: spec.name,
      x: tx,
      z: tz,
      w,
      h,
      cx: tx + w * 0.5,
      cz: tz + h * 0.5,
      y,
      hp: spec.hp,
      maxHp: spec.hp,
      state: 'ACTIVE',
      buildProgress: buildTime,
      buildTime,
      isPowered: true,
      starved: false,
      active_glb: spec.glb,
      glb: spec.glb,
      ruin_glb: spec.ruin_glb || null,
      claimedList,
      attackTimer: 0,
      facingYaw: 0,
      baseCooldownSec: spec.combat ? spec.combat.cooldown_sec : 0,
      effectiveCooldownSec: spec.combat ? spec.combat.cooldown_sec : 0,
      cooldownSec: spec.combat ? spec.combat.cooldown_sec : 0,
      trainQueue: [],
    };

    for (let z = tz; z < tz + h; z++) {
      for (let x = tx; x < tx + w; x++) {
        this.occupancy[this.idx(x, z)] = building.id;
      }
    }
    for (const cIdx of claimedList) {
      this.claimedTiles[cIdx] = building.id;
    }
    this.buildings.push(building);
    return building;
  }

  _spawnInitialColony(opts = {}) {
    const wc = this.config.world_config;
    const ccSpec = this.config.buildings.command_center;
    const [ccW, ccH] = ccSpec.footprint;
    const ccTx = wc.command_center_spawn.x - Math.floor(ccW * 0.5);
    const ccTz = wc.command_center_spawn.z - Math.floor(ccH * 0.5);

    this.placeBuilding('command_center', ccTx, ccTz, true);

    if (this.busanjin1592 && !opts.skipPreplacedBuildings) {
      for (const pb of this.busanjin1592.preplaced_buildings || []) {
        this._placePrebuiltScenarioStructure(pb.typeId, pb.x, pb.z);
      }
      this.audioEvents.length = 0;
    }

    if (!opts.skipInitialUnits) {
      for (const u of wc.initial_units || []) {
        this.spawnUnit('friendly', u.unit_id, u.x + 0.5, u.z + 0.5);
      }
    }

    if (!opts.skipAmbientInfected) {
      this._spawnAmbientInfected();
    }

    this.recomputeEnergyGrid();
    this.recomputePoolsAndIncome();
    this.updateFogOfWar();
  }

  _spawnAmbientInfected() {
    if (this.busanjin1592 && Array.isArray(this.busanjin1592.ambient_zones)) {
      for (const zone of this.busanjin1592.ambient_zones) {
        const counts = zone.counts || {};
        const valid = [];
        for (let tz = zone.z_min; tz <= zone.z_max; tz++) {
          for (let tx = zone.x_min; tx <= zone.x_max; tx++) {
            if (!this.inBounds(tx, tz)) continue;
            const i = this.idx(tx, tz);
            if (this.terrain[i] === TERRAIN.GROUND && this.occupancy[i] === 0) {
              valid.push({ tx, tz });
            }
          }
        }
        if (valid.length === 0) continue;
        for (const [typeId, totalCount] of Object.entries(counts)) {
          for (let i = 0; i < totalCount; i++) {
            const tile = valid[Math.floor(this.rng() * valid.length)];
            const jx = (this.rng() - 0.5) * 0.44;
            const jz = (this.rng() - 0.5) * 0.44;
            this.spawnUnit('infected', typeId, tile.tx + 0.5 + jx, tile.tz + 0.5 + jz, {
              isAmbient: true,
              facingYaw: this.rng() * Math.PI * 2,
            });
          }
        }
      }
      return;
    }

    const wc = this.config.world_config;
    const tg = this.config.terrain_generation;
    const center = wc.command_center_spawn;
    const safeRadius = Math.max(tg.safe_zone_radius || 22, 22.5);
    const rings = this.config.ambient_spawns || [];

    for (const ring of rings) {
      const minD = Math.max(safeRadius, ring.ring_min_dist);
      const maxD = ring.ring_max_dist;
      const counts = ring.counts || {};

      for (const [typeId, totalCount] of Object.entries(counts)) {
        for (let i = 0; i < totalCount; i++) {
          let placed = false;
          for (let attempt = 0; attempt < 80; attempt++) {
            const angle = this.rng() * Math.PI * 2;
            const dist = minD + this.rng() * (maxD - minD);
            const wx = center.x + Math.cos(angle) * dist;
            const wz = center.z + Math.sin(angle) * dist;
            const tx = Math.floor(wx);
            const tz = Math.floor(wz);
            if (!this.inBounds(tx, tz)) continue;
            if (tx < 2 || tx >= this.gridWidth - 2 || tz < 2 || tz >= this.gridHeight - 2) continue;
            const tCode = this.terrain[this.idx(tx, tz)];
            // Spawn ambient infected on ground-level walkable tiles so they don't get isolated on unreached plateaus
            if (
              (tCode === TERRAIN.GROUND ||
                tCode === TERRAIN.STONE_VEIN ||
                tCode === TERRAIN.IRON_VEIN ||
                tCode === TERRAIN.OIL_POOL) &&
              this.occupancy[this.idx(tx, tz)] === 0
            ) {
              const distCheck = Math.hypot(tx + 0.5 - center.x, tz + 0.5 - center.z);
              if (distCheck <= tg.safe_zone_radius) continue;
              this.spawnUnit('infected', typeId, tx + 0.5, tz + 0.5, {
                isAmbient: true,
                facingYaw: this.rng() * Math.PI * 2,
              });
              placed = true;
              break;
            }
          }
          if (!placed) {
            // Deterministic fallback sweep outside safe zone
            for (let attempt = 0; attempt < 200; attempt++) {
              const tx = 3 + Math.floor(this.rng() * (this.gridWidth - 6));
              const tz = 3 + Math.floor(this.rng() * (this.gridHeight - 6));
              const d = Math.hypot(tx + 0.5 - center.x, tz + 0.5 - center.z);
              if (d < minD || d > maxD) continue;
              if (this.terrain[this.idx(tx, tz)] === TERRAIN.GROUND && this.occupancy[this.idx(tx, tz)] === 0) {
                this.spawnUnit('infected', typeId, tx + 0.5, tz + 0.5, { isAmbient: true });
                break;
              }
            }
          }
        }
      }
    }
  }

  findBuildingById(id) {
    if (id === null || id === undefined) return null;
    for (let i = 0; i < this.buildings.length; i++) {
      if (this.buildings[i].id === id) return this.buildings[i];
    }
    return null;
  }

  findBuildingAt(tx, tz) {
    const ix = Math.floor(tx);
    const iz = Math.floor(tz);
    if (!this.inBounds(ix, iz)) return null;
    const occId = this.occupancy[this.idx(ix, iz)];
    if (!occId) return null;
    return this.findBuildingById(occId);
  }

  findUnitById(id) {
    if (id === null || id === undefined) return null;
    for (let i = 0; i < this.friendlyUnits.length; i++) {
      if (this.friendlyUnits[i].id === id) return this.friendlyUnits[i];
    }
    for (let i = 0; i < this.infectedUnits.length; i++) {
      if (this.infectedUnits[i].id === id) return this.infectedUnits[i];
    }
    return null;
  }

  findCommandCenter() {
    for (let i = 0; i < this.buildings.length; i++) {
      if (this.buildings[i].typeId === 'command_center') return this.buildings[i];
    }
    return null;
  }

  recomputeEnergyGrid() {
    this.energyGrid.fill(0);

    for (const b of this.buildings) {
      if (!b || b.state !== 'ACTIVE' || b._removed) continue;
      const spec = this.config.buildings[b.typeId];
      if (!spec || !spec.energy_radius || spec.energy_radius <= 0) continue;

      const rad = spec.energy_radius;
      const minX = Math.max(0, Math.floor(b.cx - rad - 1));
      const maxX = Math.min(this.gridWidth - 1, Math.ceil(b.cx + rad + 1));
      const minZ = Math.max(0, Math.floor(b.cz - rad - 1));
      const maxZ = Math.min(this.gridHeight - 1, Math.ceil(b.cz + rad + 1));

      for (let z = minZ; z <= maxZ; z++) {
        const zCenter = z + 0.5;
        const dz = Math.abs(zCenter - b.cz);
        if (dz > rad + 1e-6) continue;
        const rowOffset = z * this.gridWidth;
        for (let x = minX; x <= maxX; x++) {
          const xCenter = x + 0.5;
          const dx = Math.abs(xCenter - b.cx);
          if (dx <= rad + 1e-6) {
            this.energyGrid[rowOffset + x] = 1;
          }
        }
      }
    }

    // Update isPowered status on every existing building
    for (const b of this.buildings) {
      if (!b || b.state === 'INFECTED_RUIN' || b._removed) continue;
      if (b.typeId === 'command_center') {
        b.isPowered = true;
        continue;
      }
      let allPowered = true;
      for (let z = b.z; z < b.z + b.h && allPowered; z++) {
        for (let x = b.x; x < b.x + b.w; x++) {
          if (!this.inBounds(x, z) || this.energyGrid[this.idx(x, z)] !== 1) {
            allPowered = false;
            break;
          }
        }
      }
      b.isPowered = allPowered;
    }

    this.dirty.energy = true;
  }

  recomputePoolsAndIncome() {
    return recomputePoolsAndIncome(this);
  }

  checkPlacement(typeId, tx, tz, customW = null, customH = null, preferredDir = null) {
    if (typeId === 'raise_dondae') {
      return this.checkRaiseDondae(tx, tz, customW || 2, customH || 2);
    }
    if (typeId === 'build_ramp') {
      return this.checkRampPlacement(tx, tz, preferredDir);
    }

    const spec = this.config.buildings[typeId];
    if (!spec) {
      return { valid: false, reason: '존재하지 않는 건물 유형입니다.', claimedTiles: [] };
    }

    const isCommandCenter = typeId === 'command_center';
    if (!isCommandCenter && !spec.buildable) {
      return { valid: false, reason: '직접 건설할 수 없는 건물입니다.', claimedTiles: [] };
    }

    if (!Number.isInteger(tx) || !Number.isInteger(tz)) {
      tx = Math.floor(tx);
      tz = Math.floor(tz);
    }

    // 1. Tech prerequisite check
    if (!isCommandCenter && spec.required_tech && !this.tech.completed.has(spec.required_tech)) {
      const tNode = this.config.tech_tree.find((t) => t.id === spec.required_tech);
      const tName = tNode ? tNode.name : spec.required_tech;
      return { valid: false, reason: `선행 연구 필요: ${tName}`, claimedTiles: [] };
    }

    // 2. Stockpile cost check
    if (!isCommandCenter && spec.cost) {
      for (const [resKey, amt] of Object.entries(spec.cost)) {
        if (amt > 0 && (this.resources[resKey] || 0) < amt) {
          return { valid: false, reason: `${resKey.toUpperCase()} 자원이 부족합니다.`, claimedTiles: [] };
        }
      }
    }

    // 3. Pool requirement check (workers / food / energy cannot go negative)
    if (!isCommandCenter && spec.net_effects) {
      const net = spec.net_effects;
      if ((net.workers || 0) < 0 && this.pools.workers + net.workers < 0) {
        return { valid: false, reason: '가용 일꾼(Workers)이 부족합니다.', claimedTiles: [] };
      }
      if ((net.food || 0) < 0 && this.pools.food + net.food < 0) {
        return { valid: false, reason: '식량(Food) 공급량이 부족합니다.', claimedTiles: [] };
      }
      if ((net.energy || 0) < 0 && this.pools.energy + net.energy < 0) {
        return { valid: false, reason: '전력(Energy) 공급량이 부족합니다.', claimedTiles: [] };
      }
    }

    // 4. Footprint bounds, occupancy, elevation uniformity, terrain rules, and energy grid
    const [w, h] = spec.footprint;
    let expectedLevel = null;

    for (let z = tz; z < tz + h; z++) {
      for (let x = tx; x < tx + w; x++) {
        if (!this.inBounds(x, z)) {
          return { valid: false, reason: '맵 경계 밖에는 건설할 수 없습니다.', claimedTiles: [] };
        }
        const i = this.idx(x, z);
        if (this.occupancy[i] !== 0) {
          return { valid: false, reason: '이미 다른 건물이 점유 중인 위치입니다.', claimedTiles: [] };
        }

        const t = this.terrain[i];
        if (
          t === TERRAIN.WATER ||
          t === TERRAIN.ROCK ||
          t === TERRAIN.FOREST ||
          t === TERRAIN.RAMP ||
          t === TERRAIN.UPPER_RAMP
        ) {
          return {
            valid: false,
            reason:
              t === TERRAIN.RAMP || t === TERRAIN.UPPER_RAMP
                ? '경사로(박석 계단) 위에는 건설할 수 없습니다.'
                : '건설 불가능한 지형입니다.',
            claimedTiles: [],
          };
        }
        if ((t === TERRAIN.STONE_VEIN || t === TERRAIN.IRON_VEIN) && typeId !== 'quarry') {
          return { valid: false, reason: '광맥 위에는 채석장만 건설할 수 있습니다.', claimedTiles: [] };
        }
        if (t === TERRAIN.OIL_POOL && typeId !== 'oil_platform') {
          return { valid: false, reason: '유황·염초지 위에는 염초청만 건설할 수 있습니다.', claimedTiles: [] };
        }

        const tileLevel = this._tileElevationTier(t);
        if (expectedLevel === null) {
          expectedLevel = tileLevel;
        } else if (tileLevel !== expectedLevel) {
          return { valid: false, reason: '고지대 절벽 경계에 걸쳐 건설할 수 없습니다.', claimedTiles: [] };
        }

        if (!isCommandCenter && this.energyGrid[i] !== 1) {
          return { valid: false, reason: '전력망(Energy Grid) 공급 반경 밖입니다.', claimedTiles: [] };
        }
      }
    }

    // 5. Harvester terrain & non-overlapping claim check
    const claimedList = [];
    const rule = spec.harvest_rule;
    if (rule) {
      const maxClaim = rule.max_tiles || 8;

      if (rule.center_must_be_terrain !== undefined) {
        const centerX = tx + Math.floor(w * 0.5);
        const centerZ = tz + Math.floor(h * 0.5);
        const cIdx = this.idx(centerX, centerZ);
        if (this.terrain[cIdx] !== rule.center_must_be_terrain) {
          return { valid: false, reason: '건물 중심이 석유 웅덩이(OIL_POOL)여야 합니다.', claimedTiles: [] };
        }
        if (this.claimedTiles[cIdx] !== 0) {
          return { valid: false, reason: '이미 선점된 석유 웅덩이입니다.', claimedTiles: [] };
        }
        for (let z = tz; z < tz + h; z++) {
          for (let x = tx; x < tx + w; x++) {
            const fi = this.idx(x, z);
            if (this.terrain[fi] === rule.center_must_be_terrain && this.claimedTiles[fi] === 0) {
              claimedList.push(fi);
            }
          }
        }
      } else if (Array.isArray(rule.required_adjacent_terrain)) {
        for (let z = tz - 1; z <= tz + h && claimedList.length < maxClaim; z++) {
          for (let x = tx - 1; x <= tx + w && claimedList.length < maxClaim; x++) {
            const inside = x >= tx && x < tx + w && z >= tz && z < tz + h;
            if (inside || !this.inBounds(x, z)) continue;
            const ni = this.idx(x, z);
            const nTerrain = this.terrain[ni];
            const nLevel = this._tileElevationTier(nTerrain);
            if (
              nLevel === expectedLevel &&
              rule.required_adjacent_terrain.includes(nTerrain) &&
              this.claimedTiles[ni] === 0
            ) {
              claimedList.push(ni);
            }
          }
        }
        if (claimedList.length < (rule.min_tiles || 1)) {
          return { valid: false, reason: '인접한 미선점 숲(FOREST) 타일이 필요합니다.', claimedTiles: [] };
        }
      } else if (Array.isArray(rule.required_adjacent_or_under_terrain)) {
        for (let z = tz - 1; z <= tz + h && claimedList.length < maxClaim; z++) {
          for (let x = tx - 1; x <= tx + w && claimedList.length < maxClaim; x++) {
            if (!this.inBounds(x, z)) continue;
            const ni = this.idx(x, z);
            const nTerrain = this.terrain[ni];
            const nLevel = this._tileElevationTier(nTerrain);
            if (
              nLevel === expectedLevel &&
              rule.required_adjacent_or_under_terrain.includes(nTerrain) &&
              this.claimedTiles[ni] === 0
            ) {
              claimedList.push(ni);
            }
          }
        }
        if (claimedList.length < (rule.min_tiles || 1)) {
          return { valid: false, reason: '미선점 석재/철 광맥 타일이 필요합니다.', claimedTiles: [] };
        }
      }
    }

    return { valid: true, reason: 'OK', claimedTiles: claimedList };
  }

  _wouldSealWavePaths(tileIndices) {
    const cc = this.findCommandCenter();
    if (!cc || !tileIndices || tileIndices.length === 0) return false;
    const edges = this.config?.terrain_generation?.wave_spawn_edges;
    if (!edges) return false;

    const saved = new Uint8Array(tileIndices.length);
    for (let i = 0; i < tileIndices.length; i++) {
      const idx = tileIndices[i];
      saved[i] = this.terrain[idx];
      this.terrain[idx] = TERRAIN.HIGH_GROUND;
    }

    let sealed = false;
    try {
      const visited = this._bfsVisited;
      const queue = this._bfsQueue;
      visited.fill(0);

      const startX = Math.max(0, Math.min(this.gridWidth - 1, Math.floor(cc.cx)));
      const startZ = Math.max(0, Math.min(this.gridHeight - 1, Math.floor(cc.cz)));
      const startIdx = this.idx(startX, startZ);
      visited[startIdx] = 1;
      let head = 0;
      let tail = 0;
      queue[tail++] = startIdx;

      const w = this.gridWidth;
      while (head < tail) {
        const cur = queue[head++];
        const cx = cur % w;
        const cz = (cur / w) | 0;

        for (let dir = 0; dir < 4; dir++) {
          const nx = dir === 0 ? cx + 1 : dir === 1 ? cx - 1 : cx;
          const nz = dir === 2 ? cz + 1 : dir === 3 ? cz - 1 : cz;
          if (!this.inBounds(nx, nz)) continue;
          const nIdx = nz * w + nx;
          if (visited[nIdx]) continue;
          const occId = this.occupancy[nIdx];
          if (occId !== 0 && occId !== cc.id) {
            const ob = this.findBuildingById(occId);
            if (ob && ob.typeId !== 'wall_wood' && ob.typeId !== 'wall_stone') {
              continue;
            }
          }
          if (!canStepBetween(this, cx + 0.5, cz + 0.5, nx + 0.5, nz + 0.5)) continue;
          visited[nIdx] = 1;
          queue[tail++] = nIdx;
        }
      }

      for (const edge of Object.values(edges)) {
        if (!edge || !Number.isFinite(edge.x) || !Number.isFinite(edge.z)) continue;
        let edgeReachable = false;
        const rad = Math.min(5, edge.spread_radius || 4);
        for (let dz = -rad; dz <= rad && !edgeReachable; dz++) {
          for (let dx = -rad; dx <= rad; dx++) {
            const ex = Math.floor(edge.x) + dx;
            const ez = Math.floor(edge.z) + dz;
            if (this.inBounds(ex, ez) && visited[this.idx(ex, ez)] === 1) {
              edgeReachable = true;
              break;
            }
          }
        }
        if (!edgeReachable) {
          sealed = true;
          break;
        }
      }
    } finally {
      for (let i = 0; i < tileIndices.length; i++) {
        this.terrain[tileIndices[i]] = saved[i];
      }
    }

    return sealed;
  }

  /**
   * Validates raising a rectangular area [tx..tx+w-1, tz..tz+h-1] from GROUND (0.0m)
   * to Joseon Stone Bastion HIGH_GROUND (+2.5m, 석축 돈대).
   */
  checkRaiseDondae(tx, tz, w = 2, h = 2) {
    tx = Math.floor(tx);
    tz = Math.floor(tz);
    w = Math.max(1, Math.min(12, Math.floor(w || 2)));
    h = Math.max(1, Math.min(12, Math.floor(h || 2)));

    const tilesToRaise = [];
    let alreadyHighCount = 0;

    for (let z = tz; z < tz + h; z++) {
      for (let x = tx; x < tx + w; x++) {
        if (x < 1 || x >= this.gridWidth - 1 || z < 1 || z >= this.gridHeight - 1) {
          return {
            valid: false,
            reason: '맵 가장자리에는 석축 돈대를 쌓을 수 없습니다.',
            tilesToRaise: [],
            costGold: 0,
            costStone: 0,
            w,
            h,
          };
        }
        const i = this.idx(x, z);
        const t = this.terrain[i];

        if (t === TERRAIN.HIGH_GROUND) {
          alreadyHighCount++;
          continue;
        }

        if (t !== TERRAIN.GROUND) {
          return {
            valid: false,
            reason:
              t === TERRAIN.UPPER_HIGH_GROUND
                ? '본부 내성 초고지대(+5.5m)는 이미 최고 높이입니다.'
                : t === TERRAIN.RAMP || t === TERRAIN.UPPER_RAMP
                  ? '박석 경사로 위는 성토할 수 없습니다.'
                  : '평지(0.0m)에만 석축 돈대를 쌓아 지대를 높일 수 있습니다.',
            tilesToRaise: [],
            costGold: 0,
            costStone: 0,
            w,
            h,
          };
        }

        if (this.occupancy[i] !== 0) {
          return {
            valid: false,
            reason: '건물이 있는 위치는 지대를 높일 수 없습니다.',
            tilesToRaise: [],
            costGold: 0,
            costStone: 0,
            w,
            h,
          };
        }

        if (this.energyGrid[i] !== 1) {
          return {
            valid: false,
            reason: '봉수대 보급 영역 안에서만 석축 돈대를 축조할 수 있습니다.',
            tilesToRaise: [],
            costGold: 0,
            costStone: 0,
            w,
            h,
          };
        }

        for (const [ndx, ndz] of [
          [1, 0],
          [-1, 0],
          [0, 1],
          [0, -1],
        ]) {
          const nx = x + ndx;
          const nz = z + ndz;
          if (!this.inBounds(nx, nz)) continue;
          const nIdx = this.idx(nx, nz);
          if (this.terrain[nIdx] === TERRAIN.RAMP) {
            const rm = this.rampMeta.get(nIdx);
            if (rm) {
              const sdx = rm.slopeDir === '+X' ? 1 : rm.slopeDir === '-X' ? -1 : 0;
              const sdz = rm.slopeDir === '+Z' ? 1 : rm.slopeDir === '-Z' ? -1 : 0;
              if (ndx === sdx && ndz === sdz) {
                return {
                  valid: false,
                  reason: '기존 박석 경사로의 하단 진입구를 막을 수 없습니다.',
                  tilesToRaise: [],
                  costGold: 0,
                  costStone: 0,
                  w,
                  h,
                };
              }
            }
          }
        }

        tilesToRaise.push(i);
      }
    }

    if (tilesToRaise.length === 0) {
      return {
        valid: false,
        reason: alreadyHighCount > 0 ? '이미 +2.5m 고지대로 성토된 구역입니다.' : '성토할 평지 타일이 없습니다.',
        tilesToRaise: [],
        costGold: 0,
        costStone: 0,
        w,
        h,
      };
    }

    const costGold = tilesToRaise.length * TERRAFORM_COSTS.DONDAE_GOLD_PER_TILE;
    const costStone = tilesToRaise.length * TERRAFORM_COSTS.DONDAE_STONE_PER_TILE;

    if ((this.resources.gold || 0) < costGold) {
      return {
        valid: false,
        reason: `군자금이 부족합니다 (${costGold}냥 필요).`,
        tilesToRaise: [],
        costGold,
        costStone,
        w,
        h,
      };
    }
    if ((this.resources.stone || 0) < costStone) {
      return {
        valid: false,
        reason: `석재가 부족합니다 (석재 ${costStone} 필요).`,
        tilesToRaise: [],
        costGold,
        costStone,
        w,
        h,
      };
    }

    if (this._wouldSealWavePaths(tilesToRaise)) {
      return {
        valid: false,
        reason: '적 상륙 진격로를 절벽으로 완전 봉쇄할 수 없습니다 (우회 통로 또는 경사로 필요).',
        tilesToRaise: [],
        costGold,
        costStone,
        w,
        h,
      };
    }

    return {
      valid: true,
      reason: 'OK',
      tilesToRaise,
      costGold,
      costStone,
      w,
      h,
      claimedTiles: [],
    };
  }

  raiseDondae(tx, tz, w = 2, h = 2) {
    tx = Math.floor(tx);
    tz = Math.floor(tz);
    w = Math.max(1, Math.min(12, Math.floor(w || 2)));
    h = Math.max(1, Math.min(12, Math.floor(h || 2)));
    const check = this.checkRaiseDondae(tx, tz, w, h);
    if (!check.valid) return false;

    this.resources.gold -= check.costGold;
    this.resources.stone -= check.costStone;

    const highY = this._terrainBaseElevation(TERRAIN.HIGH_GROUND);
    for (const tileIdx of check.tilesToRaise) {
      this.terrain[tileIdx] = TERRAIN.HIGH_GROUND;
      this.elevation[tileIdx] = highY;
      this.rampMeta.delete(tileIdx);
    }

    const dummyRect = { x: tx, z: tz, w, h };
    const raisedSet = new Set(check.tilesToRaise);
    for (const list of [this.friendlyUnits, this.infectedUnits]) {
      for (const u of list) {
        if (!u || u.hp <= 0) continue;
        const utx = Math.floor(u.x);
        const utz = Math.floor(u.z);
        if (this.inBounds(utx, utz) && raisedSet.has(this.idx(utx, utz))) {
          let nudged = false;
          for (let ring = 1; ring <= 4 && !nudged; ring++) {
            for (let nz = dummyRect.z - ring; nz < dummyRect.z + dummyRect.h + ring && !nudged; nz++) {
              for (let nx = dummyRect.x - ring; nx < dummyRect.x + dummyRect.w + ring; nx++) {
                if (!this.inBounds(nx, nz) || !this.isWalkableTile(nx, nz, false)) continue;
                const nt = this.terrain[this.idx(nx, nz)];
                if (nt === TERRAIN.GROUND || nt === TERRAIN.RAMP) {
                  u.x = nx + 0.5;
                  u.z = nz + 0.5;
                  u.y = this.getWorldElevation(u.x, u.z);
                  nudged = true;
                  break;
                }
              }
            }
          }
          if (!nudged) {
            u.y = this.getWorldElevation(u.x, u.z);
          }
        }
      }
    }

    this.dirty.terrain = true;
    this.dirty.flowField = true;
    this.dirty.fog = true;
    this.updateFogOfWar();
    this.audioEvents.push({ type: 'build', x: tx + w * 0.5, z: tz + h * 0.5 });
    return { count: check.tilesToRaise.length, tx, tz, w, h };
  }

  /**
   * Validates placing a 2x2 Joseon granite stone-paver ramp (박석 경사로, 0.0m <-> +2.5m)
   * connecting flat GROUND to an adjacent HIGH_GROUND (+2.5m) cliff edge.
   */
  checkRampPlacement(tx, tz, preferredDir = null) {
    tx = Math.floor(tx);
    tz = Math.floor(tz);
    const w = 2;
    const h = 2;
    const costGold = TERRAFORM_COSTS.RAMP_GOLD;
    const costStone = TERRAFORM_COSTS.RAMP_STONE;

    for (let z = tz; z < tz + h; z++) {
      for (let x = tx; x < tx + w; x++) {
        if (x < 2 || x >= this.gridWidth - 2 || z < 2 || z >= this.gridHeight - 2) {
          return { valid: false, reason: '맵 경계에는 박석 경사로를 놓을 수 없습니다.', slopeDir: '-Z', claimedTiles: [] };
        }
        const i = this.idx(x, z);
        if (this.occupancy[i] !== 0) {
          return { valid: false, reason: '이미 건물이 점유 중인 위치입니다.', slopeDir: '-Z', claimedTiles: [] };
        }
        if (this.terrain[i] !== TERRAIN.GROUND) {
          return {
            valid: false,
            reason: '고지대(+2.5m) 절벽 바로 앞 평지(0.0m)에 배치해야 합니다.',
            slopeDir: '-Z',
            claimedTiles: [],
          };
        }
        if (this.energyGrid[i] !== 1) {
          return {
            valid: false,
            reason: '봉수대 보급 영역 안에서만 박석 경사로를 설치할 수 있습니다.',
            slopeDir: '-Z',
            claimedTiles: [],
          };
        }
      }
    }

    const baseDirs = ['-Z', '+Z', '-X', '+X'];
    const orderedDirs = preferredDir && baseDirs.includes(preferredDir)
      ? [preferredDir, ...baseDirs.filter((d) => d !== preferredDir)]
      : baseDirs;

    const isLowlandWalkable = (lx, lz) => {
      if (!this.inBounds(lx, lz)) return false;
      const li = this.idx(lx, lz);
      const lt = this.terrain[li];
      if (
        lt !== TERRAIN.GROUND &&
        lt !== TERRAIN.STONE_VEIN &&
        lt !== TERRAIN.IRON_VEIN &&
        lt !== TERRAIN.OIL_POOL
      ) {
        return false;
      }
      const occ = this.occupancy[li];
      if (occ !== 0) {
        const b = this.findBuildingById(occ);
        if (b && b.typeId !== 'wall_wood' && b.typeId !== 'wall_stone') return false;
      }
      return true;
    };

    let matchedDir = null;
    for (const dir of orderedDirs) {
      let highOk = false;
      let lowOk = false;
      if (dir === '-Z') {
        highOk =
          this.getTerrain(tx, tz - 1) === TERRAIN.HIGH_GROUND &&
          this.getTerrain(tx + 1, tz - 1) === TERRAIN.HIGH_GROUND;
        lowOk = isLowlandWalkable(tx, tz + 2) && isLowlandWalkable(tx + 1, tz + 2);
      } else if (dir === '+Z') {
        highOk =
          this.getTerrain(tx, tz + 2) === TERRAIN.HIGH_GROUND &&
          this.getTerrain(tx + 1, tz + 2) === TERRAIN.HIGH_GROUND;
        lowOk = isLowlandWalkable(tx, tz - 1) && isLowlandWalkable(tx + 1, tz - 1);
      } else if (dir === '-X') {
        highOk =
          this.getTerrain(tx - 1, tz) === TERRAIN.HIGH_GROUND &&
          this.getTerrain(tx - 1, tz + 1) === TERRAIN.HIGH_GROUND;
        lowOk = isLowlandWalkable(tx + 2, tz) && isLowlandWalkable(tx + 2, tz + 1);
      } else if (dir === '+X') {
        highOk =
          this.getTerrain(tx + 2, tz) === TERRAIN.HIGH_GROUND &&
          this.getTerrain(tx + 2, tz + 1) === TERRAIN.HIGH_GROUND;
        lowOk = isLowlandWalkable(tx - 1, tz) && isLowlandWalkable(tx - 1, tz + 1);
      }
      if (highOk && lowOk) {
        matchedDir = dir;
        break;
      }
    }

    if (!matchedDir) {
      return {
        valid: false,
        reason: '2칸 폭의 고지대(+2.5m) 절벽면에 맞닿고 반대편 평지 진입로가 열려 있어야 합니다.',
        slopeDir: preferredDir || '-Z',
        claimedTiles: [],
      };
    }

    if ((this.resources.gold || 0) < costGold) {
      return {
        valid: false,
        reason: `군자금이 부족합니다 (${costGold}냥 필요).`,
        slopeDir: matchedDir,
        claimedTiles: [],
      };
    }
    if ((this.resources.stone || 0) < costStone) {
      return {
        valid: false,
        reason: `석재가 부족합니다 (석재 ${costStone} 필요).`,
        slopeDir: matchedDir,
        claimedTiles: [],
      };
    }

    return {
      valid: true,
      reason: 'OK',
      slopeDir: matchedDir,
      costGold,
      costStone,
      claimedTiles: [],
    };
  }

  placePlayerRamp(tx, tz, preferredDir = null) {
    tx = Math.floor(tx);
    tz = Math.floor(tz);
    const check = this.checkRampPlacement(tx, tz, preferredDir);
    if (!check.valid) return false;

    this.resources.gold -= check.costGold;
    this.resources.stone -= check.costStone;

    this._stampRect(tx, tz, 2, 2, TERRAIN.RAMP, null, check.slopeDir);

    for (const list of [this.friendlyUnits, this.infectedUnits]) {
      for (const u of list) {
        if (!u || u.hp <= 0) continue;
        if (u.x >= tx && u.x < tx + 2 && u.z >= tz && u.z < tz + 2) {
          u.y = this.getWorldElevation(u.x, u.z);
        }
      }
    }

    this.dirty.terrain = true;
    this.dirty.flowField = true;
    this.dirty.fog = true;
    this.updateFogOfWar();
    this.audioEvents.push({ type: 'build', x: tx + 1, z: tz + 1 });
    return { tx, tz, w: 2, h: 2, slopeDir: check.slopeDir };
  }

  canPlaceBuilding(typeId, tx, tz) {
    return this.checkPlacement(typeId, tx, tz).valid;
  }

  placeBuilding(typeId, tx, tz, instant = false) {
    tx = Math.floor(tx);
    tz = Math.floor(tz);
    const check = this.checkPlacement(typeId, tx, tz);
    if (!check.valid) return false;

    const spec = this.config.buildings[typeId];
    if (typeId !== 'command_center' && spec.cost) {
      for (const [resKey, amt] of Object.entries(spec.cost)) {
        if (amt > 0) {
          this.resources[resKey] -= amt;
        }
      }
    }

    const [w, h] = spec.footprint;
    const tileCode = this.terrain[this.idx(tx, tz)];
    const tier = this._tileElevationTier(tileCode);
    const y = this._terrainBaseElevation(
      tier === 2 ? TERRAIN.UPPER_HIGH_GROUND : tier === 1 ? TERRAIN.HIGH_GROUND : TERRAIN.GROUND
    );
    const buildTime = spec.build_time_sec || 0;
    const isInstant = Boolean(instant) || buildTime <= 0;

    const building = {
      id: this.nextEntityId++,
      type: typeId,
      typeId,
      name: spec.name,
      x: tx,
      z: tz,
      w,
      h,
      cx: tx + w * 0.5,
      cz: tz + h * 0.5,
      y,
      hp: isInstant ? spec.hp : Math.max(1, Math.round(spec.hp * 0.25)),
      maxHp: spec.hp,
      state: isInstant ? 'ACTIVE' : 'UNDER_CONSTRUCTION',
      buildProgress: isInstant ? buildTime : 0,
      buildTime,
      isPowered: true,
      starved: false,
      active_glb: spec.glb,
      glb: spec.glb,
      ruin_glb: spec.ruin_glb || null,
      claimedList: check.claimedTiles.slice(),
      attackTimer: 0,
      facingYaw: 0,
      baseCooldownSec: spec.combat ? spec.combat.cooldown_sec : 0,
      effectiveCooldownSec: spec.combat ? spec.combat.cooldown_sec : 0,
      cooldownSec: spec.combat ? spec.combat.cooldown_sec : 0,
      trainQueue: [],
    };

    for (let z = tz; z < tz + h; z++) {
      for (let x = tx; x < tx + w; x++) {
        this.occupancy[this.idx(x, z)] = building.id;
      }
    }
    for (const cIdx of building.claimedList) {
      this.claimedTiles[cIdx] = building.id;
    }

    this.buildings.push(building);
    this._nudgeUnitsOutOfFootprint(building);

    this.recomputeEnergyGrid();
    this.recomputePoolsAndIncome();
    this.updateFogOfWar();
    this.dirty.flowField = true;
    this.dirty.buildings = true;

    if (typeId !== 'command_center') {
      this.audioEvents.push({ type: 'build', x: building.cx, z: building.cz });
    }

    return building;
  }

  _nudgeUnitsOutOfFootprint(b) {
    const minX = b.x;
    const maxX = b.x + b.w;
    const minZ = b.z;
    const maxZ = b.z + b.h;
    const allUnits = [this.friendlyUnits, this.infectedUnits];

    for (const list of allUnits) {
      for (const u of list) {
        if (!u || u.hp <= 0) continue;
        if (u.x >= minX && u.x < maxX && u.z >= minZ && u.z < maxZ) {
          const spot = this._findPerimeterSpawnTile(b);
          if (spot) {
            u.x = spot.x;
            u.z = spot.z;
            u.y = this.getWorldElevation(u.x, u.z);
          }
        }
      }
    }
  }

  _findPerimeterSpawnTile(b, indexOffset = 0) {
    const bLevel = this._tileElevationTier(this.terrain[this.idx(b.x, b.z)]);
    const candidates = [];

    for (let ring = 1; ring <= 2 && candidates.length === 0; ring++) {
      for (let z = b.z - ring; z < b.z + b.h + ring; z++) {
        for (let x = b.x - ring; x < b.x + b.w + ring; x++) {
          const inside = x >= b.x && x < b.x + b.w && z >= b.z && z < b.z + b.h;
          if (inside || !this.inBounds(x, z)) continue;
          if (!this.isWalkableTile(x, z, false)) continue;
          const t = this.terrain[this.idx(x, z)];
          const lvl =
            t === TERRAIN.RAMP || t === TERRAIN.UPPER_RAMP ? bLevel : this._tileElevationTier(t);
          if (lvl === bLevel) {
            candidates.push({ tx: x, tz: z });
          }
        }
      }
    }

    if (candidates.length === 0) return null;
    const chosen = candidates[indexOffset % candidates.length];
    const lap = Math.floor(indexOffset / candidates.length);
    const angle = (indexOffset * 2.39996) % (Math.PI * 2);
    const jitter = lap > 0 ? Math.min(0.32, 0.14 * lap) : 0;
    return {
      x: chosen.tx + 0.5 + Math.cos(angle) * jitter,
      z: chosen.tz + 0.5 + Math.sin(angle) * jitter,
    };
  }

  _cancelOrphanedResearch(lostBuildingType) {
    if (!this.tech.active || this.tech.active.buildingType !== lostBuildingType) return;
    const stillHasActive = this.buildings.some(
      (b) => b && !b._removed && b.typeId === lostBuildingType && b.state === 'ACTIVE'
    );
    if (!stillHasActive) {
      this.tech.active = null;
    }
  }

  demolishBuilding(id) {
    const b = this.findBuildingById(id);
    if (!b || b._removed) return false;
    if (b.typeId === 'command_center' || b.state === 'INFECTED_RUIN') return false;

    const spec = this.config.buildings[b.typeId];
    if (spec && spec.cost) {
      for (const [k, amt] of Object.entries(spec.cost)) {
        if (amt > 0) {
          this.resources[k] = Math.min(this.storageCaps[k], (this.resources[k] || 0) + Math.floor(amt * 0.5));
        }
      }
    }

    for (let z = b.z; z < b.z + b.h; z++) {
      for (let x = b.x; x < b.x + b.w; x++) {
        if (this.inBounds(x, z) && this.occupancy[this.idx(x, z)] === b.id) {
          this.occupancy[this.idx(x, z)] = 0;
        }
      }
    }
    for (const cIdx of b.claimedList || []) {
      if (this.claimedTiles[cIdx] === b.id) {
        this.claimedTiles[cIdx] = 0;
      }
    }

    b._removed = true;
    const idxInList = this.buildings.indexOf(b);
    if (idxInList !== -1) this.buildings.splice(idxInList, 1);
    if (this.selectedBuildingId === b.id) this.selectedBuildingId = null;

    this._cancelOrphanedResearch(b.typeId);
    this.recomputeEnergyGrid();
    this.recomputePoolsAndIncome();
    this.updateFogOfWar();
    this.dirty.flowField = true;
    this.dirty.buildings = true;
    return true;
  }

  upgradeBuilding(id) {
    const b = this.findBuildingById(id);
    if (!b || b.state !== 'ACTIVE' || b._removed) return false;

    const curSpec = this.config.buildings[b.typeId];
    const nextType = curSpec && curSpec.upgrades_to;
    if (!nextType) return false;

    const nextSpec = this.config.buildings[nextType];
    if (!nextSpec) return false;

    if (nextSpec.required_tech && !this.tech.completed.has(nextSpec.required_tech)) {
      return false;
    }

    if (nextSpec.cost) {
      for (const [k, amt] of Object.entries(nextSpec.cost)) {
        if (amt > 0 && (this.resources[k] || 0) < amt) return false;
      }
    }

    const curNet = curSpec.net_effects || {};
    const nextNet = nextSpec.net_effects || {};
    const dWorkers = (nextNet.workers || 0) - (curNet.workers || 0);
    const dFood = (nextNet.food || 0) - (curNet.food || 0);
    const dEnergy = (nextNet.energy || 0) - (curNet.energy || 0);
    if (dWorkers < 0 && this.pools.workers + dWorkers < 0) return false;
    if (dFood < 0 && this.pools.food + dFood < 0) return false;
    if (dEnergy < 0 && this.pools.energy + dEnergy < 0) return false;

    if (nextSpec.cost) {
      for (const [k, amt] of Object.entries(nextSpec.cost)) {
        if (amt > 0) this.resources[k] -= amt;
      }
    }

    b.type = nextType;
    b.typeId = nextType;
    b.name = nextSpec.name;
    b.maxHp = nextSpec.hp;
    b.hp = nextSpec.hp;
    b.active_glb = nextSpec.glb;
    b.glb = nextSpec.glb;
    b.ruin_glb = nextSpec.ruin_glb || null;

    this.recomputeEnergyGrid();
    this.recomputePoolsAndIncome();
    this.updateFogOfWar();
    this.dirty.flowField = true;
    this.dirty.buildings = true;
    this.audioEvents.push({ type: 'build', x: b.cx, z: b.cz });
    return true;
  }

  addNoise(tx, tz, amount) {
    const ix = Math.floor(tx);
    const iz = Math.floor(tz);
    if (!this.inBounds(ix, iz) || amount <= 0) return;
    const i = this.idx(ix, iz);
    this.noiseGrid[i] = Math.min(500.0, this.noiseGrid[i] + amount);
  }

  damageBuilding(buildingOrId, amount) {
    const b = typeof buildingOrId === 'object' ? buildingOrId : this.findBuildingById(buildingOrId);
    if (!b || b.state === 'INFECTED_RUIN' || b._removed || amount <= 0) return;
    b.hp = Math.max(0, b.hp - amount);
    this.addNoise(Math.floor(b.cx), Math.floor(b.cz), 15.0);
    if (b.hp <= 0) {
      this.resolveZeroHpBuildings();
    }
  }

  resolveZeroHpBuildings() {
    let anyChanged = false;

    for (let i = this.buildings.length - 1; i >= 0; i--) {
      const b = this.buildings[i];
      if (!b || b._removed || b.state === 'INFECTED_RUIN') continue;
      if (b.hp > 0) continue;

      anyChanged = true;
      const spec = this.config.buildings[b.typeId] || {};

      // Release claimed harvest tiles
      for (const cIdx of b.claimedList || []) {
        if (this.claimedTiles[cIdx] === b.id) {
          this.claimedTiles[cIdx] = 0;
        }
      }
      b.claimedList = [];
      b.trainQueue = [];

      if (spec.infectable) {
        b.hp = 0;
        b.state = 'INFECTED_RUIN';
        b.active_glb = spec.ruin_glb || (b.w >= 3 ? 'ruin_3x3.glb' : 'ruin_2x2.glb');
        this.stats.buildingsInfected += 1;

        const centerTx = Math.floor(b.cx);
        const centerTz = Math.floor(b.cz);
        this.addNoise(centerTx, centerTz, 120.0);

        const spawnCount = spec.spawn_infected_on_fall || 3;
        for (let s = 0; s < spawnCount; s++) {
          const spot = this._findPerimeterSpawnTile(b, s);
          const sx = spot ? spot.x : b.cx;
          const sz = spot ? spot.z : b.cz;
          this.spawnUnit('infected', 'runner', sx, sz, {
            isWave: true,
            facingYaw: (s / Math.max(1, spawnCount)) * Math.PI * 2,
          });
        }

        this._cancelOrphanedResearch(b.typeId);
        this.audioEvents.push({ type: 'infection', x: b.cx, z: b.cz });
      } else {
        b._removed = true;
        for (let z = b.z; z < b.z + b.h; z++) {
          for (let x = b.x; x < b.x + b.w; x++) {
            if (this.inBounds(x, z) && this.occupancy[this.idx(x, z)] === b.id) {
              this.occupancy[this.idx(x, z)] = 0;
            }
          }
        }
        this.buildings.splice(i, 1);
        if (this.selectedBuildingId === b.id) {
          this.selectedBuildingId = null;
        }
        if (b.typeId === 'command_center') {
          this.gameStatus = 'DEFEAT';
        }
      }
    }

    if (anyChanged) {
      this.recomputeEnergyGrid();
      this.recomputePoolsAndIncome();
      this.updateFogOfWar();
      this.dirty.flowField = true;
      this.dirty.buildings = true;
      this.checkVictoryDefeat();
    }
  }

  spawnUnit(side, typeId, x, z, opts = {}) {
    const group = side === 'friendly' ? this.config.units.friendly : this.config.units.infected;
    const spec = group && group[typeId];
    if (!spec) {
      throw new Error(`Unknown ${side} unit type "${typeId}"`);
    }

    const wx = Math.max(0.4, Math.min(this.gridWidth - 0.4, Number(x)));
    const wz = Math.max(0.4, Math.min(this.gridHeight - 0.4, Number(z)));
    const wy = this.getWorldElevation(wx, wz);

    const yaw = opts.facingYaw ?? 0;
    const unit = {
      id: this.nextEntityId++,
      side,
      type: typeId,
      typeId,
      name: spec.name,
      glb: spec.glb,
      x: wx,
      y: wy,
      z: wz,
      vx: 0,
      vz: 0,
      facingYaw: yaw,
      facingAngle: yaw,
      rotY: yaw,
      hp: opts.hp ?? spec.hp,
      maxHp: spec.hp,
      armor: spec.armor || 0,
      speed: spec.speed_tiles_per_sec,
      damage: spec.damage,
      cooldownSec: spec.cooldown_sec,
      attackTimer: opts.attackTimer ?? 0,
      range: spec.range,
      aoeType: spec.aoe_type || (spec.aoe_radius > 0 ? 'splash' : 'single'),
      aoeRadius: spec.aoe_radius || 0,
      coneAngleDeg: spec.cone_angle_deg || 0,
      visionRange: spec.vision_range || spec.aggro_range || 7.0,
      noisePerShot: spec.noise_per_shot || 0,
      aggroRange: spec.aggro_range || 7.0,
      noiseListenRadius: spec.noise_listen_radius || 18.0,
      radius: spec.radius || 0.28,
      order: opts.order || 'IDLE',
      state: opts.state || (opts.isWave ? 'WAVE_ADVANCE' : 'IDLE'),
      targetX: opts.targetX ?? null,
      targetZ: opts.targetZ ?? null,
      targetId: opts.targetId ?? null,
      noiseTargetX: null,
      noiseTargetZ: null,
      isAmbient: Boolean(opts.isAmbient),
      isWave: Boolean(opts.isWave),
      marchToBase: Boolean(opts.isWave || opts.marchToBase),
      animTime: ((this.nextEntityId * 37) % 628) * 0.01,
    };

    if (side === 'friendly') {
      this.friendlyUnits.push(unit);
      this.recomputePoolsAndIncome();
      this.dirty.fog = true;
    } else {
      this.infectedUnits.push(unit);
    }

    return unit;
  }

  startResearch(techId) {
    const techSpec = this.config.tech_tree.find((t) => t.id === techId);
    if (!techSpec) return false;
    if (this.tech.completed.has(techId)) return false;
    if (this.tech.active !== null) return false;

    for (const pre of techSpec.prerequisites || []) {
      if (!this.tech.completed.has(pre)) return false;
    }

    const activeResearchBuilding = this.buildings.find(
      (b) => b && !b._removed && b.typeId === techSpec.building && b.state === 'ACTIVE'
    );
    if (!activeResearchBuilding) return false;

    if ((this.resources.gold || 0) < techSpec.cost_gold) return false;

    this.resources.gold -= techSpec.cost_gold;
    this.tech.active = {
      id: techSpec.id,
      techId: techSpec.id,
      name: techSpec.name,
      progress: 0,
      progressRatio: 0,
      duration: techSpec.research_time_sec,
      totalSec: techSpec.research_time_sec,
      buildingType: techSpec.building,
    };
    return true;
  }

  trainUnit(buildingId, unitId) {
    const b = this.findBuildingById(buildingId);
    if (!b || b.state !== 'ACTIVE' || b._removed) return false;

    const bSpec = this.config.buildings[b.typeId];
    if (!bSpec || !Array.isArray(bSpec.trainable_units) || !bSpec.trainable_units.includes(unitId)) {
      return false;
    }

    const maxQueue = bSpec.max_queue || 5;
    if (b.trainQueue.length >= maxQueue) return false;

    const uSpec = this.config.units.friendly[unitId];
    if (!uSpec) return false;
    if (uSpec.required_tech && !this.tech.completed.has(uSpec.required_tech)) return false;

    const cost = uSpec.cost || {};
    if ((this.resources.gold || 0) < (cost.gold || 0)) return false;
    if ((this.resources.wood || 0) < (cost.wood || 0)) return false;
    if ((this.resources.iron || 0) < (cost.iron || 0)) return false;
    if ((this.resources.oil || 0) < (cost.oil || 0)) return false;
    if (this.pools.workers < (cost.workers || 1)) return false;

    this.resources.gold -= cost.gold || 0;
    this.resources.wood -= cost.wood || 0;
    this.resources.iron -= cost.iron || 0;
    this.resources.oil -= cost.oil || 0;

    b.trainQueue.push({
      unitId,
      progress: 0,
      duration: uSpec.train_time_sec,
    });

    this.recomputePoolsAndIncome();
    return true;
  }

  updateColonyProgress(simDt) {
    if (simDt <= 0) return;

    this.resolveZeroHpBuildings();

    let colonyDirty = false;
    for (const b of this.buildings) {
      if (!b || b._removed || b.state === 'INFECTED_RUIN') continue;

      if (b.state === 'UNDER_CONSTRUCTION') {
        const prevHpFrac = b.buildTime > 0 ? b.buildProgress / b.buildTime : 1;
        b.buildProgress += simDt;
        const nextFrac = b.buildTime > 0 ? Math.min(1, b.buildProgress / b.buildTime) : 1;
        const hpGain = (nextFrac - prevHpFrac) * b.maxHp * 0.75;
        b.hp = Math.min(b.maxHp, b.hp + Math.max(0, hpGain));

        if (b.buildProgress + 1e-6 >= b.buildTime) {
          b.buildProgress = b.buildTime;
          b.hp = b.maxHp;
          b.state = 'ACTIVE';
          colonyDirty = true;
        }
      } else if (b.state === 'ACTIVE' && Array.isArray(b.trainQueue) && b.trainQueue.length > 0) {
        const speedMult = b.isPowered !== false ? 1.0 : 0.5;
        const head = b.trainQueue[0];
        head.progress += simDt * speedMult;
        if (head.progress + 1e-6 >= head.duration) {
          b.trainQueue.shift();
          const spot = this._findPerimeterSpawnTile(b, this.friendlyUnits.length);
          const sx = spot ? spot.x : b.cx;
          const sz = spot ? spot.z : b.z + b.h + 0.5;
          this.spawnUnit('friendly', head.unitId, sx, sz);
          colonyDirty = true;
        }
      }
    }

    // Update active tech research
    if (this.tech.active) {
      const researchLab = this.buildings.find(
        (b) => b && !b._removed && b.typeId === this.tech.active.buildingType && b.state === 'ACTIVE'
      );
      if (!researchLab) {
        this.tech.active = null;
      } else {
        const mult = researchLab.isPowered !== false ? 1.0 : 0.5;
        this.tech.active.progress += simDt * mult;
        this.tech.active.progressRatio = Math.min(
          1,
          this.tech.active.progress / Math.max(0.01, this.tech.active.duration)
        );
        if (this.tech.active.progress + 1e-6 >= this.tech.active.duration) {
          this.tech.completed.add(this.tech.active.id);
          this.tech.active = null;
        }
      }
    }

    if (colonyDirty) {
      this.recomputeEnergyGrid();
      this.recomputePoolsAndIncome();
      this.updateFogOfWar();
      this.dirty.buildings = true;
      this.dirty.flowField = true;
    }

    this.updateWaveTimeline();
  }

  updateWaveTimeline() {
    const hoursPerDay = this.config.world_config.hours_per_day || 24;
    const waves = this.config.waves || [];
    let currentWarning = null;

    for (const w of waves) {
      const wIdx = w.wave_index;
      if (this.waveState.spawnedWaves.has(wIdx)) continue;

      const warnHours = (w.warning_day - 1) * hoursPerDay + w.warning_hour;
      const spawnHours = (w.spawn_day - 1) * hoursPerDay + w.spawn_hour;

      if (this.clock.totalHours + 1e-6 >= spawnHours) {
        this.spawnWave(w);
      } else if (this.clock.totalHours + 1e-6 >= warnHours) {
        if (!currentWarning) {
          currentWarning = {
            waveIndex: wIdx,
            edges: w.edges.slice(),
            hoursRemaining: Math.max(0, Number((spawnHours - this.clock.totalHours).toFixed(2))),
            spawnDay: w.spawn_day,
            spawnHour: w.spawn_hour,
            isFinalWave: Boolean(w.is_final_wave),
          };
          if (!this.waveState.warnedWaves.has(wIdx)) {
            this.waveState.warnedWaves.add(wIdx);
            this.audioEvents.push({ type: 'wave_warning', waveIndex: wIdx });
          }
        }
      }
    }

    this.waveState.activeWarning = currentWarning;
  }

  spawnWave(waveSpec) {
    if (!waveSpec || this.waveState.spawnedWaves.has(waveSpec.wave_index)) return 0;

    this.waveState.spawnedWaves.add(waveSpec.wave_index);
    if (waveSpec.is_final_wave) {
      this.waveState.finalWaveSpawned = true;
    }

    const edgeConfigs = this.config.terrain_generation.wave_spawn_edges || {};
    const comp = waveSpec.composition_per_edge || {};
    const center = this.config.world_config.command_center_spawn;
    let totalSpawned = 0;

    for (const edgeName of waveSpec.edges || []) {
      const edge = edgeConfigs[edgeName] || { x: 60, z: 2, spread_radius: 6 };
      const rad = edge.spread_radius || 6;

      // Precollect walkable ground tiles around the spawn edge
      const walkableSpots = [];
      for (let r = 0; r <= rad + 6 && walkableSpots.length < 160; r++) {
        for (let z = edge.z - r; z <= edge.z + r; z++) {
          for (let x = edge.x - r; x <= edge.x + r; x++) {
            if (Math.max(Math.abs(x - edge.x), Math.abs(z - edge.z)) !== r) continue;
            if (!this.inBounds(x, z)) continue;
            if (this.isWalkableTile(x, z, false)) {
              walkableSpots.push({ tx: x, tz: z });
            }
          }
        }
      }
      if (walkableSpots.length === 0) {
        walkableSpots.push({ tx: edge.x, tz: edge.z });
      }

      let edgeUnitCounter = 0;
      for (const [unitType, count] of Object.entries(comp)) {
        for (let i = 0; i < count; i++) {
          const spot = walkableSpots[edgeUnitCounter % walkableSpots.length];
          const lap = Math.floor(edgeUnitCounter / walkableSpots.length);
          const ang = ((edgeUnitCounter * 137.508) * Math.PI) / 180;
          const jitterR = Math.min(0.38, 0.1 + (lap % 4) * 0.08);
          const sx = spot.tx + 0.5 + Math.cos(ang) * jitterR;
          const sz = spot.tz + 0.5 + Math.sin(ang) * jitterR;
          const yaw = Math.atan2(center.x - sx, center.z - sz);

          this.spawnUnit('infected', unitType, sx, sz, {
            isWave: true,
            state: 'WAVE_ADVANCE',
            targetX: center.x,
            targetZ: center.z,
            facingYaw: yaw,
          });

          edgeUnitCounter++;
          totalSpawned++;
        }
      }
    }

    this.waveState.spawnedCounts[waveSpec.wave_index] = totalSpawned;
    return totalSpawned;
  }

  updateFogOfWar() {
    const w = this.gridWidth;
    const h = this.gridHeight;
    const fog = this.fogGrid;
    const total = w * h;
    for (let i = 0; i < total; i++) {
      if (fog[i] === 2) {
        fog[i] = 1;
      }
    }

    const hgBonus = this.config.world_config.high_ground_vision_bonus || 2.0;
    const hgY = this.config.three_scene_config.elevations.HIGH_GROUND;
    const upperHgY = this.config.three_scene_config.elevations.UPPER_HIGH_GROUND ?? 5.5;

    const revealCircle = (cx, cz, radius) => {
      const originX = Math.floor(cx);
      const originZ = Math.floor(cz);
      const offsets = getVisionDiskOffsets(radius);
      for (let i = 0; i < offsets.length; i += 2) {
        const tx = originX + offsets[i];
        const tz = originZ + offsets[i + 1];
        if (tx >= 0 && tx < w && tz >= 0 && tz < h) {
          fog[tz * w + tx] = 2;
        }
      }
    };

    for (let i = 0; i < this.buildings.length; i++) {
      const b = this.buildings[i];
      if (!b || b._removed || b.state === 'INFECTED_RUIN') continue;
      const spec = this.config.buildings[b.typeId];
      if (!spec) continue;
      let vis = spec.vision_range || 6;
      if (b.y >= upperHgY - 0.2) vis += hgBonus + 1.5;
      else if (b.y >= hgY - 0.1) vis += hgBonus;
      revealCircle(b.cx, b.cz, vis);
    }

    for (let i = 0; i < this.friendlyUnits.length; i++) {
      const u = this.friendlyUnits[i];
      if (!u || u.hp <= 0) continue;
      let vis = u.visionRange || 7;
      const uTerrain = this.getTerrain(u.x, u.z);
      if (uTerrain === TERRAIN.UPPER_HIGH_GROUND) vis += hgBonus + 1.5;
      else if (uTerrain === TERRAIN.HIGH_GROUND) vis += hgBonus;
      revealCircle(u.x, u.z, vis);
    }

    this.dirty.fog = true;
  }

  checkVictoryDefeat() {
    if (this.gameStatus !== 'PLAYING') return this.gameStatus;

    const cc = this.findCommandCenter();
    if (!cc || cc.hp <= 0 || cc._removed) {
      this.gameStatus = 'DEFEAT';
      return this.gameStatus;
    }

    if (this.waveState.finalWaveSpawned) {
      let aliveInfected = 0;
      for (let i = 0; i < this.infectedUnits.length; i++) {
        if (this.infectedUnits[i].hp > 0) {
          aliveInfected++;
          break;
        }
      }
      if (aliveInfected === 0) {
        this.gameStatus = 'VICTORY';
      }
    }

    return this.gameStatus;
  }

  getStateDump() {
    let aliveFriendly = 0;
    for (const u of this.friendlyUnits) {
      if (u && u.hp > 0) aliveFriendly++;
    }
    let aliveInfected = 0;
    const infectedByType = { walker: 0, runner: 0, chubby: 0, spitter: 0 };
    for (const u of this.infectedUnits) {
      if (u && u.hp > 0) {
        aliveInfected++;
        if (infectedByType[u.typeId] !== undefined) infectedByType[u.typeId]++;
      }
    }

    return {
      seed: this.seed,
      battleId: this.battleId,
      battleMeta: this.battleMeta ? { ...this.battleMeta } : null,
      gameStatus: this.gameStatus,
      clock: {
        day: this.clock.day,
        hour: Number(this.clock.hour.toFixed(3)),
        totalHours: Number(this.clock.totalHours.toFixed(3)),
        ingameTimeElapsed: Number(this.clock.ingameTimeElapsed.toFixed(4)),
        isPaused: this.clock.isPaused,
        economyTickCount: this.clock.economyTickCount,
      },
      resources: { ...this.resources },
      storageCaps: { ...this.storageCaps },
      pools: { ...this.pools },
      incomePerTick: { ...this.incomePerTick },
      buildingsCount: this.buildings.length,
      buildings: this.buildings.map((b) => ({
        id: b.id,
        typeId: b.typeId,
        x: b.x,
        z: b.z,
        y: b.y,
        hp: Number(b.hp.toFixed(2)),
        maxHp: b.maxHp,
        state: b.state,
        isPowered: b.isPowered,
        starved: Boolean(b.starved),
        active_glb: b.active_glb,
        effectiveCooldownSec: b.effectiveCooldownSec,
        claimedCount: Array.isArray(b.claimedList) ? b.claimedList.length : 0,
      })),
      friendlyUnitCount: aliveFriendly,
      infectedUnitCount: aliveInfected,
      infectedByType,
      tech: {
        completed: Array.from(this.tech.completed),
        active: this.tech.active ? { ...this.tech.active } : null,
      },
      waveState: {
        spawnedWaves: Array.from(this.waveState.spawnedWaves),
        spawnedCounts: { ...this.waveState.spawnedCounts },
        activeWarning: this.waveState.activeWarning ? { ...this.waveState.activeWarning } : null,
        finalWaveSpawned: this.waveState.finalWaveSpawned,
      },
      stats: { ...this.stats },
    };
  }
}
