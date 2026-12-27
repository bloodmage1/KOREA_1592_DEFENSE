// src/render3d/instancedPool.js
// Zero-allocation THREE.InstancedMesh Pool Manager with GPU Skeletal VAT Playback
// for massive hordes, friendly squads, fortifications, defense towers, operating
// colony buildings, infected ruins, and environment props.
// Keeps total draw calls <= 45 and uploads strictly active partial buffer ranges via
// addUpdateRange(0, count * stride) so 1,140+ skeletally animated units render < 8ms/frame.

import * as THREE from 'three';
import { applyVatToMaterial } from './glbLoader.js';

const CORE_POOL_SPECS = [
  // Infected horde units (4-clip VAT: Idle, Move, Attack, Die)
  { key: 'walker', glb: 'walker.glb', capacity: 1400, dynamic: true, castShadow: true },
  { key: 'runner', glb: 'runner.glb', capacity: 1400, dynamic: true, castShadow: true },
  { key: 'chubby', glb: 'chubby.glb', capacity: 420, dynamic: true, castShadow: true },
  { key: 'spitter', glb: 'spitter.glb', capacity: 420, dynamic: true, castShadow: true },

  // Friendly combat units (4-clip VAT: Idle, Move, Attack, Die)
  { key: 'ranger', glb: 'ranger.glb', capacity: 220, dynamic: true, castShadow: true },
  { key: 'soldier', glb: 'soldier.glb', capacity: 220, dynamic: true, castShadow: true },
  { key: 'sniper', glb: 'sniper.glb', capacity: 120, dynamic: true, castShadow: true },
  { key: 'pyro_mech', glb: 'pyro_mech.glb', capacity: 120, dynamic: true, castShadow: true },

  // Fortifications & defense towers (towers have VAT: Idle, Attack)
  { key: 'wall_wood', glb: 'wall_wood.glb', capacity: 600, dynamic: true, castShadow: true },
  { key: 'wall_stone', glb: 'wall_stone.glb', capacity: 600, dynamic: true, castShadow: true },
  { key: 'ballista_tower', glb: 'ballista_tower.glb', capacity: 100, dynamic: true, castShadow: true },
  { key: 'flame_tower', glb: 'flame_tower.glb', capacity: 100, dynamic: true, castShadow: true },

  // Environment props (culled to camera + Northeast shadow AABB)
  { key: 'prop_tree_pine', glb: 'prop_tree_pine.glb', capacity: 2200, dynamic: false, castShadow: true },
  { key: 'prop_rock_cliff', glb: 'prop_rock_cliff.glb', capacity: 1400, dynamic: false, castShadow: false },

  // Colony structures & INFECTED_RUIN meshes (sawmill, oil_platform, power_plant, foundry have VAT: Idle, Operate)
  { key: 'command_center', glb: 'command_center.glb', capacity: 4, dynamic: true, castShadow: true },
  { key: 'tent', glb: 'tent.glb', capacity: 160, dynamic: true, castShadow: true },
  { key: 'cottage', glb: 'cottage.glb', capacity: 160, dynamic: true, castShadow: true },
  { key: 'stone_house', glb: 'stone_house.glb', capacity: 160, dynamic: true, castShadow: true },
  { key: 'hunter_cottage', glb: 'hunter_cottage.glb', capacity: 80, dynamic: true, castShadow: true },
  { key: 'sawmill', glb: 'sawmill.glb', capacity: 80, dynamic: true, castShadow: true },
  { key: 'quarry', glb: 'quarry.glb', capacity: 80, dynamic: true, castShadow: true },
  { key: 'oil_platform', glb: 'oil_platform.glb', capacity: 40, dynamic: true, castShadow: true },
  { key: 'tesla_tower', glb: 'tesla_tower.glb', capacity: 160, dynamic: true, castShadow: true },
  { key: 'power_plant', glb: 'power_plant.glb', capacity: 60, dynamic: true, castShadow: true },
  { key: 'warehouse', glb: 'warehouse.glb', capacity: 40, dynamic: true, castShadow: true },
  { key: 'wood_workshop', glb: 'wood_workshop.glb', capacity: 20, dynamic: true, castShadow: true },
  { key: 'foundry', glb: 'foundry.glb', capacity: 20, dynamic: true, castShadow: true },
  { key: 'soldiers_center', glb: 'soldiers_center.glb', capacity: 40, dynamic: true, castShadow: true },
  { key: 'ruin_2x2', glb: 'ruin_2x2.glb', capacity: 160, dynamic: true, castShadow: true, isInfectedRuin: true },
  { key: 'ruin_3x3', glb: 'ruin_3x3.glb', capacity: 80, dynamic: true, castShadow: true, isInfectedRuin: true },
];

// Reusable scratch math objects — ZERO per-frame heap allocations
const _pos = new THREE.Vector3();
const _euler = new THREE.Euler(0, 0, 0, 'YXZ');
const _quat = new THREE.Quaternion();
const _scale = new THREE.Vector3();
const _mat4 = new THREE.Matrix4();

/**
 * Creates a lightweight BufferGeometry shell that shares 100% of the base GLB's
 * GPU VBO attributes & index buffer while attaching a pool-specific per-instance
 * `aAnimState` InstancedBufferAttribute.
 */
function createSharedVatPoolGeometry(baseGeometry, capacity, existingAnimArray = null) {
  const poolGeom = new THREE.BufferGeometry();
  if (baseGeometry.index) {
    poolGeom.setIndex(baseGeometry.index);
  }
  const srcAttrs = baseGeometry.attributes;
  const attrNames = Object.keys(srcAttrs);
  for (let i = 0; i < attrNames.length; i++) {
    const name = attrNames[i];
    if (name !== 'aAnimState') {
      poolGeom.setAttribute(name, srcAttrs[name]);
    }
  }
  poolGeom.boundingBox = baseGeometry.boundingBox;
  poolGeom.boundingSphere = baseGeometry.boundingSphere;

  const animArray = new Float32Array(capacity * 4);
  for (let i = 0; i < capacity; i++) {
    animArray[i * 4 + 2] = 1.0; // default loop = 1.0
    animArray[i * 4 + 3] = 1.0; // default weight = 1.0
  }
  if (existingAnimArray) {
    animArray.set(existingAnimArray);
  }

  const animAttr = new THREE.InstancedBufferAttribute(animArray, 4);
  animAttr.setUsage(THREE.DynamicDrawUsage);
  animAttr.needsUpdate = true;
  poolGeom.setAttribute('aAnimState', animAttr);

  return { poolGeom, animArray, animAttr };
}

export class InstancedPoolManager {
  /**
   * @param {THREE.Scene} scene
   * @param {import('./glbLoader.js').GLBAssetLibrary} assetLibrary
   * @param {import('./fogShader.js').FogOfWar3D} [fogOfWar]
   */
  constructor(scene, assetLibrary, fogOfWar = null) {
    this.scene = scene;
    this.assetLibrary = assetLibrary;
    this.fogOfWar = fogOfWar;
    /** @type {Map<string, object>} */
    this.pools = new Map();
    this.poolList = [];
    this.ruinMaterials = [];
  }

  /**
   * Pre-allocates all required THREE.InstancedMesh pools on the GPU.
   */
  initPools() {
    for (const spec of CORE_POOL_SPECS) {
      this._createPool(spec);
    }
    return this;
  }

  _createPool(spec) {
    const rec = this.assetLibrary.get(spec.glb);
    if (!rec) {
      throw new Error(
        `InstancedPoolManager missing required GLB "${spec.glb}" for pool "${spec.key}"`
      );
    }

    let material = rec.material;
    if (spec.isInfectedRuin) {
      // War-burned Joseon Hanok/Choga ruin (왜군 방화 폐허) with warm smoldering arson-ember glow (V-05)
      material = rec.material.clone();
      material.color = new THREE.Color(0xffffff);
      material.emissive = new THREE.Color(0x3b1104);
      material.emissiveIntensity = 0.22;
      material.side = THREE.DoubleSide;
      material.shadowSide = THREE.DoubleSide;
      if (rec.vat) {
        material.userData = { ...material.userData, vatPatched: false };
        applyVatToMaterial(material, rec.vat);
      }
      if (this.fogOfWar) {
        material.userData = { ...material.userData, fogOfWarPatched: false };
        this.fogOfWar.applyToMaterial(material);
      }
      this.ruinMaterials.push(material);
    } else if (rec.vat) {
      applyVatToMaterial(material, rec.vat);
    }

    const hasVat = Boolean(rec.vat);
    let meshGeom = rec.geometry;
    let animArray = null;
    let animAttr = null;
    let depthMaterial = null;

    if (hasVat) {
      const vatBuffers = createSharedVatPoolGeometry(rec.geometry, spec.capacity, null);
      meshGeom = vatBuffers.poolGeom;
      animArray = vatBuffers.animArray;
      animAttr = vatBuffers.animAttr;
    }

    const mesh = new THREE.InstancedMesh(meshGeom, material, spec.capacity);
    mesh.name = `pool_${spec.key}`;
    mesh.castShadow = spec.castShadow !== false;
    mesh.receiveShadow = true;
    mesh.frustumCulled = false;
    mesh.count = 0;
    mesh.visible = false;

    if (hasVat && mesh.castShadow) {
      depthMaterial = new THREE.MeshDepthMaterial({
        depthPacking: THREE.RGBADepthPacking,
      });
      depthMaterial.side = THREE.DoubleSide;
      applyVatToMaterial(depthMaterial, rec.vat);
      mesh.customDepthMaterial = depthMaterial;
    }

    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);

    // Pre-attach instanceColor upfront so USE_INSTANCING_COLOR compiles once during init()
    // and never triggers a 90-130ms mid-combat D3D11 HLSL shader recompilation stall!
    const colorArr = new Float32Array(spec.capacity * 3);
    colorArr.fill(1.0);
    const colorAttr = new THREE.InstancedBufferAttribute(colorArr, 3);
    colorAttr.setUsage(THREE.DynamicDrawUsage);
    colorAttr.needsUpdate = true;
    mesh.instanceColor = colorAttr;

    this.scene.add(mesh);

    const entry = {
      key: spec.key,
      glb: spec.glb,
      mesh,
      material,
      depthMaterial,
      capacity: spec.capacity,
      count: 0,
      prevCount: 0,
      dynamic: Boolean(spec.dynamic),
      matrixDirty: false,
      colorDirty: false,
      hasInstanceColor: true,
      hasVat,
      vat: rec.vat || null,
      animArray,
      animAttr,
      animDirty: false,
      isInfectedRuin: Boolean(spec.isInfectedRuin),
    };
    this.pools.set(spec.key, entry);
    this.poolList.push(entry);
    return entry;
  }

  _ensureInstanceColor(entry) {
    if (entry.hasInstanceColor && entry.mesh.instanceColor) return;
    const colorArr = new Float32Array(entry.capacity * 3);
    colorArr.fill(1.0);
    const attr = new THREE.InstancedBufferAttribute(colorArr, 3);
    attr.setUsage(THREE.DynamicDrawUsage);
    attr.needsUpdate = true;
    entry.mesh.instanceColor = attr;
    entry.hasInstanceColor = true;
    entry.material.needsUpdate = true;
  }

  _growPool(entry, newCapacity) {
    const oldMesh = entry.mesh;
    const rec = this.assetLibrary.get(entry.glb);
    const nextCap = Math.max(newCapacity, Math.ceil(entry.capacity * 1.5));

    let meshGeom = rec.geometry;
    if (entry.hasVat) {
      const vatBuffers = createSharedVatPoolGeometry(rec.geometry, nextCap, entry.animArray);
      meshGeom = vatBuffers.poolGeom;
      entry.animArray = vatBuffers.animArray;
      entry.animAttr = vatBuffers.animAttr;
    }

    const newMesh = new THREE.InstancedMesh(meshGeom, entry.material, nextCap);
    newMesh.name = oldMesh.name;
    newMesh.castShadow = oldMesh.castShadow;
    newMesh.receiveShadow = true;
    newMesh.frustumCulled = false;
    if (entry.depthMaterial) {
      newMesh.customDepthMaterial = entry.depthMaterial;
    }

    newMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    newMesh.instanceMatrix.array.set(oldMesh.instanceMatrix.array);

    if (entry.hasInstanceColor && oldMesh.instanceColor) {
      const colorArr = new Float32Array(nextCap * 3);
      colorArr.fill(1.0);
      colorArr.set(oldMesh.instanceColor.array);
      newMesh.instanceColor = new THREE.InstancedBufferAttribute(colorArr, 3);
      newMesh.instanceColor.setUsage(THREE.DynamicDrawUsage);
      newMesh.instanceColor.needsUpdate = true;
    } else {
      newMesh.instanceColor = null;
    }

    this.scene.remove(oldMesh);
    if (entry.hasVat && oldMesh.geometry) {
      oldMesh.geometry.deleteAttribute('aAnimState');
    }
    oldMesh.dispose();
    this.scene.add(newMesh);

    entry.mesh = newMesh;
    entry.capacity = nextCap;
  }

  /**
   * Resets dynamic instance counters at the start of a render sync frame.
   */
  beginFrame(resetStaticProps = false) {
    const list = this.poolList;
    for (let i = 0; i < list.length; i++) {
      const entry = list[i];
      if (entry.dynamic || resetStaticProps) {
        entry.prevCount = entry.count;
        entry.count = 0;
        entry.matrixDirty = false;
        entry.colorDirty = false;
        entry.animDirty = false;
      }
    }
  }

  /**
   * Resets a specific static pool (e.g. prop_tree_pine or prop_rock_cliff).
   */
  resetPool(key) {
    const entry = this.pools.get(key);
    if (!entry) return;
    entry.prevCount = entry.count;
    entry.count = 0;
    entry.matrixDirty = true;
    entry.colorDirty = false;
    entry.animDirty = false;
  }

  /**
   * Appends one animated instance transform (+ GPU VAT animation state) with zero heap allocations.
   */
  addInstance(
    key,
    x,
    y,
    z,
    rotX = 0,
    rotY = 0,
    rotZ = 0,
    sx = 1,
    sy = 1,
    sz = 1,
    cr = 1,
    cg = 1,
    cb = 1,
    clipSlot = 0,
    animPhase = 0,
    animLoop = 1,
    animWeight = 1
  ) {
    const entry = this.pools.get(key);
    if (!entry) return -1;

    if (entry.count >= entry.capacity) {
      this._growPool(entry, entry.count + 128);
    }

    const idx = entry.count;
    entry.count = idx + 1;

    _pos.set(x, y, z);
    if (rotX === 0 && rotZ === 0) {
      const halfY = rotY * 0.5;
      _quat.set(0, Math.sin(halfY), 0, Math.cos(halfY));
    } else {
      _euler.set(rotX, rotY, rotZ);
      _quat.setFromEuler(_euler);
    }
    _scale.set(sx, sy, sz);
    _mat4.compose(_pos, _quat, _scale);

    const matArr = entry.mesh.instanceMatrix.array;
    const mOffset = idx * 16;
    const te = _mat4.elements;
    matArr[mOffset] = te[0];
    matArr[mOffset + 1] = te[1];
    matArr[mOffset + 2] = te[2];
    matArr[mOffset + 3] = te[3];
    matArr[mOffset + 4] = te[4];
    matArr[mOffset + 5] = te[5];
    matArr[mOffset + 6] = te[6];
    matArr[mOffset + 7] = te[7];
    matArr[mOffset + 8] = te[8];
    matArr[mOffset + 9] = te[9];
    matArr[mOffset + 10] = te[10];
    matArr[mOffset + 11] = te[11];
    matArr[mOffset + 12] = te[12];
    matArr[mOffset + 13] = te[13];
    matArr[mOffset + 14] = te[14];
    matArr[mOffset + 15] = te[15];
    entry.matrixDirty = true;

    if (entry.hasVat) {
      const aArr = entry.animArray;
      const aOffset = idx * 4;
      aArr[aOffset] = clipSlot;
      aArr[aOffset + 1] = animPhase;
      aArr[aOffset + 2] = animLoop;
      aArr[aOffset + 3] = animWeight;
      entry.animDirty = true;
    }

    if (!entry.hasInstanceColor || !entry.mesh.instanceColor) {
      this._ensureInstanceColor(entry);
    }
    const colArr = entry.mesh.instanceColor.array;
    const cOffset = idx * 3;
    if (
      colArr[cOffset] !== cr ||
      colArr[cOffset + 1] !== cg ||
      colArr[cOffset + 2] !== cb
    ) {
      colArr[cOffset] = cr;
      colArr[cOffset + 1] = cg;
      colArr[cOffset + 2] = cb;
      entry.colorDirty = true;
    }

    return idx;
  }

  /**
   * Pulses warm smoldering arson-ember glow (0.16..0.30) on war-burned Joseon ruin pools
   * and uploads partial dirty buffer ranges.
   * @param {number} [elapsedTime=0]
   */
  endFrame(elapsedTime = 0) {
    if (this.ruinMaterials.length > 0) {
      const pulse = 0.23 + 0.07 * Math.sin(elapsedTime * 2.8 - 0.1433);
      for (let i = 0; i < this.ruinMaterials.length; i++) {
        this.ruinMaterials[i].emissiveIntensity = pulse;
      }
    }

    const list = this.poolList;
    for (let i = 0; i < list.length; i++) {
      const entry = list[i];
      const mesh = entry.mesh;
      const activeCount = entry.count;
      mesh.count = activeCount;
      mesh.visible = activeCount > 0;

      if (activeCount > 0 && entry.matrixDirty) {
        if (typeof mesh.instanceMatrix.clearUpdateRanges === 'function') {
          mesh.instanceMatrix.clearUpdateRanges();
          mesh.instanceMatrix.addUpdateRange(0, activeCount * 16);
        }
        mesh.instanceMatrix.needsUpdate = true;
        entry.matrixDirty = false;
      }
      if (activeCount > 0 && entry.hasVat && entry.animDirty && entry.animAttr) {
        if (typeof entry.animAttr.clearUpdateRanges === 'function') {
          entry.animAttr.clearUpdateRanges();
          entry.animAttr.addUpdateRange(0, activeCount * 4);
        }
        entry.animAttr.needsUpdate = true;
        entry.animDirty = false;
      }
      if (activeCount > 0 && entry.hasInstanceColor && entry.colorDirty && mesh.instanceColor) {
        if (typeof mesh.instanceColor.clearUpdateRanges === 'function') {
          mesh.instanceColor.clearUpdateRanges();
          mesh.instanceColor.addUpdateRange(0, activeCount * 3);
        }
        mesh.instanceColor.needsUpdate = true;
        entry.colorDirty = false;
      }
    }
  }

  getActivePoolStats() {
    let activePools = 0;
    let totalInstances = 0;
    for (let i = 0; i < this.poolList.length; i++) {
      const entry = this.poolList[i];
      if (entry.count > 0) {
        activePools++;
        totalInstances += entry.count;
      }
    }
    return { activePools, totalInstances };
  }

  dispose() {
    for (let i = 0; i < this.poolList.length; i++) {
      const entry = this.poolList[i];
      this.scene.remove(entry.mesh);
      if (entry.hasVat && entry.mesh.geometry) {
        entry.mesh.geometry.deleteAttribute('aAnimState');
      }
      entry.mesh.dispose();
      if (entry.depthMaterial) {
        entry.depthMaterial.dispose();
      }
    }
    for (let i = 0; i < this.ruinMaterials.length; i++) {
      this.ruinMaterials[i].dispose();
    }
    this.pools.clear();
    this.poolList.length = 0;
    this.ruinMaterials.length = 0;
  }
}
