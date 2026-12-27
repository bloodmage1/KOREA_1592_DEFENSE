// ============================================================================
// src/ui/minimap.js
// Joseon Tactical Map Minimap (12, 866, 236x204) — V-06 & V-07
// - 9 Joseon Terrain Types + 3-Tier Fog of War (0: #090807, 1: ~48% dimmed, 2: 100% bright)
// - Palace, Fortress Walls, Joseon Structures, Friendly Soldiers & Fog-Culled Invaders
// - White Rotated Isometric Camera Frustum Box from cameraBounds
// - Pulsing 22x22px Crimson Invasion / Kabuto-Skull Marker on Active Wave Edges (N/E/S/W)
// - Click & Drag Camera Jump -> onJumpCamera(wx, wz)
// ============================================================================

import { getBuildingsArray } from './tooltip.js';

// RGB triples for the 9 Joseon terrain codes (0..8)
const TERRAIN_RGB = [
  [78, 65, 46],    // 0: GROUND (Joseon dry ochre soil)
  [24, 82, 118],   // 1: WATER (Korean coast & river indigo-teal)
  [114, 110, 104], // 2: ROCK (steep granite cliff)
  [34, 88, 44],    // 3: FOREST (Korean red pine forest)
  [188, 184, 174], // 4: STONE_VEIN (bright Joseon granite quarry vein)
  [110, 146, 188], // 5: IRON_VEIN (iron ore vein)
  [96, 76, 36],    // 6: OIL_POOL / SALTPETER_GROUND (유황·염초지 warm sulfur-ochre)
  [122, 102, 68],  // 7: HIGH_GROUND (elevated mountain fortress plateau +2.5m)
  [158, 136, 94],  // 8: RAMP (sloped fortress access ramp 0->2.5m)
  [184, 158, 108], // 9: UPPER_HIGH_GROUND (royal inner citadel +5.5m)
  [212, 190, 142]  // 10: UPPER_RAMP (inner citadel stone stairs 2.5->5.5m)
];

function hexToRgb(hex, fallback = [9, 8, 7]) {
  if (typeof hex !== 'string') return fallback;
  const clean = hex.replace('#', '').trim();
  if (clean.length !== 6) return fallback;
  const num = parseInt(clean, 16);
  if (Number.isNaN(num)) return fallback;
  return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
}

function packAbgr(r, g, b, a = 255) {
  return ((a & 255) << 24) | ((b & 255) << 16) | ((g & 255) << 8) | (r & 255);
}

export class Minimap {
  constructor(rootEl, config, callbacks = {}) {
    this.rootEl = rootEl;
    this.config = config;
    this.callbacks = callbacks;

    const layout = config?.ui_layout?.minimap_panel || { x: 12, y: 866, width: 236, height: 204 };
    this.gridW = config?.world_config?.grid_width || 120;
    this.gridH = config?.world_config?.grid_height || 120;

    // Panel outer container strictly matching layout.json (12, 866, 236x204)
    this.panelEl = document.createElement('div');
    this.panelEl.className = 'hud-panel minimap-panel';
    this.panelEl.style.left = `${layout.x}px`;
    this.panelEl.style.top = `${layout.y}px`;
    this.panelEl.style.width = `${layout.width}px`;
    this.panelEl.style.height = `${layout.height}px`;

    this.innerFrame = document.createElement('div');
    this.innerFrame.className = 'minimap-inner-frame';

    // Inner canvas pixel dimensions (236 - 16 = 220x188)
    this.canvasW = Math.max(120, layout.width - 16);
    this.canvasH = Math.max(120, layout.height - 16);

    this.canvas = document.createElement('canvas');
    this.canvas.className = 'minimap-canvas';
    this.canvas.width = this.canvasW;
    this.canvas.height = this.canvasH;
    this.ctx = this.canvas.getContext('2d', { alpha: false });

    // Joseon Korean directional compass micro-labels
    for (const [cls, txt] of [
      ['minimap-compass-n', '북'],
      ['minimap-compass-s', '남'],
      ['minimap-compass-w', '서'],
      ['minimap-compass-e', '동']
    ]) {
      const tag = document.createElement('span');
      tag.className = `minimap-compass-tag ${cls}`;
      tag.textContent = txt;
      this.innerFrame.appendChild(tag);
    }

    this.innerFrame.insertBefore(this.canvas, this.innerFrame.firstChild);
    this.panelEl.appendChild(this.innerFrame);
    this.rootEl.appendChild(this.panelEl);

    this._initOffscreenBuffer(this.gridW, this.gridH);
    this._buildColorTables();
    this._fallbackTerrain = this._buildFallbackTerrainFromConfig();

    this._frameCounter = 0;
    this._isDragging = false;
    this._gridOrderCache = null;

    this._bindPointerEvents();
  }

  _initOffscreenBuffer(w, h) {
    this.gridW = w;
    this.gridH = h;
    this.offCanvas = document.createElement('canvas');
    this.offCanvas.width = w;
    this.offCanvas.height = h;
    this.offCtx = this.offCanvas.getContext('2d', { alpha: false });
    this.imgData = this.offCtx.createImageData(w, h);
    this.pixelBuf = new Uint32Array(this.imgData.data.buffer);
  }

  _buildColorTables() {
    const fogHex = this.config?.three_scene_config?.lighting?.fog_unexplored_color || '#090807';
    const [ur, ug, ub] = hexToRgb(fogHex, [9, 8, 7]);
    this.unexploredAbgr = packAbgr(ur, ug, ub, 255);

    // Explored dim factor (~0.48 per V-06)
    const rawDim = this.config?.three_scene_config?.lighting?.fog_explored_dim_factor;
    const dim = typeof rawDim === 'number' ? Math.max(0.42, Math.min(0.55, rawDim + 0.03)) : 0.48;

    this.visibleLut = new Uint32Array(TERRAIN_RGB.length);
    this.exploredLut = new Uint32Array(TERRAIN_RGB.length);
    this.highGroundRidgeVisible = packAbgr(162, 138, 96, 255);
    this.highGroundRidgeExplored = packAbgr(
      Math.round(162 * dim),
      Math.round(138 * dim),
      Math.round(96 * dim),
      255
    );

    for (let i = 0; i < TERRAIN_RGB.length; i++) {
      const [r, g, b] = TERRAIN_RGB[i];
      this.visibleLut[i] = packAbgr(r, g, b, 255);
      this.exploredLut[i] = packAbgr(
        Math.round(r * dim),
        Math.round(g * dim),
        Math.round(b * dim),
        255
      );
    }
  }

  _buildFallbackTerrainFromConfig() {
    const arr = new Uint8Array(this.gridW * this.gridH);
    const features = this.config?.terrain_generation?.fixed_chokepoints_and_features || [];
    for (const f of features) {
      if (!f?.rect) continue;
      const code = Number(f.code) || 0;
      const x0 = Math.max(0, f.rect.x);
      const z0 = Math.max(0, f.rect.z);
      const x1 = Math.min(this.gridW, x0 + f.rect.w);
      const z1 = Math.min(this.gridH, z0 + f.rect.h);
      for (let z = z0; z < z1; z++) {
        for (let x = x0; x < x1; x++) {
          arr[z * this.gridW + x] = code;
        }
      }
    }
    return arr;
  }

  _bindPointerEvents() {
    const jumpFromEvent = (e) => {
      const rect = this.canvas.getBoundingClientRect();
      if (rect.width <= 0 || rect.height <= 0) return;
      const u = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      const v = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));
      const wx = +(u * this.gridW).toFixed(2);
      const wz = +(v * this.gridH).toFixed(2);
      const cb =
        this.callbacks.onJumpCamera ||
        this.callbacks.onMinimapClick ||
        this.callbacks.onCameraJump;
      if (typeof cb === 'function') {
        cb(wx, wz);
      }
    };

    this._onPointerDown = (e) => {
      if (e.button !== 0) return;
      e.stopPropagation();
      this._isDragging = true;
      if (this.canvas.setPointerCapture) {
        try { this.canvas.setPointerCapture(e.pointerId); } catch (_) { /* ignore */ }
      }
      jumpFromEvent(e);
    };

    this._onPointerMove = (e) => {
      if (!this._isDragging) return;
      e.stopPropagation();
      jumpFromEvent(e);
    };

    this._onPointerUp = (e) => {
      if (!this._isDragging) return;
      this._isDragging = false;
      if (this.canvas.releasePointerCapture) {
        try { this.canvas.releasePointerCapture(e.pointerId); } catch (_) { /* ignore */ }
      }
    };

    this.canvas.addEventListener('pointerdown', this._onPointerDown);
    this.canvas.addEventListener('pointermove', this._onPointerMove);
    this.canvas.addEventListener('pointerup', this._onPointerUp);
    this.canvas.addEventListener('pointercancel', this._onPointerUp);
  }

  _detectTerrainIndexing(terrain) {
    if (!terrain) return '1d-zx';
    if (this._gridOrderCache && this._cachedTerrainRef === terrain) {
      return this._gridOrderCache;
    }
    this._cachedTerrainRef = terrain;

    const is2D = Array.isArray(terrain[0]) || ArrayBuffer.isView(terrain[0]);
    if (is2D) {
      if (this.gridW > 55 && terrain[42]?.[55] === 1 && terrain[55]?.[42] !== 1) {
        this._gridOrderCache = '2d-xz';
      } else if (this.gridW > 55 && terrain[55]?.[42] === 1 && terrain[42]?.[55] !== 1) {
        this._gridOrderCache = '2d-zx';
      } else {
        this._gridOrderCache = '2d-xz';
      }
    } else {
      const vRowMajor = this.gridW > 55 ? terrain[55 * this.gridW + 42] : 0;
      const vColMajor = this.gridW > 55 ? terrain[42 * this.gridH + 55] : 0;
      if (vRowMajor === 1 && vColMajor !== 1) {
        this._gridOrderCache = '1d-zx';
      } else if (vColMajor === 1 && vRowMajor !== 1) {
        this._gridOrderCache = '1d-xz';
      } else {
        this._gridOrderCache = '1d-zx';
      }
    }
    return this._gridOrderCache;
  }

  _sampleGrid(grid, x, z, mode) {
    if (!grid) return 0;
    if (mode === '2d-xz') return grid[x]?.[z] ?? 0;
    if (mode === '2d-zx') return grid[z]?.[x] ?? 0;
    if (mode === '1d-xz') return grid[x * this.gridH + z] ?? 0;
    return grid[z * this.gridW + x] ?? 0;
  }

  _detectFogIndexing(fog, terrainMode) {
    if (!fog) return terrainMode;
    const is2D = Array.isArray(fog[0]) || ArrayBuffer.isView(fog[0]);
    if (is2D) {
      return terrainMode.startsWith('2d') ? terrainMode : '2d-xz';
    }
    return terrainMode.startsWith('1d') ? terrainMode : '1d-zx';
  }

  update(state, cameraBoundsOverride = null) {
    const stateGridW = Number(state?.gridWidth ?? state?.map?.width ?? state?.world?.gridWidth ?? this.config?.world_config?.grid_width ?? 120);
    const stateGridH = Number(state?.gridHeight ?? state?.map?.height ?? state?.world?.gridHeight ?? this.config?.world_config?.grid_height ?? 120);
    if (stateGridW > 0 && stateGridH > 0 && (stateGridW !== this.gridW || stateGridH !== this.gridH)) {
      this._initOffscreenBuffer(stateGridW, stateGridH);
      this._gridOrderCache = null;
      this._frameCounter = 0;
    }

    const ctx = this.ctx;
    const W = this.gridW;
    const H = this.gridH;
    const cw = this.canvasW;
    const ch = this.canvasH;

    const rawTerrain =
      state?.terrain ??
      state?.map?.terrain ??
      state?.world?.terrain ??
      state?.grid?.terrain ??
      null;
    const terrain = rawTerrain || this._fallbackTerrain;
    const tMode = rawTerrain ? this._detectTerrainIndexing(rawTerrain) : '1d-zx';

    const fog =
      state?.fog ??
      state?.fogOfWar ??
      state?.fogGrid ??
      state?.vision?.fog ??
      state?.map?.fog ??
      null;
    const fMode = this._detectFogIndexing(fog, tMode);

    if (this._frameCounter % 3 === 0) {
      const buf = this.pixelBuf;
      const visLut = this.visibleLut;
      const expLut = this.exploredLut;
      const unexp = this.unexploredAbgr;
      const spawnX = this.config?.world_config?.command_center_spawn?.x ?? (W * 0.5);
      const spawnZ = this.config?.world_config?.command_center_spawn?.z ?? (H * 0.5);

      for (let z = 0; z < H; z++) {
        const rowOffset = z * W;
        for (let x = 0; x < W; x++) {
          let fogTier = 0;
          if (fog) {
            fogTier = this._sampleGrid(fog, x, z, fMode);
          } else {
            const d = Math.hypot(x - spawnX, z - spawnZ);
            fogTier = d <= 15 ? 2 : (d <= 24 ? 1 : 0);
          }

          if (fogTier <= 0) {
            buf[rowOffset + x] = unexp;
            continue;
          }

          let tCode = this._sampleGrid(terrain, x, z, tMode);
          if (tCode < 0 || tCode >= visLut.length) tCode = 0;

          if ((tCode === 7 || tCode === 9) && x > 0 && z > 0) {
            const topNeighbor = this._sampleGrid(terrain, x, z - 1, tMode);
            const leftNeighbor = this._sampleGrid(terrain, x - 1, z, tMode);
            if (topNeighbor !== tCode || leftNeighbor !== tCode) {
              buf[rowOffset + x] = fogTier >= 2 ? this.highGroundRidgeVisible : this.highGroundRidgeExplored;
              continue;
            }
          }

          buf[rowOffset + x] = fogTier >= 2 ? visLut[tCode] : expLut[tCode];
        }
      }
      this.offCtx.putImageData(this.imgData, 0, 0);
    }
    this._frameCounter++;

    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(this.offCanvas, 0, 0, cw, ch);

    const sx = cw / W;
    const sz = ch / H;

    // 1. Render Buildings
    const buildings = getBuildingsArray(state);
    for (let i = 0; i < buildings.length; i++) {
      const b = buildings[i];
      if (!b) continue;
      if (typeof b.hp === 'number' && b.hp <= 0 && b.state !== 'INFECTED_RUIN' && !b.isInfected) continue;

      const bType = b.type ?? b.typeId ?? b.buildingType ?? b.id;
      const bDef = this.config?.buildings?.[bType];
      const fpW = b.w ?? bDef?.footprint?.[0] ?? 2;
      const fpH = b.h ?? bDef?.footprint?.[1] ?? 2;

      const bx = Number(b.cx ?? (b.x !== undefined ? Number(b.x) + fpW * 0.5 : (b.wx ?? b.tileX ?? b.pos?.x)));
      const bz = Number(b.cz ?? (b.z !== undefined ? Number(b.z) + fpH * 0.5 : (b.wz ?? b.tileZ ?? b.pos?.z)));
      if (!Number.isFinite(bx) || !Number.isFinite(bz)) continue;

      const tx = Math.max(0, Math.min(W - 1, Math.floor(bx)));
      const tz = Math.max(0, Math.min(H - 1, Math.floor(bz)));
      if (fog && this._sampleGrid(fog, tx, tz, fMode) <= 0) continue;

      const px = bx * sx;
      const pz = bz * sz;
      const pw = Math.max(2.5, fpW * sx);
      const ph = Math.max(2.5, fpH * sz);

      const st = String(b.state ?? '').toUpperCase();
      if (st === 'INFECTED_RUIN' || b.isInfected || b.infected) {
        ctx.fillStyle = '#DC2626';
      } else if (bType === 'command_center') {
        ctx.fillStyle = '#FACC15';
      } else if (b.isPowered === false) {
        ctx.fillStyle = '#F59E0B';
      } else if (bType === 'wall_wood' || bType === 'wall_stone') {
        ctx.fillStyle = '#CBD5E1';
      } else {
        ctx.fillStyle = '#4ADE80';
      }

      ctx.fillRect(px - pw * 0.5, pz - ph * 0.5, pw, ph);
      if (bType === 'command_center') {
        ctx.strokeStyle = '#FEF08A';
        ctx.lineWidth = 1;
        ctx.strokeRect(px - pw * 0.5 - 0.5, pz - ph * 0.5 - 0.5, pw + 1, ph + 1);
      }
    }

    // 2. Render Visible Japanese Invaders (STRICTLY where fog === 2!)
    this._drawInfectedDots(ctx, state, fog, fMode, sx, sz);

    // 3. Render Joseon Friendly Soldiers
    this._drawFriendlyDots(ctx, state, sx, sz);

    // 4. Render White Rotated Isometric Camera Frustum Box (V-06)
    this._drawCameraFrustum(ctx, state, sx, sz, cameraBoundsOverride);

    // 5. Render Pulsing 22x22px Crimson Invasion Marker on Active Wave Edges (V-07)
    this._drawWaveEdgeSkulls(ctx, state, sx, sz);
  }

  _drawFriendlyDots(ctx, state, sx, sz) {
    const raw =
      state?.friendlyUnits ??
      state?.allies ??
      state?.units?.friendly ??
      (Array.isArray(state?.units)
        ? state.units.filter((u) => u && !u.isInfected && u.team !== 'infected' && u.faction !== 'infected')
        : null);

    if (!raw) return;
    ctx.fillStyle = '#38BDF8';

    if (Array.isArray(raw)) {
      for (let i = 0; i < raw.length; i++) {
        const u = raw[i];
        if (!u || (typeof u.hp === 'number' && u.hp <= 0) || u.dead) continue;
        const ux = Number(u.x ?? u.wx ?? u.pos?.x);
        const uz = Number(u.z ?? u.wz ?? u.pos?.z);
        if (!Number.isFinite(ux) || !Number.isFinite(uz)) continue;
        ctx.fillRect(ux * sx - 1.3, uz * sz - 1.3, 2.6, 2.6);
      }
    } else if (typeof raw.count === 'number' && raw.x && raw.z) {
      const n = raw.count;
      for (let i = 0; i < n; i++) {
        if (raw.hp && raw.hp[i] <= 0) continue;
        if (raw.active && !raw.active[i]) continue;
        ctx.fillRect(raw.x[i] * sx - 1.3, raw.z[i] * sz - 1.3, 2.6, 2.6);
      }
    }
  }

  _drawInfectedDots(ctx, state, fog, fMode, sx, sz) {
    const raw =
      state?.infectedUnits ??
      state?.infected ??
      state?.enemies ??
      state?.units?.infected ??
      (Array.isArray(state?.units)
        ? state.units.filter((u) => u && (u.isInfected || u.team === 'infected' || u.faction === 'infected'))
        : null);

    if (!raw) return;
    const W = this.gridW;
    const H = this.gridH;
    ctx.fillStyle = '#EF4444';

    if (Array.isArray(raw)) {
      for (let i = 0; i < raw.length; i++) {
        const u = raw[i];
        if (!u || (typeof u.hp === 'number' && u.hp <= 0) || u.dead || u.active === false) continue;
        const ux = Number(u.x ?? u.wx ?? u.pos?.x);
        const uz = Number(u.z ?? u.wz ?? u.pos?.z);
        if (!Number.isFinite(ux) || !Number.isFinite(uz)) continue;
        const tx = Math.floor(ux);
        const tz = Math.floor(uz);
        if (tx < 0 || tx >= W || tz < 0 || tz >= H) continue;
        if (fog && this._sampleGrid(fog, tx, tz, fMode) < 2) continue;
        ctx.fillRect(ux * sx - 1.0, uz * sz - 1.0, 2.1, 2.1);
      }
    } else if (typeof raw.count === 'number' && raw.x && raw.z) {
      const count = raw.count;
      const xs = raw.x;
      const zs = raw.z;
      const hps = raw.hp;
      const actives = raw.active || raw.alive;
      for (let i = 0; i < count; i++) {
        if (actives && !actives[i]) continue;
        if (hps && hps[i] <= 0) continue;
        const ux = xs[i];
        const uz = zs[i];
        const tx = ux | 0;
        const tz = uz | 0;
        if (tx < 0 || tx >= W || tz < 0 || tz >= H) continue;
        if (fog && this._sampleGrid(fog, tx, tz, fMode) < 2) continue;
        ctx.fillRect(ux * sx - 1.0, uz * sz - 1.0, 2.0, 2.0);
      }
    }
  }

  _drawCameraFrustum(ctx, state, sx, sz, cameraBoundsOverride = null) {
    const cb = cameraBoundsOverride ?? state?.cameraBounds ?? state?.camera?.bounds ?? null;
    let corners = null;

    if (Array.isArray(cb) && cb.length >= 4) {
      corners = cb.map((pt) => (Array.isArray(pt) ? { x: pt[0], z: pt[1] } : { x: pt.x, z: pt.z }));
    } else if (cb && Array.isArray(cb.corners) && cb.corners.length >= 4) {
      corners = cb.corners.map((pt) => (Array.isArray(pt) ? { x: pt[0], z: pt[1] } : { x: pt.x, z: pt.z }));
    } else {
      let cx = this.config?.world_config?.command_center_spawn?.x ?? (this.gridW * 0.5);
      let cz = this.config?.world_config?.command_center_spawn?.z ?? (this.gridH * 0.5);
      let zoom = 1.0;

      if (cb && typeof cb === 'object') {
        if (typeof cb.centerX === 'number' && typeof cb.centerZ === 'number') {
          cx = cb.centerX;
          cz = cb.centerZ;
        } else if (typeof cb.x === 'number' && typeof cb.z === 'number' && cb.minX === undefined) {
          cx = cb.x;
          cz = cb.z;
        } else if (typeof cb.minX === 'number' && typeof cb.maxX === 'number') {
          cx = (cb.minX + cb.maxX) * 0.5;
          cz = (cb.minZ + cb.maxZ) * 0.5;
        }
        if (typeof cb.zoom === 'number' && cb.zoom > 0) zoom = cb.zoom;
      } else if (state?.camera) {
        cx = state.camera.targetX ?? state.camera.x ?? cx;
        cz = state.camera.targetZ ?? state.camera.z ?? cz;
        if (typeof state.camera.zoom === 'number' && state.camera.zoom > 0) zoom = state.camera.zoom;
      }

      const vp = this.config?.window?.three_viewport || { width: 1920, height: 860 };
      const aspect = (vp.width || 1920) / (vp.height || 860);
      const baseFrustum = this.config?.three_scene_config?.camera?.frustum_size || 34.0;
      const offset = this.config?.three_scene_config?.camera?.offset || [35.0, 42.0, 35.0];

      const frustumH = baseFrustum / zoom;
      const frustumW = frustumH * aspect;

      const ox = offset[0] || 35;
      const oy = offset[1] || 42;
      const oz = offset[2] || 35;
      const horizLen = Math.hypot(ox, oz) || 49.497;
      const rayLen = Math.hypot(ox, oy, oz) || 64.915;

      const fx = -ox / horizLen;
      const fz = -oz / horizLen;
      const rx = oz / horizLen;
      const rz = -ox / horizLen;

      const halfRight = frustumW * 0.5;
      const halfForward = (frustumH * 0.5) * (rayLen / oy);

      corners = [
        { x: cx - rx * halfRight + fx * halfForward, z: cz - rz * halfRight + fz * halfForward },
        { x: cx + rx * halfRight + fx * halfForward, z: cz + rz * halfRight + fz * halfForward },
        { x: cx + rx * halfRight - fx * halfForward, z: cz + rz * halfRight - fz * halfForward },
        { x: cx - rx * halfRight - fx * halfForward, z: cz - rz * halfRight - fz * halfForward }
      ];
    }

    if (!corners || corners.length < 4) return;

    ctx.save();
    ctx.beginPath();
    ctx.moveTo(corners[0].x * sx, corners[0].z * sz);
    for (let i = 1; i < corners.length; i++) {
      ctx.lineTo(corners[i].x * sx, corners[i].z * sz);
    }
    ctx.closePath();

    ctx.strokeStyle = 'rgba(0, 0, 0, 0.72)';
    ctx.lineWidth = 3.0;
    ctx.stroke();

    ctx.strokeStyle = 'rgba(255, 255, 255, 0.94)';
    ctx.lineWidth = 1.5;
    ctx.stroke();
    ctx.restore();
  }

  /**
   * Draw pulsing 22x22px crimson Japanese invasion war-crest / skull badge on active wave edges (V-07).
   */
  _drawWaveEdgeSkulls(ctx, state, sx, sz) {
    const warning =
      state?.activeWarning ??
      state?.waveState?.activeWarning ??
      state?.waveWarning ??
      state?.waves?.activeWarning ??
      null;

    const activeEdgesRaw =
      warning?.edges ??
      (warning?.edge ? [warning.edge] : null) ??
      (warning?.direction ? [warning.direction] : null) ??
      state?.waveState?.activeEdges ??
      null;

    if (!activeEdgesRaw || !activeEdgesRaw.length) return;

    const spawnEdgesCfg =
      state?.config?.terrain_generation?.wave_spawn_edges ||
      this.config?.terrain_generation?.wave_spawn_edges || {
        NORTH: { x: this.gridW * 0.5, z: 2 },
        EAST: { x: this.gridW - 3, z: this.gridH * 0.5 },
        SOUTH: { x: this.gridW * 0.5, z: this.gridH - 3 },
        WEST: { x: 2, z: this.gridH * 0.5 }
      };

    const pulse = 0.5 + 0.5 * Math.sin(performance.now() * 0.008);
    const radius = 11; // 22x22px badge diameter

    for (const rawDir of activeEdgesRaw) {
      const dir = String(rawDir || '').toUpperCase();
      const edgeCoord = spawnEdgesCfg[dir];
      if (!edgeCoord) continue;

      const cx = Math.max(13, Math.min(this.canvasW - 13, edgeCoord.x * sx));
      const cz = Math.max(13, Math.min(this.canvasH - 13, edgeCoord.z * sz));

      ctx.save();

      // Pulsing outer crimson beacon warning halo
      ctx.beginPath();
      ctx.arc(cx, cz, radius + 2 + pulse * 3.5, 0, Math.PI * 2);
      ctx.strokeStyle = `rgba(239, 68, 68, ${(0.76 - pulse * 0.42).toFixed(2)})`;
      ctx.lineWidth = 2;
      ctx.stroke();

      // 22x22px Crimson circle with hammered brass-gold rim
      ctx.beginPath();
      ctx.arc(cx, cz, radius, 0, Math.PI * 2);
      ctx.fillStyle = '#B91C1C';
      ctx.fill();
      ctx.lineWidth = 1.7;
      ctx.strokeStyle = '#FDE047';
      ctx.stroke();

      // Golden Kabuto crescent horns above war-mask skull
      ctx.strokeStyle = '#FDE047';
      ctx.lineWidth = 1.4;
      ctx.beginPath();
      ctx.moveTo(cx - 5.5, cz - 5.5);
      ctx.lineTo(cx, cz - 2.8);
      ctx.lineTo(cx + 5.5, cz - 5.5);
      ctx.stroke();

      // Crisp ivory skull / Oni war-mask silhouette centered at (cx, cz)
      ctx.fillStyle = '#FFFBEB';
      ctx.beginPath();
      ctx.arc(cx, cz - 0.8, 4.7, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillRect(cx - 2.8, cz + 2.0, 5.6, 3.2);

      // Dark eye sockets & nose
      ctx.fillStyle = '#450A0A';
      ctx.beginPath();
      ctx.arc(cx - 1.8, cz - 0.9, 1.2, 0, Math.PI * 2);
      ctx.arc(cx + 1.8, cz - 0.9, 1.2, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillRect(cx - 1.4, cz + 3.2, 0.8, 1.8);
      ctx.fillRect(cx + 0.6, cz + 3.2, 0.8, 1.8);

      ctx.restore();
    }
  }

  destroy() {
    this.canvas.removeEventListener('pointerdown', this._onPointerDown);
    this.canvas.removeEventListener('pointermove', this._onPointerMove);
    this.canvas.removeEventListener('pointerup', this._onPointerUp);
    this.canvas.removeEventListener('pointercancel', this._onPointerUp);
    if (this.panelEl.parentNode) {
      this.panelEl.parentNode.removeChild(this.panelEl);
    }
  }
}
