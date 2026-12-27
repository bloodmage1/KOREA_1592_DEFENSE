// src/render3d/decals.js
// Elevation-Tracking Energy Grid Overlay & Snapped 3D GLB Build Ghost Manager (V-04).
// Zero Z-Fighting & Full High-Ground / Ramp Coverage:
//   - Energy Grid sits at Y = cornerElevation + 0.09m across GROUND (0.0m),
//     HIGH_GROUND (+2.5m -> Y = 2.59m), and RAMP / apron slopes, with cliff-step
//     connectors, crisp 1m x 1m cyan tile grid lines, outer perimeter highlight,
//     depthWrite: false, and polygonOffset (-3, -3).
//   - Build Preview renders the actual .glb mesh in translucent #22C55E (valid) /
//     #EF4444 (invalid) plus a snapped 1.0m tile footprint grid & border at exact elevation.

import * as THREE from 'three';

function createEnergyCellTexture() {
  const size = 64;
  const data = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const borderDist = Math.min(x, y, size - 1 - x, size - 1 - y);
      let alpha = 185;
      let r = 42;
      let g = 188;
      let b = 250;
      if (borderDist <= 3) {
        alpha = 255;
        r = 125;
        g = 225;
        b = 255;
      } else if (borderDist <= 6) {
        alpha = 215;
        r = 72;
        g = 204;
        b = 252;
      }
      const idx = (y * size + x) * 4;
      data[idx] = r;
      data[idx + 1] = g;
      data[idx + 2] = b;
      data[idx + 3] = alpha;
    }
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.wrapS = THREE.ClampToEdgeWrapping;
  tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.minFilter = THREE.LinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

export class GridDecalManager {
  /**
   * @param {THREE.Scene} scene
   * @param {import('./glbLoader.js').GLBAssetLibrary} assetLibrary
   * @param {object} layout Parsed layout.json
   * @param {(tx: number, tz: number, cornerDx: number, cornerDz: number) => number} getTileCornerElevation
   * @param {(tx: number, tz: number) => number} getTerrainCode
   */
  constructor(scene, assetLibrary, layout, getTileCornerElevation, getTerrainCode) {
    this.scene = scene;
    this.assetLibrary = assetLibrary;
    this.layout = layout;
    this.getTileCornerElevation = getTileCornerElevation;
    this.getTerrainCode = getTerrainCode;

    const uiTheme = layout?.ui_theme || {};
    this.energyHex = uiTheme.energy_decal_color || '#38BDF8';
    const rawOpacity =
      typeof uiTheme.energy_decal_opacity === 'number' ? uiTheme.energy_decal_opacity : 0.24;
    // Keep strictly within V-04's [0.15 - 0.35] opacity budget (0.26 makes cyan clearly visible on bright sandstone plateaus)
    this.energyOpacity = Math.max(0.24, Math.min(0.3, rawOpacity + 0.04));
    this.validHex = uiTheme.valid_placement_hex || '#22C55E';
    this.invalidHex = uiTheme.invalid_placement_hex || '#EF4444';

    this.gridWidth = layout?.world_config?.grid_width || 120;
    this.gridHeight = layout?.world_config?.grid_height || 120;

    // 1. Elevation-tracking Energy Grid fill mesh + internal 1m tile lines + perimeter border
    this.energyCellTex = createEnergyCellTexture();
    this.energyMaterial = new THREE.MeshBasicMaterial({
      color: new THREE.Color(this.energyHex),
      map: this.energyCellTex,
      transparent: true,
      opacity: this.energyOpacity,
      depthWrite: false,
      depthTest: true,
      side: THREE.DoubleSide,
      polygonOffset: true,
      polygonOffsetFactor: -3,
      polygonOffsetUnits: -3,
    });

    this.energyMesh = new THREE.Mesh(new THREE.BufferGeometry(), this.energyMaterial);
    this.energyMesh.name = 'energy_grid_decal';
    this.energyMesh.renderOrder = 12;
    this.energyMesh.frustumCulled = false;
    this.energyMesh.visible = false;
    this.scene.add(this.energyMesh);

    this.energyInnerLineMaterial = new THREE.LineBasicMaterial({
      color: new THREE.Color('#0284C7'),
      transparent: true,
      opacity: 0.48,
      depthWrite: false,
      depthTest: true,
    });
    this.energyInnerLines = new THREE.LineSegments(
      new THREE.BufferGeometry(),
      this.energyInnerLineMaterial
    );
    this.energyInnerLines.name = 'energy_grid_cell_lines';
    this.energyInnerLines.renderOrder = 13;
    this.energyInnerLines.frustumCulled = false;
    this.energyInnerLines.visible = false;
    this.scene.add(this.energyInnerLines);

    this.energyBorderMaterial = new THREE.LineBasicMaterial({
      color: new THREE.Color('#7DD3FC'),
      transparent: true,
      opacity: 0.88,
      depthWrite: false,
      depthTest: true,
    });
    this.energyBorderLines = new THREE.LineSegments(
      new THREE.BufferGeometry(),
      this.energyBorderMaterial
    );
    this.energyBorderLines.name = 'energy_grid_perimeter';
    this.energyBorderLines.renderOrder = 14;
    this.energyBorderLines.frustumCulled = false;
    this.energyBorderLines.visible = false;
    this.scene.add(this.energyBorderLines);

    this.energyGridVisible = false;
    this._lastPowerSignature = '';
    this._poweredMask = new Uint8Array(this.gridWidth * this.gridHeight);

    // 2. 3D Build Ghost + Snapped Footprint Tile Grid
    this.ghostGroup = new THREE.Group();
    this.ghostGroup.name = 'build_preview_ghost_group';
    this.ghostGroup.visible = false;
    this.scene.add(this.ghostGroup);

    this.ghostMeshMaterial = new THREE.MeshStandardMaterial({
      color: new THREE.Color(this.validHex),
      emissive: new THREE.Color(this.validHex),
      emissiveIntensity: 0.45,
      roughness: 0.45,
      metalness: 0.15,
      transparent: true,
      opacity: 0.58,
      depthWrite: false,
      side: THREE.DoubleSide,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -2,
    });

    this.footprintFillMaterial = new THREE.MeshBasicMaterial({
      color: new THREE.Color(this.validHex),
      map: this.energyCellTex,
      transparent: true,
      opacity: 0.4,
      depthWrite: false,
      side: THREE.DoubleSide,
      polygonOffset: true,
      polygonOffsetFactor: -4,
      polygonOffsetUnits: -4,
    });

    this.footprintBorderMaterial = new THREE.LineBasicMaterial({
      color: new THREE.Color(this.validHex),
      transparent: true,
      opacity: 0.96,
      depthWrite: false,
    });

    this.ghostModelMesh = null;
    this.ghostModelType = null;
    this.footprintMesh = new THREE.Mesh(new THREE.BufferGeometry(), this.footprintFillMaterial);
    this.footprintMesh.renderOrder = 18;
    this.footprintBorder = new THREE.LineSegments(
      new THREE.BufferGeometry(),
      this.footprintBorderMaterial
    );
    this.footprintBorder.renderOrder = 19;
    this.ghostGroup.add(this.footprintMesh);
    this.ghostGroup.add(this.footprintBorder);

    this._manualPreview = null;
    this._currentFootprintKey = '';
  }

  invalidateCache() {
    this._lastPowerSignature = '';
    this._currentFootprintKey = '';
  }

  /**
   * Explicitly toggles Energy Grid visibility.
   */
  setEnergyGridVisible(visible) {
    this.energyGridVisible = Boolean(visible);
    this.energyMesh.visible = this.energyGridVisible;
    this.energyInnerLines.visible = this.energyGridVisible;
    this.energyBorderLines.visible = this.energyGridVisible;
    if (this.energyGridVisible) {
      this._lastPowerSignature = '';
    }
  }

  /**
   * Positions the 3D .glb build preview ghost snapped strictly to integer tile (tx, tz).
   */
  setBuildPreview(typeId, tx, tz, valid = true, extra = null) {
    if (!typeId || !Number.isFinite(tx) || !Number.isFinite(tz)) {
      this.clearBuildPreview();
      return;
    }
    this._manualPreview = {
      typeId,
      tx: Math.floor(tx),
      tz: Math.floor(tz),
      valid: Boolean(valid),
      w: extra?.w || null,
      h: extra?.h || null,
      slopeDir: extra?.slopeDir || null,
    };
    this._applyBuildPreview(this._manualPreview);
  }

  clearBuildPreview() {
    this._manualPreview = null;
    this.ghostGroup.visible = false;
  }

  _buildTerraformGhostGeometry(typeId, fw, fh, slopeDir) {
    const highY = this.layout?.three_scene_config?.elevations?.HIGH_GROUND ?? 2.5;
    if (typeId === 'raise_dondae') {
      const geom = new THREE.BoxGeometry(fw - 0.06, highY, fh - 0.06);
      geom.translate(0, highY * 0.5, 0);
      return geom;
    }
    // 2x2 sloped ramp wedge rising from 0.0m -> +2.5m along slopeDir
    const hw = (fw - 0.08) * 0.5;
    const hh = (fh - 0.08) * 0.5;
    let y00 = 0;
    let y10 = 0;
    let y11 = 0;
    let y01 = 0;
    if (slopeDir === '+X') {
      y10 = highY;
      y11 = highY;
    } else if (slopeDir === '-X') {
      y00 = highY;
      y01 = highY;
    } else if (slopeDir === '+Z') {
      y01 = highY;
      y11 = highY;
    } else {
      // '-Z'
      y00 = highY;
      y10 = highY;
    }

    const pos = [];
    const pushQuad = (ax, ay, az, bx, by, bz, cx, cy, cz, dx, dy, dz) => {
      pos.push(ax, ay, az, bx, by, bz, cx, cy, cz);
      pos.push(ax, ay, az, cx, cy, cz, dx, dy, dz);
    };
    // Sloped top deck
    pushQuad(-hw, y00, -hh, -hw, y01, hh, hw, y11, hh, hw, y10, -hh);
    // Bottom base
    pushQuad(-hw, 0, -hh, hw, 0, -hh, hw, 0, hh, -hw, 0, hh);
    // 4 Side faces
    pushQuad(-hw, 0, -hh, -hw, 0, hh, -hw, y01, hh, -hw, y00, -hh);
    pushQuad(hw, 0, hh, hw, 0, -hh, hw, y10, -hh, hw, y11, hh);
    pushQuad(hw, 0, -hh, -hw, 0, -hh, -hw, y00, -hh, hw, y10, -hh);
    pushQuad(-hw, 0, hh, hw, 0, hh, hw, y11, hh, -hw, y01, hh);

    const geom = new THREE.BufferGeometry();
    geom.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    geom.computeVertexNormals();
    return geom;
  }

  _applyBuildPreview(preview) {
    const isDondae = preview.typeId === 'raise_dondae';
    const isRamp = preview.typeId === 'build_ramp';
    const isTerraform = isDondae || isRamp;
    const bSpec = isTerraform ? null : this.layout?.buildings?.[preview.typeId];
    if (!isTerraform && !bSpec) {
      this.ghostGroup.visible = false;
      return;
    }

    const fw = isDondae
      ? Math.max(1, Math.min(12, Math.floor(preview.w || 2)))
      : isRamp
        ? 2
        : (bSpec.footprint?.[0] || 2);
    const fh = isDondae
      ? Math.max(1, Math.min(12, Math.floor(preview.h || 2)))
      : isRamp
        ? 2
        : (bSpec.footprint?.[1] || 2);
    const slopeDir = preview.slopeDir || '-Z';
    const snapTx = Math.max(0, Math.min(this.gridWidth - fw, Math.floor(preview.tx)));
    const snapTz = Math.max(0, Math.min(this.gridHeight - fh, Math.floor(preview.tz)));

    const ghostSig = isTerraform
      ? `${preview.typeId}:${fw}x${fh}:${slopeDir}`
      : preview.typeId;

    if (this.ghostModelType !== ghostSig) {
      if (this.ghostModelMesh) {
        this.ghostGroup.remove(this.ghostModelMesh);
        if (this._ghostOwnedGeom) {
          this.ghostModelMesh.geometry.dispose();
          this._ghostOwnedGeom = false;
        }
        this.ghostModelMesh = null;
      }
      if (isTerraform) {
        const tfGeom = this._buildTerraformGhostGeometry(preview.typeId, fw, fh, slopeDir);
        this.ghostModelMesh = new THREE.Mesh(tfGeom, this.ghostMeshMaterial);
        this.ghostModelMesh.castShadow = false;
        this.ghostModelMesh.receiveShadow = false;
        this.ghostModelMesh.renderOrder = 20;
        this.ghostGroup.add(this.ghostModelMesh);
        this._ghostOwnedGeom = true;
        this.ghostModelType = ghostSig;
      } else {
        const glbName = bSpec.glb || `${preview.typeId}.glb`;
        const rec = this.assetLibrary.get(glbName);
        if (rec) {
          this.ghostModelMesh = new THREE.Mesh(rec.geometry, this.ghostMeshMaterial);
          this.ghostModelMesh.castShadow = false;
          this.ghostModelMesh.receiveShadow = false;
          this.ghostModelMesh.renderOrder = 20;
          this.ghostGroup.add(this.ghostModelMesh);
          this._ghostOwnedGeom = false;
          this.ghostModelType = ghostSig;
        }
      }
    }

    const hex = preview.valid ? this.validHex : this.invalidHex;
    this.ghostMeshMaterial.color.set(hex);
    this.ghostMeshMaterial.emissive.set(hex);
    this.footprintFillMaterial.color.set(hex);
    this.footprintBorderMaterial.color.set(hex);

    let sumElev = 0;
    let maxElev = -Infinity;
    for (let dz = 0; dz < fh; dz++) {
      for (let dx = 0; dx < fw; dx++) {
        const c00 = this.getTileCornerElevation(snapTx + dx, snapTz + dz, 0, 0);
        const c11 = this.getTileCornerElevation(snapTx + dx, snapTz + dz, 1, 1);
        const avg = (c00 + c11) * 0.5;
        sumElev += avg;
        if (avg > maxElev) maxElev = avg;
      }
    }
    const baseElev = Number.isFinite(maxElev) ? sumElev / (fw * fh) : 0;

    if (this.ghostModelMesh) {
      this.ghostModelMesh.position.set(snapTx + fw * 0.5, baseElev + 0.02, snapTz + fh * 0.5);
    }

    const fpKey = `${snapTx},${snapTz},${fw},${fh},${baseElev.toFixed(2)}`;
    if (this._currentFootprintKey !== fpKey) {
      this._currentFootprintKey = fpKey;
      this._rebuildFootprintGeometry(snapTx, snapTz, fw, fh);
    }

    this.ghostGroup.visible = true;
  }

  _rebuildFootprintGeometry(snapTx, snapTz, fw, fh) {
    const quadCount = fw * fh;
    const positions = new Float32Array(quadCount * 6 * 3);
    const uvs = new Float32Array(quadCount * 6 * 2);
    const lineVerts = [];
    const yLift = 0.11;

    let pIdx = 0;
    let uIdx = 0;

    for (let dz = 0; dz < fh; dz++) {
      for (let dx = 0; dx < fw; dx++) {
        const tx = snapTx + dx;
        const tz = snapTz + dz;
        const y00 = this.getTileCornerElevation(tx, tz, 0, 0) + yLift;
        const y10 = this.getTileCornerElevation(tx, tz, 1, 0) + yLift;
        const y11 = this.getTileCornerElevation(tx, tz, 1, 1) + yLift;
        const y01 = this.getTileCornerElevation(tx, tz, 0, 1) + yLift;

        positions[pIdx++] = tx;
        positions[pIdx++] = y00;
        positions[pIdx++] = tz;
        positions[pIdx++] = tx;
        positions[pIdx++] = y01;
        positions[pIdx++] = tz + 1;
        positions[pIdx++] = tx + 1;
        positions[pIdx++] = y11;
        positions[pIdx++] = tz + 1;

        positions[pIdx++] = tx;
        positions[pIdx++] = y00;
        positions[pIdx++] = tz;
        positions[pIdx++] = tx + 1;
        positions[pIdx++] = y11;
        positions[pIdx++] = tz + 1;
        positions[pIdx++] = tx + 1;
        positions[pIdx++] = y10;
        positions[pIdx++] = tz;

        uvs[uIdx++] = 0;
        uvs[uIdx++] = 0;
        uvs[uIdx++] = 0;
        uvs[uIdx++] = 1;
        uvs[uIdx++] = 1;
        uvs[uIdx++] = 1;
        uvs[uIdx++] = 0;
        uvs[uIdx++] = 0;
        uvs[uIdx++] = 1;
        uvs[uIdx++] = 1;
        uvs[uIdx++] = 1;
        uvs[uIdx++] = 0;

        const bLift = 0.015;
        lineVerts.push(tx, y00 + bLift, tz, tx + 1, y10 + bLift, tz);
        lineVerts.push(tx + 1, y10 + bLift, tz, tx + 1, y11 + bLift, tz + 1);
        lineVerts.push(tx + 1, y11 + bLift, tz + 1, tx, y01 + bLift, tz + 1);
        lineVerts.push(tx, y01 + bLift, tz + 1, tx, y00 + bLift, tz);
      }
    }

    const fillGeom = new THREE.BufferGeometry();
    fillGeom.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    fillGeom.setAttribute('uv', new THREE.BufferAttribute(uvs, 2));
    this.footprintMesh.geometry.dispose();
    this.footprintMesh.geometry = fillGeom;

    const borderGeom = new THREE.BufferGeometry();
    borderGeom.setAttribute('position', new THREE.Float32BufferAttribute(lineVerts, 3));
    this.footprintBorder.geometry.dispose();
    this.footprintBorder.geometry = borderGeom;
  }

  /**
   * Synchronizes Energy Grid visibility & elevation-tracking mesh + build ghost from state.
   */
  update(state, gridLayout = 'zx_1d', resolveBuildingCoords = null) {
    if (!state) return;

    const statePreview =
      state.buildPreview ||
      state.ghostPreview ||
      state.placementPreview ||
      state.ui?.buildPreview ||
      null;

    if (statePreview && (statePreview.type || statePreview.typeId || statePreview.buildingId)) {
      const pType = statePreview.typeId || statePreview.type || statePreview.buildingId;
      const pTx = statePreview.tx ?? statePreview.tileX ?? statePreview.x;
      const pTz = statePreview.tz ?? statePreview.tileZ ?? statePreview.z;
      const pValid = statePreview.valid !== false && statePreview.canPlace !== false;
      this._applyBuildPreview({
        typeId: pType,
        tx: pTx,
        tz: pTz,
        valid: pValid,
        w: statePreview.w || null,
        h: statePreview.h || null,
        slopeDir: statePreview.slopeDir || null,
      });
    } else if (this._manualPreview) {
      this._applyBuildPreview(this._manualPreview);
    } else {
      this.ghostGroup.visible = false;
    }

    const stateWantsEnergy =
      Boolean(state.showEnergyGrid) ||
      Boolean(state.energyGridVisible) ||
      Boolean(state.ui?.showEnergyGrid) ||
      Boolean(state.ui?.selectedBuildType) ||
      Boolean(state.selectedBuildType) ||
      Boolean(this.ghostGroup.visible);

    const shouldShowEnergy = this.energyGridVisible || stateWantsEnergy;
    this.energyMesh.visible = shouldShowEnergy;
    this.energyInnerLines.visible = shouldShowEnergy;
    this.energyBorderLines.visible = shouldShowEnergy;

    if (!shouldShowEnergy) return;

    this._syncEnergyGridGeometry(state, gridLayout, resolveBuildingCoords);
  }

  _syncEnergyGridGeometry(state, gridLayout, resolveBuildingCoords) {
    const w = this.gridWidth;
    const h = this.gridHeight;
    const energySrc = state.energyGrid || state.powerGrid || null;
    const hasFn =
      typeof state.isTilePowered === 'function' || typeof state.isPoweredTile === 'function';

    const buildingsRaw = Array.isArray(state.buildings)
      ? state.buildings
      : state.buildings instanceof Map
        ? Array.from(state.buildings.values())
        : state.buildings && typeof state.buildings === 'object'
          ? Object.values(state.buildings)
          : [];

    const powerSources = [];
    const sigParts = [];
    for (const b of buildingsRaw) {
      if (!b || b.hp <= 0) continue;
      const bType = b.type || b.typeId || b.buildingId || b.kind;
      const bSpec = this.layout?.buildings?.[bType];
      const radius = b.energyRadius ?? bSpec?.energy_radius ?? 0;
      const isConstructing =
        b.state === 'QUEUED' ||
        b.state === 'CONSTRUCTING' ||
        b.state === 'INFECTED_RUIN' ||
        b.isInfected ||
        (typeof b.buildProgress === 'number' && b.buildProgress < 1 && !b.isComplete);
      if (radius > 0 && !isConstructing) {
        let cx;
        let cz;
        if (resolveBuildingCoords) {
          const coords = resolveBuildingCoords(b);
          cx = coords.cx;
          cz = coords.cz;
        } else {
          const [fw, fh] = bSpec?.footprint || [1, 1];
          cx = (b.tx ?? b.x ?? 0) + fw * 0.5;
          cz = (b.tz ?? b.z ?? 0) + fh * 0.5;
        }
        powerSources.push({ cx, cz, radius });
        sigParts.push(`${bType}:${cx.toFixed(1)},${cz.toFixed(1)}:${radius}`);
      }
    }

    let useEnergyArray = false;
    let energySum = 0;
    if (energySrc && !hasFn) {
      const is2D = Array.isArray(energySrc) && Array.isArray(energySrc[0]);
      if (is2D) {
        for (let a = 0; a < w; a += 2) {
          for (let b = 0; b < h; b += 2) {
            if (energySrc[a]?.[b]) energySum++;
          }
        }
      } else if (energySrc.length >= w * h) {
        for (let i = 0; i < w * h; i += 2) {
          if (energySrc[i]) energySum += energySrc[i] ? 1 : 0;
        }
      }
      useEnergyArray = energySum > 0;
    }

    const signature = `${sigParts.join('|')}#arr:${energySum}`;
    if (signature === this._lastPowerSignature) {
      return;
    }
    this._lastPowerSignature = signature;

    const mask = this._poweredMask;
    mask.fill(0);
    const is2D = Array.isArray(energySrc) && Array.isArray(energySrc[0]);

    for (let tz = 0; tz < h; tz++) {
      for (let tx = 0; tx < w; tx++) {
        const tCode = this.getTerrainCode(tx, tz);
        // Skip WATER(1) and impassable ROCK(2), INCLUDE GROUND(0), FOREST(3), VEINS(4,5), OIL(6), HIGH_GROUND(7), RAMP(8)
        if (tCode === 1 || tCode === 2) continue;

        let powered = false;
        if (hasFn) {
          powered = Boolean(
            state.isTilePowered ? state.isTilePowered(tx, tz) : state.isPoweredTile(tx, tz)
          );
        } else if (useEnergyArray) {
          if (is2D) {
            powered = Boolean(
              gridLayout === 'zx_2d' ? energySrc[tz]?.[tx] : energySrc[tx]?.[tz]
            );
          } else {
            powered = Boolean(
              gridLayout === 'xz_1d' ? energySrc[tx * h + tz] : energySrc[tz * w + tx]
            );
          }
        } else {
          const tileCx = tx + 0.5;
          const tileCz = tz + 0.5;
          for (let s = 0; s < powerSources.length; s++) {
            const src = powerSources[s];
            const cheb = Math.max(Math.abs(tileCx - src.cx), Math.abs(tileCz - src.cz));
            if (cheb <= src.radius + 1e-5) {
              powered = true;
              break;
            }
          }
        }

        if (powered) {
          mask[tz * w + tx] = 1;
        }
      }
    }

    const posVerts = [];
    const uvVerts = [];
    const innerLineVerts = [];
    const perimeterVerts = [];
    const yOffset = 0.09; // +0.09m above true 3D surface elevation -> ZERO Z-fighting!

    const pushFillQuad = (x0, y0, z0, x1, y1, z1, x2, y2, z2, x3, y3, z3) => {
      posVerts.push(
        x0, y0, z0,
        x1, y1, z1,
        x2, y2, z2,
        x0, y0, z0,
        x2, y2, z2,
        x3, y3, z3
      );
      uvVerts.push(0, 0, 0, 1, 1, 1, 0, 0, 1, 1, 1, 0);
    };

    for (let tz = 0; tz < h; tz++) {
      for (let tx = 0; tx < w; tx++) {
        if (!mask[tz * w + tx]) continue;

        const y00 = this.getTileCornerElevation(tx, tz, 0, 0) + yOffset;
        const y10 = this.getTileCornerElevation(tx, tz, 1, 0) + yOffset;
        const y11 = this.getTileCornerElevation(tx, tz, 1, 1) + yOffset;
        const y01 = this.getTileCornerElevation(tx, tz, 0, 1) + yOffset;

        // Top / ramp-sloped decal quad at exact tile elevation + 0.09m
        pushFillQuad(
          tx, y00, tz,
          tx, y01, tz + 1,
          tx + 1, y11, tz + 1,
          tx + 1, y10, tz
        );

        // Internal 1m x 1m cyan cell grid lines so grid cells pop clearly on bright sandstone HIGH_GROUND & RAMP
        const gLift = 0.012;
        innerLineVerts.push(
          tx, y00 + gLift, tz, tx + 1, y10 + gLift, tz,
          tx, y00 + gLift, tz, tx, y01 + gLift, tz + 1
        );
        if (tx === w - 1 || !mask[tz * w + (tx + 1)]) {
          innerLineVerts.push(tx + 1, y10 + gLift, tz, tx + 1, y11 + gLift, tz + 1);
        }
        if (tz === h - 1 || !mask[(tz + 1) * w + tx]) {
          innerLineVerts.push(tx, y01 + gLift, tz + 1, tx + 1, y11 + gLift, tz + 1);
        }

        // Cliff-step vertical connector quads & riser lines where powered HIGH_GROUND meets powered GROUND
        const pLift = 0.022;
        if (tx < w - 1 && mask[tz * w + (tx + 1)]) {
          const ny00 = this.getTileCornerElevation(tx + 1, tz, 0, 0) + yOffset;
          const ny01 = this.getTileCornerElevation(tx + 1, tz, 0, 1) + yOffset;
          if (Math.abs(y10 - ny00) > 0.35 || Math.abs(y11 - ny01) > 0.35) {
            pushFillQuad(
              tx + 1, y10, tz,
              tx + 1, y11, tz + 1,
              tx + 1, ny01, tz + 1,
              tx + 1, ny00, tz
            );
            perimeterVerts.push(
              tx + 1, y10 + pLift, tz, tx + 1, ny00 + pLift, tz,
              tx + 1, y11 + pLift, tz + 1, tx + 1, ny01 + pLift, tz + 1,
              tx + 1, Math.max(y10, ny00) + pLift, tz,
              tx + 1, Math.max(y11, ny01) + pLift, tz + 1
            );
          }
        }
        if (tz < h - 1 && mask[(tz + 1) * w + tx]) {
          const ny00 = this.getTileCornerElevation(tx, tz + 1, 0, 0) + yOffset;
          const ny10 = this.getTileCornerElevation(tx, tz + 1, 1, 0) + yOffset;
          if (Math.abs(y01 - ny00) > 0.35 || Math.abs(y11 - ny10) > 0.35) {
            pushFillQuad(
              tx, y01, tz + 1,
              tx + 1, y11, tz + 1,
              tx + 1, ny10, tz + 1,
              tx, ny00, tz + 1
            );
            perimeterVerts.push(
              tx, y01 + pLift, tz + 1, tx, ny00 + pLift, tz + 1,
              tx + 1, y11 + pLift, tz + 1, tx + 1, ny10 + pLift, tz + 1,
              tx, Math.max(y01, ny00) + pLift, tz + 1,
              tx + 1, Math.max(y11, ny10) + pLift, tz + 1
            );
          }
        }

        // Bright outer perimeter boundary lines
        if (tz === 0 || !mask[(tz - 1) * w + tx]) {
          perimeterVerts.push(tx, y00 + pLift, tz, tx + 1, y10 + pLift, tz);
        }
        if (tz === h - 1 || !mask[(tz + 1) * w + tx]) {
          perimeterVerts.push(tx, y01 + pLift, tz + 1, tx + 1, y11 + pLift, tz + 1);
        }
        if (tx === 0 || !mask[tz * w + (tx - 1)]) {
          perimeterVerts.push(tx, y00 + pLift, tz, tx, y01 + pLift, tz + 1);
        }
        if (tx === w - 1 || !mask[tz * w + (tx + 1)]) {
          perimeterVerts.push(tx + 1, y10 + pLift, tz, tx + 1, y11 + pLift, tz + 1);
        }
      }
    }

    const nextGeom = new THREE.BufferGeometry();
    nextGeom.setAttribute('position', new THREE.Float32BufferAttribute(posVerts, 3));
    nextGeom.setAttribute('uv', new THREE.Float32BufferAttribute(uvVerts, 2));
    this.energyMesh.geometry.dispose();
    this.energyMesh.geometry = nextGeom;

    const nextInnerGeom = new THREE.BufferGeometry();
    nextInnerGeom.setAttribute('position', new THREE.Float32BufferAttribute(innerLineVerts, 3));
    this.energyInnerLines.geometry.dispose();
    this.energyInnerLines.geometry = nextInnerGeom;

    const nextBorderGeom = new THREE.BufferGeometry();
    nextBorderGeom.setAttribute('position', new THREE.Float32BufferAttribute(perimeterVerts, 3));
    this.energyBorderLines.geometry.dispose();
    this.energyBorderLines.geometry = nextBorderGeom;
  }

  dispose() {
    this.scene.remove(this.energyMesh);
    this.scene.remove(this.energyInnerLines);
    this.scene.remove(this.energyBorderLines);
    this.scene.remove(this.ghostGroup);
    this.energyMesh.geometry.dispose();
    this.energyInnerLines.geometry.dispose();
    this.energyBorderLines.geometry.dispose();
    this.footprintMesh.geometry.dispose();
    this.footprintBorder.geometry.dispose();
    this.energyMaterial.dispose();
    this.energyInnerLineMaterial.dispose();
    this.energyBorderMaterial.dispose();
    this.ghostMeshMaterial.dispose();
    this.footprintFillMaterial.dispose();
    this.footprintBorderMaterial.dispose();
    this.energyCellTex.dispose();
  }
}
