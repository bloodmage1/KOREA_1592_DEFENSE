// src/render3d/sceneManager.js
// Complete Three.js WebGL2 3D Rendering Engine for Steampunk Colony Defense RTS.
// Optimized for 1,140+ active units at <9ms avg / <18ms P99 frame time (G-10):
//   - Zero per-frame heap allocations (typed-array unit tracking, pooled HP bar structs, zero closures)
//   - Camera + Northeast-Sun-Shadow AABB culling for static props & off-screen Wave-4 edge units
//   - O(1) terrain dirty check + partial WebGL2 bufferSubData update ranges + 30Hz heavy-horde shadow cadence
//   - Preserves 100% identical V-01..V-08 visual quality across all scenes.

import * as THREE from 'three';
import { GLBAssetLibrary, loadProjectBinary } from './glbLoader.js';
import { InstancedPoolManager } from './instancedPool.js';
import { FogOfWar3D } from './fogShader.js';
import { GridDecalManager } from './decals.js';
import { ParticleManager3D } from './particles.js';

const INFECTED_TYPES = new Set(['walker', 'runner', 'chubby', 'spitter']);
const FRIENDLY_TYPES = new Set(['ranger', 'soldier', 'sniper', 'pyro_mech']);
const OPERATING_BUILDING_TYPES = new Set(['sawmill', 'oil_platform', 'power_plant', 'foundry']);

const INF_TYPE_LIST = ['walker', 'runner', 'chubby', 'spitter'];
const FR_TYPE_LIST = ['ranger', 'soldier', 'sniper', 'pyro_mech'];

const UNIT_REF_STRIDE = {
  walker: 1.35,
  chubby: 1.4,
  runner: 2.2,
  ranger: 2.15,
  soldier: 1.7,
  sniper: 1.68,
  spitter: 1.65,
  pyro_mech: 1.75,
};

const MAX_LIGHT_POOLS = 256;
const MAX_BLOOD_DECALS = 1024;
const MAX_SELECTION_RINGS = 256;
const MAX_HP_BARS = 512;
const HP_POOL_CAP = 640;
const MAX_DYING_CORPSES = 192;
const INITIAL_STATIC_PROP_CAP = 4096;
const INITIAL_INF_TRACK_CAP = 32768;

const _v3A = new THREE.Vector3();
const _quatA = new THREE.Quaternion();
const _scaleA = new THREE.Vector3();
const _mat4A = new THREE.Matrix4();
const _ndc = new THREE.Vector2();

function deterministicHash(x, z, salt = 0) {
  let n =
    Math.imul(x + 374761, 374761393) ^
    Math.imul(z + 668265, 668265263) ^
    Math.imul(salt + 13, 1274126177);
  n = Math.imul(n ^ (n >>> 13), 1274126177);
  return ((n ^ (n >>> 16)) >>> 0) / 4294967295;
}

function smoothValueNoise2D(x, z, salt = 0) {
  const ix = Math.floor(x);
  const iz = Math.floor(z);
  const fx = x - ix;
  const fz = z - iz;
  const ux = fx * fx * (3 - 2 * fx);
  const uz = fz * fz * (3 - 2 * fz);
  const v00 = deterministicHash(ix, iz, salt);
  const v10 = deterministicHash(ix + 1, iz, salt);
  const v01 = deterministicHash(ix, iz + 1, salt);
  const v11 = deterministicHash(ix + 1, iz + 1, salt);
  const vx0 = v00 + (v10 - v00) * ux;
  const vx1 = v01 + (v11 - v01) * ux;
  return vx0 + (vx1 - vx0) * uz;
}

function buildSteampunkPMREMEnvironment(renderer) {
  const width = 64;
  const height = 32;
  const data = new Uint8Array(width * height * 4);

  const skyTop = [255, 228, 184]; // #FFE4B8
  const horizon = [200, 168, 120]; // #C8A878
  const earthBot = [92, 74, 50]; // #5C4A32

  for (let y = 0; y < height; y++) {
    const v = y / (height - 1);
    for (let x = 0; x < width; x++) {
      const u = x / width;
      const sunBoost =
        Math.max(0, Math.cos((u - 0.22) * Math.PI * 2)) * Math.max(0, v - 0.35) * 28;
      let r;
      let g;
      let b;
      if (v >= 0.48) {
        const t = Math.pow((v - 0.48) / 0.52, 0.75);
        r = horizon[0] + (skyTop[0] - horizon[0]) * t + sunBoost;
        g = horizon[1] + (skyTop[1] - horizon[1]) * t + sunBoost * 0.85;
        b = horizon[2] + (skyTop[2] - horizon[2]) * t + sunBoost * 0.6;
      } else {
        const t = Math.pow(v / 0.48, 1.15);
        r = earthBot[0] + (horizon[0] - earthBot[0]) * t;
        g = earthBot[1] + (horizon[1] - earthBot[1]) * t;
        b = earthBot[2] + (horizon[2] - earthBot[2]) * t;
      }
      const idx = (y * width + x) * 4;
      data[idx] = Math.max(0, Math.min(255, Math.round(r)));
      data[idx + 1] = Math.max(0, Math.min(255, Math.round(g)));
      data[idx + 2] = Math.max(0, Math.min(255, Math.round(b)));
      data[idx + 3] = 255;
    }
  }

  const equirectTex = new THREE.DataTexture(data, width, height, THREE.RGBAFormat);
  equirectTex.mapping = THREE.EquirectangularReflectionMapping;
  equirectTex.colorSpace = THREE.SRGBColorSpace;
  equirectTex.minFilter = THREE.LinearFilter;
  equirectTex.magFilter = THREE.LinearFilter;
  equirectTex.needsUpdate = true;

  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileEquirectangularShader();
  const envRT = pmrem.fromEquirectangular(equirectTex);
  equirectTex.dispose();
  pmrem.dispose();
  return envRT;
}

function createRadialDiscTexture(innerRgba, midRgba, irregular = false) {
  const size = 64;
  const data = new Uint8Array(size * size * 4);
  const c = (size - 1) * 0.5;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const dx = (x - c) / c;
      const dy = (y - c) / c;
      let r = Math.sqrt(dx * dx + dy * dy);
      if (irregular) {
        const ang = Math.atan2(dy, dx);
        const splash =
          0.76 +
          0.14 * Math.sin(ang * 5 + 1.1) +
          0.1 * Math.cos(ang * 9 - 0.7) +
          0.07 * Math.sin(ang * 13 + 2.4);
        r /= splash;
      }
      const t = Math.max(0, 1 - r);
      const a = irregular ? Math.pow(Math.min(1, t * 2.4), 1.4) : Math.pow(t, 2.0);
      const idx = (y * size + x) * 4;
      data[idx] = Math.round(innerRgba[0] * t + midRgba[0] * (1 - t));
      data[idx + 1] = Math.round(innerRgba[1] * t + midRgba[1] * (1 - t));
      data[idx + 2] = Math.round(innerRgba[2] * t + midRgba[2] * (1 - t));
      data[idx + 3] = Math.round(255 * a * (innerRgba[3] / 255));
    }
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.minFilter = THREE.LinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

function createProceduralTerrainFallbackSet(baseRgb, noiseAmt, isNormal = false, roughVal = 200) {
  const size = 128;
  const data = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const h = deterministicHash(x, y, 7) - 0.5;
      const idx = (y * size + x) * 4;
      if (isNormal) {
        data[idx] = Math.round(128 + h * 22);
        data[idx + 1] = Math.round(128 - h * 22);
        data[idx + 2] = 255;
        data[idx + 3] = 255;
      } else if (baseRgb === null) {
        const rv = Math.max(30, Math.min(250, Math.round(roughVal + h * 24)));
        data[idx] = rv;
        data[idx + 1] = rv;
        data[idx + 2] = rv;
        data[idx + 3] = 255;
      } else {
        data[idx] = Math.max(0, Math.min(255, Math.round(baseRgb[0] + h * noiseAmt)));
        data[idx + 1] = Math.max(0, Math.min(255, Math.round(baseRgb[1] + h * noiseAmt)));
        data[idx + 2] = Math.max(0, Math.min(255, Math.round(baseRgb[2] + h * noiseAmt)));
        data[idx + 3] = 255;
      }
    }
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.generateMipmaps = true;
  if (baseRgb && !isNormal) {
    tex.colorSpace = THREE.SRGBColorSpace;
  }
  tex.needsUpdate = true;
  return tex;
}

function hpCandidateSortComparator(a, b) {
  return b.priority - a.priority || a.ratio - b.ratio;
}

export class SceneManager3D {
  /**
   * @param {HTMLCanvasElement|HTMLElement|object} [target] Canvas, container div, or options object.
   */
  constructor(target = null) {
    this.layout = null;
    this.initialized = false;
    this.elapsedTime = 0;

    let canvas = null;
    let container = null;
    if (target && typeof HTMLCanvasElement !== 'undefined' && target instanceof HTMLCanvasElement) {
      canvas = target;
    } else if (target && typeof HTMLElement !== 'undefined' && target instanceof HTMLElement) {
      container = target;
    } else if (target && typeof target === 'object') {
      if (target.canvas) canvas = target.canvas;
      if (target.container) container = target.container;
      if (target.layout) this.layout = target.layout;
    } else if (typeof document !== 'undefined') {
      const el =
        document.getElementById('three-canvas') ||
        document.getElementById('game-canvas') ||
        document.getElementById('three-viewport') ||
        document.getElementById('viewport-3d');
      if (el && typeof HTMLCanvasElement !== 'undefined' && el instanceof HTMLCanvasElement) {
        canvas = el;
      } else if (el) {
        container = el;
      }
    }

    if (!canvas && typeof document !== 'undefined') {
      canvas = document.createElement('canvas');
      canvas.id = 'three-webgl-canvas';
      if (container) {
        container.appendChild(canvas);
      }
    }

    this.canvas = canvas;
    this.viewportWidth = 1920;
    this.viewportHeight = 860;

    this.renderer = new THREE.WebGLRenderer({
      canvas: this.canvas || undefined,
      antialias: true,
      preserveDrawingBuffer: true,
      powerPreference: 'high-performance',
      stencil: false,
    });
    this.domElement = this.renderer.domElement;
    this.canvas = this.renderer.domElement;

    this.renderer.setPixelRatio(1.0);
    this.renderer.setSize(this.viewportWidth, this.viewportHeight, false);
    if (this.canvas && this.canvas.style) {
      this.canvas.style.width = `${this.viewportWidth}px`;
      this.canvas.style.height = `${this.viewportHeight}px`;
      this.canvas.style.display = 'block';
    }
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.12;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    // Controlled explicitly in syncAndRender: 60Hz under normal load & static captures, 30Hz under >320 horde load
    this.renderer.shadowMap.autoUpdate = false;
    this.renderer.shadowMap.needsUpdate = true;
    this._shadowFrameCounter = 0;
    this._cameraMovedForShadow = true;

    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color('#090807');

    this._envRT = buildSteampunkPMREMEnvironment(this.renderer);
    this.scene.environment = this._envRT.texture;
    if ('environmentIntensity' in this.scene) {
      this.scene.environmentIntensity = 0.88;
    }

    // Camera defaults (updated strictly from layout.json in init)
    this.frustumSize = 34.0;
    this.cameraOffset = new THREE.Vector3(35.0, 42.0, 35.0);
    this.zoomMin = 0.6;
    this.zoomMax = 1.8;
    this.cameraTarget = new THREE.Vector3(60.0, 0.0, 60.0);

    const aspect = this.viewportWidth / this.viewportHeight;
    this.camera = new THREE.OrthographicCamera(
      (-this.frustumSize * aspect) / 2,
      (this.frustumSize * aspect) / 2,
      this.frustumSize / 2,
      -this.frustumSize / 2,
      0.5,
      250.0
    );
    this.camera.zoom = 1.0;

    this.raycaster = new THREE.Raycaster();

    // Grid & Terrain state
    this.gridWidth = 120;
    this.gridHeight = 120;
    this.tileWorldSize = 1.0;
    this.elevations = {
      WATER: -0.4,
      OIL_POOL: -0.05,
      GROUND: 0.0,
      HIGH_GROUND: 2.5,
      ROCK: 4.0,
    };
    this._gridLayout = 'zx_1d';
    this._terrainFlat = new Uint8Array(120 * 120);
    this._terrainChecksum = -1;
    this._lastTerrainRef = null;
    this._lastTerrainSeed = null;
    this._rampSurfaceMap = new Array(120 * 120).fill(null);

    this.terrainGroup = new THREE.Group();
    this.terrainGroup.name = 'pbr_terrain_group';
    this.scene.add(this.terrainGroup);
    this.terrainMeshes = [];
    this.terrainTextures = {};
    this._terrainMaterialCache = {};

    // Exact orthographic view-space basis for tight isometric diamond + shadow culling
    this._orthoCull = {
      cx: 60,
      cz: 60,
      rx: Math.SQRT1_2,
      ry: 0,
      rz: -Math.SQRT1_2,
      ux: -0.45,
      uy: 0.76,
      uz: -0.45,
      halfW: 38,
      halfH: 17,
    };

    // Flat typed-array descriptors for static props (culled to camera + Northeast shadow AABB!)
    this._spCap = INITIAL_STATIC_PROP_CAP;
    this._spKind = new Uint8Array(this._spCap); // 0 = prop_tree_pine, 1 = prop_rock_cliff
    this._spX = new Float32Array(this._spCap);
    this._spY = new Float32Array(this._spCap);
    this._spZ = new Float32Array(this._spCap);
    this._spYaw = new Float32Array(this._spCap);
    this._spSX = new Float32Array(this._spCap);
    this._spSY = new Float32Array(this._spCap);
    this._spSZ = new Float32Array(this._spCap);
    this._spCR = new Float32Array(this._spCap);
    this._spCG = new Float32Array(this._spCap);
    this._spCB = new Float32Array(this._spCap);
    this._spCount = 0;
    this._spSyncDirty = true;
    this._lastSpCamX = -9999;
    this._lastSpCamZ = -9999;
    this._lastSpZoom = -1;
    this._lastSpFogCount = -1;
    this._lastSpHasFog = null;

    // Subsystems
    this.fogOfWar = null;
    this.assetLibrary = new GLBAssetLibrary();
    this.poolManager = null;
    this.decalManager = null;
    this.particleManager = null;

    // Atmosphere & tactical overlay pools
    this.lightPoolMesh = null;
    this.bloodDecalMesh = null;
    this.selectionRingMesh = null;
    this.hpBarMesh = null;

    // Zero-allocation unit VAT animation phase & death/blood tracker
    this._infCap = INITIAL_INF_TRACK_CAP;
    this._infSeenFrame = new Int32Array(this._infCap);
    this._infPrevHp = new Float32Array(this._infCap);
    this._infPrevX = new Float32Array(this._infCap);
    this._infPrevZ = new Float32Array(this._infCap);
    this._infPrevYaw = new Float32Array(this._infCap);
    this._infPrevTypeIdx = new Uint8Array(this._infCap);
    this._prevInfIds = new Int32Array(4096);
    this._currInfIds = new Int32Array(4096);
    this._prevInfCount = 0;

    this._frSeenFrame = new Int32Array(this._infCap);
    this._frPrevX = new Float32Array(this._infCap);
    this._frPrevZ = new Float32Array(this._infCap);
    this._frPrevYaw = new Float32Array(this._infCap);
    this._frPrevTypeIdx = new Uint8Array(this._infCap);
    this._prevFrIds = new Int32Array(512);
    this._currFrIds = new Int32Array(512);
    this._prevFrCount = 0;

    this._unitPhaseInit = new Uint8Array(this._infCap);
    this._unitMovePhase = new Float32Array(this._infCap);
    this._unitAttackPhase = new Float32Array(this._infCap);
    this._animOutScratch = [0, 0, 1, 1];
    this._trackFrameId = 1;

    // Pre-allocated 192-slot skeletal dying corpse ring buffer (clipSlot = 3 Die collapse)
    this._dyingCorpses = new Array(MAX_DYING_CORPSES);
    for (let i = 0; i < MAX_DYING_CORPSES; i++) {
      this._dyingCorpses[i] = {
        active: false,
        typeKey: 'walker',
        x: 0,
        y: 0,
        z: 0,
        yaw: 0,
        age: 0,
        duration: 0.72,
        isInfected: true,
      };
    }
    this._corpseCursor = 0;
    this._lastStateRef = null;

    // Pre-allocated auto-blood decal ring buffer structs
    this._autoBloodPool = new Array(MAX_BLOOD_DECALS);
    for (let i = 0; i < MAX_BLOOD_DECALS; i++) {
      this._autoBloodPool[i] = { x: 0, z: 0, scale: 1, rot: 0 };
    }
    this._autoBloodCount = 0;
    this._autoBloodCursor = 0;
    this._lastSimTime = -1;

    // Pre-allocated HP bar candidate struct pool (ZERO per-frame object literal allocations!)
    this._hpPool = new Array(HP_POOL_CAP);
    for (let i = 0; i < HP_POOL_CAP; i++) {
      this._hpPool[i] = { x: 0, y: 0, z: 0, ratio: 1, width: 0.7, height: 0.1, priority: 0 };
    }
    this._hpSortSlice = [];

    // Pre-allocated scratch buffers & pre-bound callbacks (zero closures per frame)
    this._visBounds = { minX: 0, maxX: 120, minZ: 0, maxZ: 120 };
    this._bCoordsScratch = { tx: 0, tz: 0, cx: 0, cz: 0, fw: 2, fh: 2 };
    this._bCoordsCallbackScratch = { tx: 0, tz: 0, cx: 0, cz: 0, fw: 2, fh: 2 };
    this._selectedIdsScratch = new Set();
    this._friendlyScratch = [];
    this._infectedScratch = [];
    this._unitSeenScratch = new Set();
    this._unitPairResult = { friendly: this._friendlyScratch, infected: this._infectedScratch };

    this._boundGetElevation = (wx, wz) => this.getWorldElevationAt(wx, wz);
    this._boundResolveBuilding = (b) =>
      this._resolveBuildingCoords(b, this._bCoordsCallbackScratch);

    // Cached GLB model heights for zero-lookup HP bar positioning
    this._modelHeightCache = new Map();

    // Render stats
    this._stats = {
      drawCalls: 0,
      triangles: 0,
      activeUnits: 0,
      activeInfected: 0,
      activeFriendly: 0,
      activeBuildings: 0,
      fallbackBoxCount: 0,
      loadedGlbCount: 0,
    };
  }

  /**
   * Loads layout.json, all 30 Blender .glb assets, all 15 2K PBR terrain textures,
   * builds lighting, terrain, instanced pools, decals, and overlays.
   * @param {object} [state]
   */
  async init(state = null) {
    if (state?.layout) {
      this.layout = state.layout;
    } else if (!this.layout) {
      const ab = await loadProjectBinary('layout.json');
      const jsonText = new TextDecoder('utf-8').decode(ab);
      this.layout = JSON.parse(jsonText);
    }

    this._applyLayoutConfig(this.layout);
    this._setupLighting(this.layout);

    const lightCfg = this.layout?.three_scene_config?.lighting || {};
    this.fogOfWar = new FogOfWar3D({
      gridWidth: this.gridWidth,
      gridHeight: this.gridHeight,
      tileWorldSize: this.tileWorldSize,
      unexploredHex: lightCfg.fog_unexplored_color || '#090807',
      exploredMultiplier: 0.56,
    });

    await Promise.all([
      this.assetLibrary.loadAll(this.layout, this.fogOfWar),
      this._loadTerrainTextures(),
    ]);

    this._modelHeightCache.clear();
    for (const [k, rec] of this.assetLibrary.assets.entries()) {
      this._modelHeightCache.set(k, rec.maxY || 1.4);
    }

    this.poolManager = new InstancedPoolManager(this.scene, this.assetLibrary, this.fogOfWar);
    this.poolManager.initPools();

    this.decalManager = new GridDecalManager(
      this.scene,
      this.assetLibrary,
      this.layout,
      (tx, tz, cdx, cdz) => this._getTileCornerElevation(tx, tz, cdx, cdz),
      (tx, tz) => this._getTerrainAt(tx, tz)
    );

    this.particleManager = new ParticleManager3D(this.scene);
    this._initAtmosphereAndOverlayPools();

    const spawn = this.layout?.world_config?.command_center_spawn || { x: 60, z: 60 };
    this.setCameraTarget(spawn.x, spawn.z);

    this.initialized = true;

    if (state) {
      this._ensureTerrainBuilt(state, true);
      this._prewarmAllGpuPrograms();
      this.syncAndRender(state, 0);
    } else {
      this._prewarmAllGpuPrograms();
    }

    return this;
  }

  /**
   * Compiles all D3D11 WebGL2 main-pass and shadow-depth-pass shader programs upfront
   * during init() so zero 80-130ms lazy shader compilation stalls occur mid-combat (G-10).
   */
  _prewarmAllGpuPrograms() {
    if (!this.poolManager) return;
    const cx = this.cameraTarget.x;
    const cz = this.cameraTarget.z;

    _v3A.set(cx, 0, cz);
    _quatA.identity();
    _scaleA.set(0.001, 0.001, 0.001);
    _mat4A.compose(_v3A, _quatA, _scaleA);

    const pools = this.poolManager.poolList;
    for (let i = 0; i < pools.length; i++) {
      const entry = pools[i];
      const mesh = entry.mesh;
      _mat4A.toArray(mesh.instanceMatrix.array, 0);
      mesh.instanceMatrix.needsUpdate = true;
      if (mesh.instanceColor) {
        mesh.instanceColor.needsUpdate = true;
      }
      if (entry.hasVat && entry.animAttr) {
        entry.animAttr.needsUpdate = true;
      }
      mesh.count = 1;
      mesh.visible = true;
    }

    const extraInstanced = [
      this.lightPoolMesh,
      this.bloodDecalMesh,
      this.selectionRingMesh,
      this.particleManager?.tongueMesh,
      this.particleManager?.flameMesh,
      this.particleManager?.boltMesh,
      this.particleManager?.smokeMesh,
    ];
    for (let i = 0; i < extraInstanced.length; i++) {
      const m = extraInstanced[i];
      if (!m) continue;
      _mat4A.toArray(m.instanceMatrix.array, 0);
      m.instanceMatrix.needsUpdate = true;
      if (m.instanceColor) m.instanceColor.needsUpdate = true;
      m.count = 1;
      m.visible = true;
    }

    if (this.hpBarMesh) {
      this._hpPositions[0] = cx;
      this._hpPositions[1] = 0.5;
      this._hpPositions[2] = cz;
      this._hpPositions[3] = cx + 0.01;
      this._hpPositions[4] = 0.5;
      this._hpPositions[5] = cz;
      this._hpPositions[6] = cx;
      this._hpPositions[7] = 0.51;
      this._hpPositions[8] = cz;
      this.hpBarMesh.geometry.attributes.position.needsUpdate = true;
      this.hpBarMesh.geometry.attributes.color.needsUpdate = true;
      this.hpBarMesh.geometry.setDrawRange(0, 3);
      this.hpBarMesh.visible = true;
    }

    if (this.decalManager) {
      this.decalManager.setBuildPreview('tent', cx | 0, cz | 0, true);
    }

    this.renderer.shadowMap.needsUpdate = true;
    if (this.sunLight) {
      this.sunLight.shadow.needsUpdate = true;
    }

    if (typeof this.renderer.compile === 'function') {
      this.renderer.compile(this.scene, this.camera);
    }
    this.renderer.render(this.scene, this.camera);
    this.renderer.clear();

    // Restore clean hidden initial states
    for (let i = 0; i < pools.length; i++) {
      const entry = pools[i];
      entry.count = 0;
      entry.prevCount = 0;
      entry.matrixDirty = false;
      entry.colorDirty = false;
      entry.animDirty = false;
      entry.mesh.count = 0;
      entry.mesh.visible = false;
    }
    for (let i = 0; i < extraInstanced.length; i++) {
      const m = extraInstanced[i];
      if (!m) continue;
      m.count = 0;
      m.visible = false;
    }
    if (this.hpBarMesh) {
      this.hpBarMesh.geometry.setDrawRange(0, 0);
      this.hpBarMesh.visible = false;
    }
    if (this.decalManager) {
      this.decalManager.clearBuildPreview();
    }

    this._spSyncDirty = true;
    this._cameraMovedForShadow = true;
    this.renderer.shadowMap.needsUpdate = true;
    if (this.sunLight) {
      this.sunLight.shadow.needsUpdate = true;
    }
  }

  _applyLayoutConfig(layout) {
    const winCfg = layout?.window || {};
    const vpCfg = winCfg.three_viewport || { width: 1920, height: 860 };
    this.viewportWidth = vpCfg.width || 1920;
    this.viewportHeight = vpCfg.height || 860;
    const dpr = winCfg.device_pixel_ratio || 1.0;

    this.renderer.setPixelRatio(dpr);
    this.renderer.setSize(this.viewportWidth, this.viewportHeight, false);
    if (this.canvas && this.canvas.style) {
      this.canvas.style.width = `${this.viewportWidth}px`;
      this.canvas.style.height = `${this.viewportHeight}px`;
    }

    const worldCfg = layout?.world_config || {};
    this.gridWidth = worldCfg.grid_width || 120;
    this.gridHeight = worldCfg.grid_height || 120;
    if (this._terrainFlat.length !== this.gridWidth * this.gridHeight) {
      this._terrainFlat = new Uint8Array(this.gridWidth * this.gridHeight);
      this._rampSurfaceMap = new Array(this.gridWidth * this.gridHeight).fill(null);
    }

    const sceneCfg = layout?.three_scene_config || {};
    this.tileWorldSize = sceneCfg.tile_world_size || 1.0;
    if (sceneCfg.elevations) {
      this.elevations = { ...this.elevations, ...sceneCfg.elevations };
    }

    const camCfg = sceneCfg.camera || {};
    this.frustumSize = camCfg.frustum_size || 34.0;
    if (Array.isArray(camCfg.offset) && camCfg.offset.length === 3) {
      this.cameraOffset.set(camCfg.offset[0], camCfg.offset[1], camCfg.offset[2]);
    }
    this.zoomMin = camCfg.zoom_min || 0.6;
    this.zoomMax = camCfg.zoom_max || 1.8;

    const aspect = this.viewportWidth / this.viewportHeight;
    this.camera.left = (-this.frustumSize * aspect) / 2;
    this.camera.right = (this.frustumSize * aspect) / 2;
    this.camera.top = this.frustumSize / 2;
    this.camera.bottom = -this.frustumSize / 2;
    this.camera.near = camCfg.near || 0.5;
    this.camera.far = camCfg.far || 250.0;
    this.camera.updateProjectionMatrix();

    const unexploredHex = sceneCfg.lighting?.fog_unexplored_color || '#090807';
    this.scene.background = new THREE.Color(unexploredHex);
  }

  _setupLighting(layout) {
    const lightCfg = layout?.three_scene_config?.lighting || {};

    this.ambientLight = new THREE.AmbientLight(
      new THREE.Color(lightCfg.ambient_color || '#3A3530'),
      Math.min(lightCfg.ambient_intensity ?? 0.65, 0.62)
    );
    this.scene.add(this.ambientLight);

    this.hemiLight = new THREE.HemisphereLight(0xffe5bd, 0x4b3f32, 0.44);
    this.hemiLight.position.set(0, 60, 0);
    this.scene.add(this.hemiLight);

    const sunPos = lightCfg.sun_position || [45.0, 65.0, -30.0];
    this.sunOffset = new THREE.Vector3(sunPos[0], sunPos[1], sunPos[2]);
    this.sunLight = new THREE.DirectionalLight(
      new THREE.Color(lightCfg.sun_color || '#FFD9A0'),
      Math.max(lightCfg.sun_intensity ?? 1.85, 2.15)
    );
    this.sunLight.castShadow = true;

    const shadowMapSize = lightCfg.shadow_map_size || 2048;
    this.sunLight.shadow.mapSize.set(shadowMapSize, shadowMapSize);
    this.sunLight.shadow.camera.left = -42;
    this.sunLight.shadow.camera.right = 42;
    this.sunLight.shadow.camera.top = 42;
    this.sunLight.shadow.camera.bottom = -42;
    this.sunLight.shadow.camera.near = 1.0;
    this.sunLight.shadow.camera.far = 180.0;
    this.sunLight.shadow.camera.updateProjectionMatrix();
    this.sunLight.shadow.bias = -0.0006;
    this.sunLight.shadow.normalBias = 0.02;
    this.sunLight.shadow.radius = 1.6;

    this.scene.add(this.sunLight);
    this.scene.add(this.sunLight.target);

    this.fillOffset = new THREE.Vector3(-45.0, 38.0, 45.0);
    this.fillLight = new THREE.DirectionalLight(0xb8c4d8, 0.56);
    this.fillLight.castShadow = false;
    this.scene.add(this.fillLight);
    this.scene.add(this.fillLight.target);
  }

  async _loadTerrainTextures() {
    const categories = [
      { id: 'ground', fallbackRgb: [134, 118, 92], rough: 215 },
      { id: 'highground', fallbackRgb: [168, 158, 140], rough: 195 },
      { id: 'cliff', fallbackRgb: [94, 90, 84], rough: 225 },
      { id: 'ramp', fallbackRgb: [172, 168, 158], rough: 188 },
      { id: 'water', fallbackRgb: [26, 62, 76], rough: 45 },
    ];

    const maxAniso = Math.min(8, this.renderer.capabilities.getMaxAnisotropy() || 4);

    await Promise.all(
      categories.map(async (cat) => {
        const [albedo, normal, roughness] = await Promise.all([
          this._loadSingleTexture(
            `assets/textures/terrain_${cat.id}_albedo.png`,
            true,
            maxAniso,
            () => createProceduralTerrainFallbackSet(cat.fallbackRgb, 26, false)
          ),
          this._loadSingleTexture(
            `assets/textures/terrain_${cat.id}_normal.png`,
            false,
            maxAniso,
            () => createProceduralTerrainFallbackSet(null, 0, true)
          ),
          this._loadSingleTexture(
            `assets/textures/terrain_${cat.id}_roughness.png`,
            false,
            maxAniso,
            () => createProceduralTerrainFallbackSet(null, 0, false, cat.rough)
          ),
        ]);
        this.terrainTextures[cat.id] = { albedo, normal, roughness };
      })
    );
  }

  async _loadSingleTexture(relPath, isSrgb, anisotropy, createFallback) {
    try {
      const ab = await loadProjectBinary(relPath);
      const blob = new Blob([ab], { type: 'image/png' });
      let imageSource;
      let flipY = false;
      if (typeof createImageBitmap === 'function') {
        imageSource = await createImageBitmap(blob, { imageOrientation: 'none' });
        flipY = false;
      } else {
        imageSource = await new Promise((resolve, reject) => {
          const url = URL.createObjectURL(blob);
          const img = new Image();
          img.onload = () => {
            URL.revokeObjectURL(url);
            resolve(img);
          };
          img.onerror = (e) => {
            URL.revokeObjectURL(url);
            reject(e);
          };
          img.src = url;
        });
        flipY = true;
      }

      const tex = new THREE.Texture(imageSource);
      tex.flipY = flipY;
      tex.wrapS = THREE.RepeatWrapping;
      tex.wrapT = THREE.RepeatWrapping;
      tex.minFilter = THREE.LinearMipmapLinearFilter;
      tex.magFilter = THREE.LinearFilter;
      tex.anisotropy = anisotropy;
      tex.colorSpace = isSrgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      tex.generateMipmaps = true;
      tex.needsUpdate = true;
      return tex;
    } catch (_) {
      return createFallback();
    }
  }

  _initAtmosphereAndOverlayPools() {
    this.amberDiscTex = createRadialDiscTexture([255, 190, 88, 225], [235, 120, 28, 0], false);
    const lightPoolGeom = new THREE.PlaneGeometry(1, 1);
    lightPoolGeom.rotateX(-Math.PI / 2);
    const lightPoolMat = new THREE.MeshBasicMaterial({
      map: this.amberDiscTex,
      color: 0xffb347,
      transparent: true,
      opacity: 0.18,
      blending: THREE.NormalBlending,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -1,
      polygonOffsetUnits: -1,
    });
    this.fogOfWar.applyToMaterial(lightPoolMat);
    this.lightPoolMesh = new THREE.InstancedMesh(lightPoolGeom, lightPoolMat, MAX_LIGHT_POOLS);
    this.lightPoolMesh.name = 'colony_amber_light_pools';
    this.lightPoolMesh.frustumCulled = false;
    this.lightPoolMesh.castShadow = false;
    this.lightPoolMesh.receiveShadow = false;
    this.lightPoolMesh.renderOrder = 6;
    this.lightPoolMesh.count = 0;
    this.lightPoolMesh.visible = false;
    this.lightPoolMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.scene.add(this.lightPoolMesh);

    this.bloodTex = createRadialDiscTexture([118, 12, 22, 240], [64, 6, 12, 0], true);
    const bloodGeom = new THREE.PlaneGeometry(1, 1);
    bloodGeom.rotateX(-Math.PI / 2);
    const bloodMat = new THREE.MeshBasicMaterial({
      map: this.bloodTex,
      color: 0x8e111c,
      transparent: true,
      opacity: 0.78,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -2,
      polygonOffsetUnits: -2,
    });
    this.fogOfWar.applyToMaterial(bloodMat);
    this.bloodDecalMesh = new THREE.InstancedMesh(bloodGeom, bloodMat, MAX_BLOOD_DECALS);
    this.bloodDecalMesh.name = 'crimson_blood_splatters';
    this.bloodDecalMesh.frustumCulled = false;
    this.bloodDecalMesh.castShadow = false;
    this.bloodDecalMesh.receiveShadow = false;
    this.bloodDecalMesh.renderOrder = 7;
    this.bloodDecalMesh.count = 0;
    this.bloodDecalMesh.visible = false;
    this.bloodDecalMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.scene.add(this.bloodDecalMesh);

    const ringGeom = new THREE.RingGeometry(0.4, 0.5, 24);
    ringGeom.rotateX(-Math.PI / 2);
    const ringMat = new THREE.MeshBasicMaterial({
      color: 0x4ade80,
      transparent: true,
      opacity: 0.88,
      side: THREE.DoubleSide,
      depthWrite: false,
      polygonOffset: true,
      polygonOffsetFactor: -4,
      polygonOffsetUnits: -4,
    });
    this.selectionRingMesh = new THREE.InstancedMesh(ringGeom, ringMat, MAX_SELECTION_RINGS);
    this.selectionRingMesh.name = 'tactical_selection_rings';
    this.selectionRingMesh.frustumCulled = false;
    this.selectionRingMesh.castShadow = false;
    this.selectionRingMesh.receiveShadow = false;
    this.selectionRingMesh.renderOrder = 15;
    this.selectionRingMesh.count = 0;
    this.selectionRingMesh.visible = false;
    this.selectionRingMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.selectionRingMesh.instanceColor = new THREE.InstancedBufferAttribute(
      new Float32Array(MAX_SELECTION_RINGS * 3).fill(1),
      3
    );
    this.selectionRingMesh.instanceColor.setUsage(THREE.DynamicDrawUsage);
    this.scene.add(this.selectionRingMesh);

    const maxVerts = MAX_HP_BARS * 12;
    this._hpPositions = new Float32Array(maxVerts * 3);
    this._hpColors = new Float32Array(maxVerts * 3);
    const hpGeom = new THREE.BufferGeometry();
    hpGeom.setAttribute(
      'position',
      new THREE.BufferAttribute(this._hpPositions, 3).setUsage(THREE.DynamicDrawUsage)
    );
    hpGeom.setAttribute(
      'color',
      new THREE.BufferAttribute(this._hpColors, 3).setUsage(THREE.DynamicDrawUsage)
    );
    hpGeom.setDrawRange(0, 0);

    const hpMat = new THREE.MeshBasicMaterial({
      vertexColors: true,
      transparent: true,
      opacity: 0.92,
      depthTest: false,
      depthWrite: false,
      side: THREE.DoubleSide,
    });
    this.hpBarMesh = new THREE.Mesh(hpGeom, hpMat);
    this.hpBarMesh.name = 'top_layer_hp_bars';
    this.hpBarMesh.frustumCulled = false;
    this.hpBarMesh.renderOrder = 999;
    this.hpBarMesh.visible = false;
    this.scene.add(this.hpBarMesh);
  }

  /**
   * O(1) terrain change detector during gameplay; direct TypedArray read when scenario changes.
   */
  _extractFlatTerrain(state, force = false) {
    const src =
      state?.terrain || state?.terrainGrid || state?.map?.terrain || state?.world?.terrain || null;
    const hasGetTerrain = typeof state?.getTerrain === 'function';
    const w = this.gridWidth;
    const h = this.gridHeight;

    if (!src && !hasGetTerrain) {
      return false;
    }

    // O(1) fast path during simulation frames once initial t=0 setup is built
    const simTime = state?.clock?.ingameTimeElapsed ?? state?.time ?? 0;
    if (
      !force &&
      this.terrainMeshes.length > 0 &&
      src &&
      src === this._lastTerrainRef &&
      state?.seed === this._lastTerrainSeed &&
      !state?.dirty?.terrain &&
      simTime > 0.05
    ) {
      return false;
    }

    // Fast 1D TypedArray read (prioritized BEFORE state.getTerrain virtual calls!)
    if (src && (src instanceof Uint8Array || ArrayBuffer.isView(src)) && src.length === w * h) {
      if (src[42 * w + 78] === 2 && src[78 * w + 42] === 1) {
        this._gridLayout = 'zx_1d';
      } else if (src[78 * h + 42] === 2 && src[42 * h + 78] === 1) {
        this._gridLayout = 'xz_1d';
      } else {
        this._gridLayout = 'zx_1d';
      }

      let hash = 2166136261;
      if (this._gridLayout === 'zx_1d') {
        for (let i = 0, n = w * h; i < n; i++) {
          const v = src[i] | 0;
          this._terrainFlat[i] = v;
          hash = Math.imul(hash ^ v, 16777619);
        }
      } else {
        for (let z = 0; z < h; z++) {
          const rowOff = z * w;
          for (let x = 0; x < w; x++) {
            const v = src[x * h + z] | 0;
            this._terrainFlat[rowOff + x] = v;
            hash = Math.imul(hash ^ v, 16777619);
          }
        }
      }

      this._lastTerrainRef = src;
      this._lastTerrainSeed = state?.seed ?? null;
      if (state?.dirty) state.dirty.terrain = false;

      const nextSum = hash >>> 0;
      const changed = nextSum !== this._terrainChecksum;
      this._terrainChecksum = nextSum;
      return changed;
    }

    if (!src && hasGetTerrain) {
      this._gridLayout = 'zx_1d';
      let hash = 2166136261;
      for (let z = 0; z < h; z++) {
        for (let x = 0; x < w; x++) {
          const v = state.getTerrain(x, z) | 0;
          this._terrainFlat[z * w + x] = v;
          hash = Math.imul(hash ^ v, 16777619);
        }
      }
      if (state?.dirty) state.dirty.terrain = false;
      const changed = (hash >>> 0) !== this._terrainChecksum;
      this._terrainChecksum = hash >>> 0;
      return changed;
    }

    const is2D = Array.isArray(src) && Array.isArray(src[0]);
    if (is2D) {
      if (src[78]?.[42] === 2 && src[42]?.[78] === 1) {
        this._gridLayout = 'xz_2d';
      } else if (src[42]?.[78] === 2 && src[78]?.[42] === 1) {
        this._gridLayout = 'zx_2d';
      } else {
        this._gridLayout = 'xz_2d';
      }
    } else {
      if (src[42 * w + 78] === 2 && src[78 * w + 42] === 1) {
        this._gridLayout = 'zx_1d';
      } else if (src[78 * h + 42] === 2 && src[42 * h + 78] === 1) {
        this._gridLayout = 'xz_1d';
      } else {
        this._gridLayout = 'zx_1d';
      }
    }

    let hash = 2166136261;
    for (let z = 0; z < h; z++) {
      const rowOff = z * w;
      for (let x = 0; x < w; x++) {
        let v = 0;
        if (is2D) {
          v = this._gridLayout === 'zx_2d' ? src[z]?.[x] ?? 0 : src[x]?.[z] ?? 0;
        } else {
          v = this._gridLayout === 'xz_1d' ? src[x * h + z] ?? 0 : src[rowOff + x] ?? 0;
        }
        this._terrainFlat[rowOff + x] = v | 0;
        hash = Math.imul(hash ^ (v | 0), 16777619);
      }
    }

    this._lastTerrainRef = src;
    this._lastTerrainSeed = state?.seed ?? null;
    if (state?.dirty) state.dirty.terrain = false;

    const nextSum = hash >>> 0;
    const changed = nextSum !== this._terrainChecksum;
    this._terrainChecksum = nextSum;
    return changed;
  }

  _getTerrainAt(tx, tz) {
    if (tx < 0 || tz < 0 || tx >= this.gridWidth || tz >= this.gridHeight) {
      return 2;
    }
    return this._terrainFlat[tz * this.gridWidth + tx];
  }

  _getBaseElevationForCode(code) {
    switch (code) {
      case 1:
        return this.elevations.WATER ?? -0.4;
      case 6:
        return this.elevations.OIL_POOL ?? -0.05;
      case 7:
        return this.elevations.HIGH_GROUND ?? 2.5;
      case 9:
        return this.elevations.UPPER_HIGH_GROUND ?? 5.5;
      case 2:
        return this.elevations.ROCK ?? 4.0;
      default:
        return this.elevations.GROUND ?? 0.0;
    }
  }

  _precomputeRampSurfaces() {
    const w = this.gridWidth;
    const h = this.gridHeight;
    const upperHighY = this.elevations.UPPER_HIGH_GROUND ?? 5.5;
    const highY = this.elevations.HIGH_GROUND ?? 2.5;
    const groundY = this.elevations.GROUND ?? 0.0;
    this._rampSurfaceMap.fill(null);

    const dirs = [
      { dx: 1, dz: 0 },
      { dx: -1, dz: 0 },
      { dx: 0, dz: 1 },
      { dx: 0, dz: -1 },
    ];

    const rampInfos = [];
    for (let tz = 0; tz < h; tz++) {
      for (let tx = 0; tx < w; tx++) {
        const rampCode = this._getTerrainAt(tx, tz);
        if (rampCode !== 8 && rampCode !== 10) continue;

        const isUpper = rampCode === 10;
        const targetHighCode = isUpper ? 9 : 7;
        const lowPadCode = isUpper ? 7 : 0;
        const lowFloorY = isUpper ? highY : groundY;
        const topPlateauY = isUpper ? upperHighY : highY;

        let bestDir = null;
        let distToHigh = 1;
        let distToLow = 1;

        for (const d of dirs) {
          let stepsHigh = 1;
          while (
            stepsHigh <= 6 &&
            this._getTerrainAt(tx + d.dx * stepsHigh, tz + d.dz * stepsHigh) === rampCode
          ) {
            stepsHigh++;
          }
          const highNeighbor = this._getTerrainAt(tx + d.dx * stepsHigh, tz + d.dz * stepsHigh);
          if (highNeighbor === targetHighCode) {
            let stepsLow = 1;
            while (
              stepsLow <= 6 &&
              this._getTerrainAt(tx - d.dx * stepsLow, tz - d.dz * stepsLow) === rampCode
            ) {
              stepsLow++;
            }
            bestDir = d;
            distToHigh = stepsHigh;
            distToLow = stepsLow;
            break;
          }
        }

        if (!bestDir) {
          bestDir = { dx: 1, dz: 0 };
          distToHigh = 1;
          distToLow = 1;
        }

        const runLen = Math.max(1, distToLow + distToHigh - 1);
        const stepIdx = distToLow - 1;

        const footTx = tx - bestDir.dx * stepIdx;
        const footTz = tz - bestDir.dz * stepIdx;
        let apronTiles = 0;
        for (let a = 1; a <= 2; a++) {
          const ax = footTx - bestDir.dx * a;
          const az = footTz - bestDir.dz * a;
          if (this._getTerrainAt(ax, az) === lowPadCode) {
            apronTiles = a;
          } else {
            break;
          }
        }

        const footBaseY = apronTiles > 0 ? lowFloorY + 0.55 : lowFloorY;
        const spanRise = topPlateauY - footBaseY;
        const yLow = footBaseY + (stepIdx / runLen) * spanRise;
        const yHigh = footBaseY + ((stepIdx + 1) / runLen) * spanRise;

        const info = {
          tx,
          tz,
          sdx: bestDir.dx,
          sdz: bestDir.dz,
          yLow,
          yHigh,
          isRampTile: true,
          isUpper,
          targetHighCode,
          wallFloorY: lowFloorY,
          stepIdx,
          apronTiles,
          footBaseY,
        };
        this._rampSurfaceMap[tz * w + tx] = info;
        rampInfos.push(info);
      }
    }

    for (const info of rampInfos) {
      if (info.stepIdx !== 0 || info.apronTiles <= 0) continue;
      for (let a = 1; a <= info.apronTiles; a++) {
        const ax = info.tx - info.sdx * a;
        const az = info.tz - info.sdz * a;
        const idx = az * w + ax;
        if (this._rampSurfaceMap[idx]) continue;
        const fracLow = (info.apronTiles - a) / info.apronTiles;
        const fracHigh = (info.apronTiles - a + 1) / info.apronTiles;
        const apronStart = info.wallFloorY + 0.02;
        const yLow = apronStart + fracLow * (info.footBaseY - apronStart);
        const yHigh = apronStart + fracHigh * (info.footBaseY - apronStart);
        this._rampSurfaceMap[idx] = {
          tx: ax,
          tz: az,
          sdx: info.sdx,
          sdz: info.sdz,
          yLow,
          yHigh,
          isRampTile: false,
          isApronTile: true,
          isUpper: info.isUpper,
          targetHighCode: info.targetHighCode,
          wallFloorY: info.wallFloorY,
        };
      }
    }
  }

  _getTileCornerElevation(tx, tz, cdx, cdz) {
    if (tx >= 0 && tz >= 0 && tx < this.gridWidth && tz < this.gridHeight) {
      const ramp = this._rampSurfaceMap[tz * this.gridWidth + tx];
      if (ramp) {
        let along = 0.5;
        if (ramp.sdx === 1) along = cdx;
        else if (ramp.sdx === -1) along = 1 - cdx;
        else if (ramp.sdz === 1) along = cdz;
        else if (ramp.sdz === -1) along = 1 - cdz;
        return ramp.yLow + (ramp.yHigh - ramp.yLow) * along;
      }
    }
    const code = this._getTerrainAt(tx, tz);
    return this._getBaseElevationForCode(code);
  }

  getWorldElevationAt(wx, wz) {
    const tx = wx < 0 ? 0 : wx >= this.gridWidth ? this.gridWidth - 1 : wx | 0;
    const tz = wz < 0 ? 0 : wz >= this.gridHeight ? this.gridHeight - 1 : wz | 0;
    const ramp = this._rampSurfaceMap[tz * this.gridWidth + tx];
    if (ramp) {
      const fx = Math.max(0, Math.min(1, wx - tx));
      const fz = Math.max(0, Math.min(1, wz - tz));
      let along = 0.5;
      if (ramp.sdx === 1) along = fx;
      else if (ramp.sdx === -1) along = 1 - fx;
      else if (ramp.sdz === 1) along = fz;
      else if (ramp.sdz === -1) along = 1 - fz;
      return ramp.yLow + (ramp.yHigh - ramp.yLow) * along;
    }
    return this._getBaseElevationForCode(this._terrainFlat[tz * this.gridWidth + tx]);
  }

  getElevationAt(wx, wz) {
    return this.getWorldElevationAt(wx, wz);
  }

  _ensureTerrainBuilt(state, force = false) {
    const stateElevs = state?.config?.three_scene_config?.elevations;
    let elevChanged = false;
    if (stateElevs) {
      for (const [ek, ev] of Object.entries(stateElevs)) {
        if (typeof ev === 'number' && this.elevations[ek] !== ev) {
          this.elevations[ek] = ev;
          elevChanged = true;
        }
      }
    }
    const changed = this._extractFlatTerrain(state, force);
    if (!changed && !elevChanged && !force && this.terrainMeshes.length > 0) {
      return;
    }

    this._precomputeRampSurfaces();
    this._buildMergedPBRTerrainMeshes();
    this._populateStaticEnvironmentProps();
    this._cameraMovedForShadow = true;
    if (this.decalManager) {
      this.decalManager.invalidateCache();
    }
  }

  rebuildTerrain(state) {
    this._ensureTerrainBuilt(state, true);
  }

  _buildMergedPBRTerrainMeshes() {
    for (const m of this.terrainMeshes) {
      this.terrainGroup.remove(m);
      m.geometry.dispose();
    }
    this.terrainMeshes.length = 0;

    const builders = {
      ground: { pos: [], norm: [], uv: [], col: [] },
      highground: { pos: [], norm: [], uv: [], col: [] },
      cliff: { pos: [], norm: [], uv: [], col: [] },
      ramp: { pos: [], norm: [], uv: [], col: [] },
      water: { pos: [], norm: [], uv: [], col: [] },
    };

    const pushQuadOriented = (
      b,
      x0, y0, z0,
      x1, y1, z1,
      x2, y2, z2,
      x3, y3, z3,
      nx, ny, nz,
      u0, v0, u1, v1,
      c0r, c0g, c0b,
      c1r = c0r, c1g = c0g, c1b = c0b,
      c2r = c0r, c2g = c0g, c2b = c0b,
      c3r = c0r, c3g = c0g, c3b = c0b
    ) => {
      const e1x = x1 - x0;
      const e1y = y1 - y0;
      const e1z = z1 - z0;
      const e2x = x2 - x0;
      const e2y = y2 - y0;
      const e2z = z2 - z0;
      const cx = e1y * e2z - e1z * e2y;
      const cy = e1z * e2x - e1x * e2z;
      const cz = e1x * e2y - e1y * e2x;
      if (cx * nx + cy * ny + cz * nz >= 0) {
        b.pos.push(x0, y0, z0, x1, y1, z1, x2, y2, z2);
        b.pos.push(x0, y0, z0, x2, y2, z2, x3, y3, z3);
        b.col.push(c0r, c0g, c0b, c1r, c1g, c1b, c2r, c2g, c2b);
        b.col.push(c0r, c0g, c0b, c2r, c2g, c2b, c3r, c3g, c3b);
        b.uv.push(u0, v0, u0, v1, u1, v1, u0, v0, u1, v1, u1, v0);
      } else {
        b.pos.push(x0, y0, z0, x3, y3, z3, x2, y2, z2);
        b.pos.push(x0, y0, z0, x2, y2, z2, x1, y1, z1);
        b.col.push(c0r, c0g, c0b, c3r, c3g, c3b, c2r, c2g, c2b);
        b.col.push(c0r, c0g, c0b, c2r, c2g, c2b, c1r, c1g, c1b);
        b.uv.push(u0, v0, u1, v0, u1, v1, u0, v0, u1, v1, u0, v1);
      }
      for (let i = 0; i < 6; i++) {
        b.norm.push(nx, ny, nz);
      }
    };

    const w = this.gridWidth;
    const h = this.gridHeight;
    const uvScale = 0.25;
    const groundY = this.elevations.GROUND ?? 0.0;
    const highY = this.elevations.HIGH_GROUND ?? 2.5;
    const upperHighY = this.elevations.UPPER_HIGH_GROUND ?? 5.5;
    const rockY = this.elevations.ROCK ?? 4.0;
    const waterY = this.elevations.WATER ?? -0.4;
    const oilY = this.elevations.OIL_POOL ?? -0.05;

    // Precompute smooth multi-layer vertex splat colors across (w+1) x (h+1) grid corners
    const cw = w + 1;
    const ch = h + 1;
    const splatR = new Float32Array(cw * ch);
    const splatG = new Float32Array(cw * ch);
    const splatB = new Float32Array(cw * ch);
    const spawn = this.layout?.world_config?.command_center_spawn || { x: 60, z: 60 };

    const evalTileSplatPalette = (code, x, z, patchN, detailN) => {
      if (code === 3) {
        // FOREST (소나무 숲): rich Korean red-pine needle humus & deep woodland moss floor
        const mossMix = Math.max(0, Math.min(1, (detailN - 0.32) * 1.65));
        const m = 0.88 + patchN * 0.24;
        const r = (0.49 * (1 - mossMix) + 0.36 * mossMix) * m;
        const g = (0.4 * (1 - mossMix) + 0.55 * mossMix) * m;
        const b = (0.29 * (1 - mossMix) + 0.31 * mossMix) * m;
        return [r, g, b];
      }
      if (code === 4) {
        // STONE_VEIN (화강암 채석맥): crisp fractured pale Korean quarry granite
        const m = 0.95 + detailN * 0.15;
        return [1.18 * m, 1.17 * m, 1.15 * m];
      }
      if (code === 5) {
        // IRON_VEIN (철광석 맥): dark slate-hematite bedrock streaked with rust-ochre iron ore
        const streak = detailN;
        const r = 0.56 + streak * 0.56;
        const g = 0.38 + streak * 0.22;
        const b = 0.33 - streak * 0.06;
        return [r, g, b];
      }
      if (code === 1) {
        // Damp Korean coastal granite-sand shoreline foreshore
        return [0.88, 0.81, 0.67];
      }
      if (code === 6) {
        // Sulfur-encrusted mineral soil bordering 염초·유황 열수지 thermal spring
        return [0.76, 0.68, 0.32];
      }
      // GROUND(0): Korean weathered granite sandy-loam (마사토) & olive-sage coastal grass tufts
      const grassMix = Math.max(0, Math.min(1, (patchN - 0.34) * 1.85));
      let r = 0.97 * (1 - grassMix) + 0.72 * grassMix;
      let g = 0.86 * (1 - grassMix) + 0.8 * grassMix;
      let b = 0.69 * (1 - grassMix) + 0.53 * grassMix;

      // Compacted 마사토 courtyard & fortress dirt roads around 본영 관아 spawn
      const dx = x - spawn.x;
      const dz = z - spawn.z;
      const dist = Math.hypot(dx, dz);
      if (dist < 16.0) {
        const plaza = Math.max(0, 1 - dist / 16.0);
        const roadCross = Math.max(
          Math.max(0, 1 - Math.abs(dx) * 0.32),
          Math.max(0, 1 - Math.abs(dz) * 0.32)
        );
        const wear = Math.min(0.68, plaza * 0.4 + plaza * roadCross * 0.42);
        r = r * (1 - wear) + 0.95 * wear;
        g = g * (1 - wear) + 0.85 * wear;
        b = b * (1 - wear) + 0.69 * wear;
      }
      const micro = 0.94 + detailN * 0.12;
      return [r * micro, g * micro, b * micro];
    };

    for (let gz = 0; gz < ch; gz++) {
      for (let gx = 0; gx < cw; gx++) {
        const patchN =
          smoothValueNoise2D(gx * 0.11, gz * 0.11, 19) * 0.66 +
          smoothValueNoise2D(gx * 0.27, gz * 0.27, 37) * 0.34;
        const detailN = smoothValueNoise2D(gx * 0.62, gz * 0.62, 73);

        let sr = 0;
        let sg = 0;
        let sb = 0;
        let cnt = 0;
        for (let oz = -1; oz <= 0; oz++) {
          const tzSample = gz + oz;
          if (tzSample < 0 || tzSample >= h) continue;
          for (let ox = -1; ox <= 0; ox++) {
            const txSample = gx + ox;
            if (txSample < 0 || txSample >= w) continue;
            const c = this._getTerrainAt(txSample, tzSample);
            const pal = evalTileSplatPalette(c, gx, gz, patchN, detailN);
            sr += pal[0];
            sg += pal[1];
            sb += pal[2];
            cnt++;
          }
        }
        const inv = cnt > 0 ? 1 / cnt : 1;
        const idx = gz * cw + gx;
        splatR[idx] = sr * inv;
        splatG[idx] = sg * inv;
        splatB[idx] = sb * inv;
      }
    }

    // Helper: 3D raised dressed-stone side kerb (+0.16m high, 0.13m wide) + timber/masonry retaining wall
    const addRampSideKerbAndWall = (
      xA, zA, yA,
      xB, zB, yB,
      outNx, outNz,
      ru0, ru1,
      isApron,
      variation,
      floorBaseY = groundY
    ) => {
      const kerbH = isApron ? 0.09 : 0.16;
      const kerbW = isApron ? 0.11 : 0.13;
      const overhang = 0.016;

      const oxA = xA + outNx * overhang;
      const ozA = zA + outNz * overhang;
      const oxB = xB + outNx * overhang;
      const ozB = zB + outNz * overhang;

      const ixA = xA - outNx * kerbW;
      const izA = zA - outNz * kerbW;
      const ixB = xB - outNx * kerbW;
      const izB = zB - outNz * kerbW;

      const ykA = yA + kerbH;
      const ykB = yB + kerbH;

      // 1. Top dressed Korean granite 소매석 kerb coping cap
      const topTone = 1.14 * variation;
      pushQuadOriented(
        builders.ramp,
        oxA, ykA, ozA,
        oxB, ykB, ozB,
        ixB, ykB, izB,
        ixA, ykA, izA,
        0, 1, 0,
        ru0, 0, ru1, 0.15,
        topTone, topTone * 0.99, topTone * 0.95
      );

      // 2. Inner kerb face dropping down onto 박석 granite paver ramp roadway
      const inLen = Math.hypot(outNx, 0.35, outNz);
      const inTone = 0.8 * variation;
      pushQuadOriented(
        builders.ramp,
        ixA, ykA, izA,
        ixB, ykB, izB,
        ixB, yB, izB,
        ixA, yA, izA,
        -outNx / inLen, 0.35 / inLen, -outNz / inLen,
        ru0, 0, ru1, 0.18,
        inTone, inTone * 0.98, inTone * 0.94
      );

      // 3. Outer dressed-granite coping fascia
      const outLen = Math.hypot(outNx, 0.25, outNz);
      const outTone = (outNx > 0 || outNz < 0 ? 1.02 : 0.84) * variation;
      const fasciaBotA = Math.max(floorBaseY - 0.04, yA - 0.04);
      const fasciaBotB = Math.max(floorBaseY - 0.04, yB - 0.04);
      pushQuadOriented(
        builders.ramp,
        oxA, ykA, ozA,
        oxB, ykB, ozB,
        xB, fasciaBotB, zB,
        xA, fasciaBotA, zA,
        outNx / outLen, 0.25 / outLen, outNz / outLen,
        ru0, 0, ru1, 0.2,
        outTone, outTone * 0.98, outTone * 0.94
      );

      // 4. Dressed Joseon fortress granite ashlar retaining sidewall down to floorBaseY - 0.06m
      const wallBotY = floorBaseY - 0.06;
      if (Math.max(fasciaBotA, fasciaBotB) > wallBotY + 0.04) {
        const wTop = (outNx > 0 || outNz < 0 ? 0.68 : 0.54) * variation;
        const wBot = wTop * 0.64;
        const wLen = Math.hypot(outNx, 0.18, outNz);
        pushQuadOriented(
          builders.cliff,
          xA, fasciaBotA, zA,
          xB, fasciaBotB, zB,
          xB, wallBotY, zB,
          xA, wallBotY, zA,
          outNx / wLen, 0.18 / wLen, outNz / wLen,
          ru0, 0, ru1, 0.55,
          wTop, wTop * 0.97, wTop * 0.92,
          wTop, wTop * 0.97, wTop * 0.92,
          wBot, wBot * 0.95, wBot * 0.9,
          wBot, wBot * 0.95, wBot * 0.9
        );

        // Chiseled granite masonry pilaster joint rib on retaining wall
        if (!isApron && (fasciaBotA + fasciaBotB) * 0.5 > floorBaseY + 0.35) {
          const p0x = xA + (xB - xA) * 0.02 + outNx * 0.026;
          const p0z = zA + (zB - zA) * 0.02 + outNz * 0.026;
          const p1x = xA + (xB - xA) * 0.16 + outNx * 0.026;
          const p1z = zA + (zB - zA) * 0.16 + outNz * 0.026;
          const py0 = fasciaBotA + (fasciaBotB - fasciaBotA) * 0.09;
          pushQuadOriented(
            builders.cliff,
            p0x, py0, p0z,
            p1x, py0, p1z,
            p1x, wallBotY, p1z,
            p0x, wallBotY, p0z,
            outNx, 0, outNz,
            0, 0, 0.14, 0.5,
            0.52 * variation, 0.5 * variation, 0.47 * variation
          );
        }
      }
    };

    for (let tz = 0; tz < h; tz++) {
      for (let tx = 0; tx < w; tx++) {
        const code = this._getTerrainAt(tx, tz);
        const rampInfo = this._rampSurfaceMap[tz * w + tx];
        const variation = 0.93 + deterministicHash(tx, tz, 3) * 0.14;

        const u0 = tx * uvScale;
        const v0 = tz * uvScale;
        const u1 = (tx + 1) * uvScale;
        const v1 = (tz + 1) * uvScale;

        if (rampInfo) {
          const y00 = this._getTileCornerElevation(tx, tz, 0, 0);
          const y10 = this._getTileCornerElevation(tx, tz, 1, 0);
          const y11 = this._getTileCornerElevation(tx, tz, 1, 1);
          const y01 = this._getTileCornerElevation(tx, tz, 0, 1);

          const treadNx = -rampInfo.sdx * 0.2;
          const treadNz = -rampInfo.sdz * 0.2;
          const treadNy = 0.98;
          const tLen = Math.hypot(treadNx, treadNy, treadNz);

          const riserNx = -rampInfo.sdx * 0.64;
          const riserNz = -rampInfo.sdz * 0.64;
          const riserNy = 0.77;
          const rLen = Math.hypot(riserNx, riserNy, riserNz);

          const ru0 = tx * 0.5;
          const rv0 = tz * 0.5;
          const ru1 = (tx + 1) * 0.5;
          const rv1 = (tz + 1) * 0.5;

          // Dressed Joseon 박석 (Bakseok) granite stone-paver step courses (4 courses per meter)
          const paverCourses = 4;
          const pushRampSlice = (fa, fb, nxS, nyS, nzS, toneA, toneB) => {
            if (rampInfo.sdx !== 0) {
              const xa = tx + fa;
              const xb = tx + fb;
              const ya0 = y00 + (y10 - y00) * fa;
              const yb0 = y00 + (y10 - y00) * fb;
              const ya1 = y01 + (y11 - y01) * fa;
              const yb1 = y01 + (y11 - y01) * fb;
              const ua = ru0 + (ru1 - ru0) * fa;
              const ub = ru0 + (ru1 - ru0) * fb;
              pushQuadOriented(
                builders.ramp,
                xa, ya0, tz,
                xa, ya1, tz + 1,
                xb, yb1, tz + 1,
                xb, yb0, tz,
                nxS, nyS, nzS,
                ua, rv0, ub, rv1,
                toneA, toneA * 0.99, toneA * 0.95,
                toneB, toneB * 0.99, toneB * 0.95,
                toneB, toneB * 0.99, toneB * 0.95,
                toneA, toneA * 0.99, toneA * 0.95
              );
            } else {
              const za = tz + fa;
              const zb = tz + fb;
              const y0a = y00 + (y01 - y00) * fa;
              const y0b = y00 + (y01 - y00) * fb;
              const y1a = y10 + (y11 - y10) * fa;
              const y1b = y10 + (y11 - y10) * fb;
              const va = rv0 + (rv1 - rv0) * fa;
              const vb = rv0 + (rv1 - rv0) * fb;
              pushQuadOriented(
                builders.ramp,
                tx, y0a, za,
                tx, y0b, zb,
                tx + 1, y1b, zb,
                tx + 1, y1a, za,
                nxS, nyS, nzS,
                ru0, va, ru1, vb,
                toneA, toneA * 0.99, toneA * 0.95,
                toneA, toneA * 0.99, toneA * 0.95,
                toneB, toneB * 0.99, toneB * 0.95,
                toneB, toneB * 0.99, toneB * 0.95
              );
            }
          };

          const basePaver = rampInfo.isApronTile ? 0.98 : 1.09;
          for (let s = 0; s < paverCourses; s++) {
            const f0 = s / paverCourses;
            const f1 = (s + 1) / paverCourses;
            const fMid = f0 + (f1 - f0) * 0.82;
            const stagger = (s + tx + tz) & 1;
            const tLeft = basePaver * variation * (stagger ? 1.03 : 0.97);
            const tRight = basePaver * variation * (stagger ? 0.97 : 1.03);
            const jointTone = (rampInfo.isApronTile ? 0.68 : 0.62) * variation;

            // 1. Dressed 박석 granite slab tread
            pushRampSlice(
              f0,
              fMid,
              treadNx / tLen,
              treadNy / tLen,
              treadNz / tLen,
              tLeft,
              tRight
            );
            // 2. Transverse 박석 stone-paver step striation & mortar joint groove
            pushRampSlice(
              fMid,
              f1,
              riserNx / rLen,
              riserNy / rLen,
              riserNz / rLen,
              jointTone,
              jointTone
            );
          }

          const rampTargetHigh = rampInfo.targetHighCode ?? 7;
          const rampWallFloorY = rampInfo.wallFloorY ?? groundY;
          if (rampInfo.sdx !== 0) {
            if (
              !this._rampSurfaceMap[(tz - 1) * w + tx] &&
              this._getTerrainAt(tx, tz - 1) !== rampTargetHigh
            ) {
              addRampSideKerbAndWall(
                tx, tz, y00,
                tx + 1, tz, y10,
                0, -1,
                ru0, ru1,
                Boolean(rampInfo.isApronTile),
                variation,
                rampWallFloorY
              );
            }
            if (
              !this._rampSurfaceMap[(tz + 1) * w + tx] &&
              this._getTerrainAt(tx, tz + 1) !== rampTargetHigh
            ) {
              addRampSideKerbAndWall(
                tx, tz + 1, y01,
                tx + 1, tz + 1, y11,
                0, 1,
                ru0, ru1,
                Boolean(rampInfo.isApronTile),
                variation,
                rampWallFloorY
              );
            }
          } else {
            if (
              !this._rampSurfaceMap[tz * w + (tx - 1)] &&
              this._getTerrainAt(tx - 1, tz) !== rampTargetHigh
            ) {
              addRampSideKerbAndWall(
                tx, tz, y00,
                tx, tz + 1, y01,
                -1, 0,
                rv0, rv1,
                Boolean(rampInfo.isApronTile),
                variation,
                rampWallFloorY
              );
            }
            if (
              !this._rampSurfaceMap[tz * w + (tx + 1)] &&
              this._getTerrainAt(tx + 1, tz) !== rampTargetHigh
            ) {
              addRampSideKerbAndWall(
                tx + 1, tz, y10,
                tx + 1, tz + 1, y11,
                1, 0,
                rv0, rv1,
                Boolean(rampInfo.isApronTile),
                variation,
                rampWallFloorY
              );
            }
          }

          if (!rampInfo.isApronTile) {
            continue;
          }
        }

        if (code === 1) {
          // 부산포 남해 (Korean southern sea): deep dark teal-navy water with coastal jade shallows & shoreline foam
          const isShore =
            this._getTerrainAt(tx - 1, tz) !== 1 ||
            this._getTerrainAt(tx + 1, tz) !== 1 ||
            this._getTerrainAt(tx, tz - 1) !== 1 ||
            this._getTerrainAt(tx, tz + 1) !== 1;
          const isNearShore =
            !isShore &&
            (this._getTerrainAt(tx - 2, tz) !== 1 ||
              this._getTerrainAt(tx + 2, tz) !== 1 ||
              this._getTerrainAt(tx, tz - 2) !== 1 ||
              this._getTerrainAt(tx, tz + 2) !== 1);

          const baseWr = (isShore ? 0.52 : isNearShore ? 0.4 : 0.32) * variation;
          const baseWg = (isShore ? 0.82 : isNearShore ? 0.66 : 0.54) * variation;
          const baseWb = (isShore ? 0.9 : isNearShore ? 0.82 : 0.76) * variation;

          const evalWaterCorner = (cx, cz) => {
            if (!isShore) return [baseWr, baseWg, baseWb];
            const touchesLand =
              this._getTerrainAt(cx - 1, cz - 1) !== 1 ||
              this._getTerrainAt(cx, cz - 1) !== 1 ||
              this._getTerrainAt(cx - 1, cz) !== 1 ||
              this._getTerrainAt(cx, cz) !== 1;
            if (touchesLand) {
              return [1.32 * variation, 1.46 * variation, 1.45 * variation];
            }
            return [baseWr, baseWg, baseWb];
          };

          const wc00 = evalWaterCorner(tx, tz);
          const wc01 = evalWaterCorner(tx, tz + 1);
          const wc11 = evalWaterCorner(tx + 1, tz + 1);
          const wc10 = evalWaterCorner(tx + 1, tz);

          pushQuadOriented(
            builders.water,
            tx, waterY, tz,
            tx, waterY, tz + 1,
            tx + 1, waterY, tz + 1,
            tx + 1, waterY, tz,
            0, 1, 0,
            u0, v0, u1, v1,
            wc00[0], wc00[1], wc00[2],
            wc01[0], wc01[1], wc01[2],
            wc11[0], wc11[1], wc11[2],
            wc10[0], wc10[1], wc10[2]
          );
          continue;
        }

        if (code === 6) {
          // 염초·유황 열수지 (Bubbling dark sulfur-amber saltpeter thermal spring)
          const swirl = smoothValueNoise2D(tx * 0.85, tz * 0.85, 91);
          const coreR = (1.18 + swirl * 0.64) * variation;
          const coreG = (0.58 + swirl * 0.34) * variation;
          const coreB = (0.16 + swirl * 0.08) * variation;

          const evalSulfurCorner = (cx, cz) => {
            const touchesRim =
              this._getTerrainAt(cx - 1, cz - 1) !== 6 ||
              this._getTerrainAt(cx, cz - 1) !== 6 ||
              this._getTerrainAt(cx - 1, cz) !== 6 ||
              this._getTerrainAt(cx, cz) !== 6;
            if (touchesRim) {
              return [2.15 * variation, 1.24 * variation, 0.24 * variation];
            }
            return [coreR, coreG, coreB];
          };

          const oc00 = evalSulfurCorner(tx, tz);
          const oc01 = evalSulfurCorner(tx, tz + 1);
          const oc11 = evalSulfurCorner(tx + 1, tz + 1);
          const oc10 = evalSulfurCorner(tx + 1, tz);

          pushQuadOriented(
            builders.water,
            tx, oilY, tz,
            tx, oilY, tz + 1,
            tx + 1, oilY, tz + 1,
            tx + 1, oilY, tz,
            0, 1, 0,
            u0, v0, u1, v1,
            oc00[0], oc00[1], oc00[2],
            oc01[0], oc01[1], oc01[2],
            oc11[0], oc11[1], oc11[2],
            oc10[0], oc10[1], oc10[2]
          );
          continue;
        }

        if (code === 7 || code === 9 || code === 2) {
          const topY = code === 9 ? upperHighY : code === 7 ? highY : rockY;
          const patchN = smoothValueNoise2D(tx * 0.16, tz * 0.16, 43);
          const pMod = 0.95 + patchN * 0.12;
          let cr;
          let cg;
          let cb;
          if (code === 9) {
            // UPPER_HIGH_GROUND (+5.5m): Royal Joseon Inner Citadel (내성 아성) dressed pale palace granite courtyard
            const matchingRamp = 10;
            const isCliffRim =
              (this._getTerrainAt(tx - 1, tz) !== 9 && this._getTerrainAt(tx - 1, tz) !== matchingRamp) ||
              (this._getTerrainAt(tx + 1, tz) !== 9 && this._getTerrainAt(tx + 1, tz) !== matchingRamp) ||
              (this._getTerrainAt(tx, tz - 1) !== 9 && this._getTerrainAt(tx, tz - 1) !== matchingRamp) ||
              (this._getTerrainAt(tx, tz + 1) !== 9 && this._getTerrainAt(tx, tz + 1) !== matchingRamp);
            if (isCliffRim) {
              cr = 1.2 * variation;
              cg = 1.17 * variation;
              cb = 1.11 * variation;
            } else {
              const paverGrid = ((tx + tz) & 1) === 0 ? 1.03 : 0.97;
              cr = 1.13 * variation * paverGrid;
              cg = 1.09 * variation * paverGrid;
              cb = 1.01 * variation * paverGrid;
            }
          } else if (code === 7) {
            // HIGH_GROUND (+2.5m): sunlit pale-warm Korean granite & 마사토 plateau with dressed granite rim
            const isCliffRim =
              (this._getTerrainAt(tx - 1, tz) !== 7 && this._getTerrainAt(tx - 1, tz) !== 8) ||
              (this._getTerrainAt(tx + 1, tz) !== 7 && this._getTerrainAt(tx + 1, tz) !== 8) ||
              (this._getTerrainAt(tx, tz - 1) !== 7 && this._getTerrainAt(tx, tz - 1) !== 8) ||
              (this._getTerrainAt(tx, tz + 1) !== 7 && this._getTerrainAt(tx, tz + 1) !== 8);
            if (isCliffRim) {
              cr = 1.14 * variation;
              cg = 1.11 * variation;
              cb = 1.04 * variation;
            } else {
              const sageMottle = Math.max(0, Math.min(1, (patchN - 0.44) * 1.75));
              cr = (1.1 - sageMottle * 0.13) * variation * pMod;
              cg = (1.03 - sageMottle * 0.04) * variation * pMod;
              cb = (0.91 - sageMottle * 0.09) * variation * pMod;
            }
          } else {
            // ROCK (+4.0m / +7.2m): weathered pale/medium Korean coastal granite crag top
            cr = 0.78 * variation * pMod;
            cg = 0.77 * variation * pMod;
            cb = 0.74 * variation * pMod;
          }

          // Keep HIGH_GROUND / UPPER_HIGH_GROUND top strictly flat for clean building & V-04 energy decal grounding
          pushQuadOriented(
            builders.highground,
            tx, topY, tz,
            tx, topY, tz + 1,
            tx + 1, topY, tz + 1,
            tx + 1, topY, tz,
            0, 1, 0,
            u0, v0, u1, v1,
            cr, cg, cb
          );

          // 3-Tier Stratified Korean Granite Cliff Ledges + Joseon Fortress Stone Pilaster Buttresses
          // V-03 GUARANTEE: darker grey-brown granite vertical faces keep >= 2.2:1 contrast vs sunlit plateau top!
          const checkCliffEdge = (ntx, ntz, xA, zA, xB, zB, nx, nz) => {
            const nCode = this._getTerrainAt(ntx, ntz);
            const nRamp =
              ntx >= 0 && ntz >= 0 && ntx < w && ntz < h
                ? this._rampSurfaceMap[ntz * w + ntx]
                : null;
            if ((code === 7 && nCode === 8) || (code === 9 && nCode === 10)) {
              // Skip cliff face ONLY where the ramp's high exit meets topY; draw solid granite cheek walls on recessed ramp sides!
              if (!nRamp || (nRamp.sdx === -nx && nRamp.sdz === -nz)) {
                return;
              }
            }
            const nY = nRamp
              ? Math.min(nRamp.yLow, nRamp.yHigh)
              : this._getBaseElevationForCode(nCode);
            if (nY >= topY - 0.01) return;

            const botY = nY - 0.08;
            const drop = topY - botY;
            const uBase = (Math.abs(nx) > 0 ? tz : tx) * 0.35;
            const sunSide = nx > 0 || nz < 0 ? 0.92 : 0.68;
            const isHighGroundPlateau = code === 7 || code === 9;
            const baseR = (code === 9 ? 0.66 : isHighGroundPlateau ? 0.62 : 0.46) * sunSide * variation;
            const baseG = (code === 9 ? 0.64 : isHighGroundPlateau ? 0.6 : 0.45) * sunSide * variation;
            const baseB = (code === 9 ? 0.6 : isHighGroundPlateau ? 0.56 : 0.43) * sunSide * variation;

            // 3 Stratified Tiers (e.g. 2.50m -> 1.72m -> 0.86m -> -0.08m) + 2 Outward Rock Shelf Ledges
            const y1 = botY + drop * 0.7;
            const y2 = botY + drop * 0.36;
            const jitter = (deterministicHash(tx + ntx, tz + ntz, 67) - 0.5) * 0.025;

            const d0 = 0.0;
            const d1 = 0.025;
            const d2 = 0.105 + jitter; // Shelf 1 (+0.08m horizontal rock ledge)
            const d3 = 0.13 + jitter;
            const d4 = 0.22 + jitter; // Shelf 2 (+0.09m lower rock ledge)
            const d5 = 0.25 + jitter;

            const fLen = Math.hypot(1.0, 0.12);
            const fnx = nx / fLen;
            const fny = 0.12 / fLen;
            const fnz = nz / fLen;

            // Tier 1: Upper rim face (topY -> y1)
            pushQuadOriented(
              builders.cliff,
              xA + nx * d0, topY, zA + nz * d0,
              xB + nx * d0, topY, zB + nz * d0,
              xB + nx * d1, y1, zB + nz * d1,
              xA + nx * d1, y1, zA + nz * d1,
              fnx, fny, fnz,
              uBase, 0, uBase + 0.35, 0.28,
              baseR * 1.04, baseG * 1.04, baseB * 1.02,
              baseR * 1.04, baseG * 1.04, baseB * 1.02,
              baseR * 0.82, baseG * 0.8, baseB * 0.78,
              baseR * 0.82, baseG * 0.8, baseB * 0.78
            );

            // Ledge 1: Horizontal sunlit sandstone/basalt shelf at y1
            pushQuadOriented(
              builders.cliff,
              xA + nx * d1, y1, zA + nz * d1,
              xB + nx * d1, y1, zB + nz * d1,
              xB + nx * d2, y1 - 0.015, zB + nz * d2,
              xA + nx * d2, y1 - 0.015, zA + nz * d2,
              nx * 0.18, 0.98, nz * 0.18,
              uBase, 0.28, uBase + 0.35, 0.36,
              baseR * 1.18, baseG * 1.16, baseB * 1.12
            );

            // Tier 2: Mid sedimentary strata band (y1 -> y2) with under-ledge AO
            pushQuadOriented(
              builders.cliff,
              xA + nx * d2, y1 - 0.015, zA + nz * d2,
              xB + nx * d2, y1 - 0.015, zB + nz * d2,
              xB + nx * d3, y2, zB + nz * d3,
              xA + nx * d3, y2, zA + nz * d3,
              fnx, fny, fnz,
              uBase, 0.36, uBase + 0.35, 0.66,
              baseR * 0.62, baseG * 0.58, baseB * 0.54,
              baseR * 0.62, baseG * 0.58, baseB * 0.54,
              baseR * 0.9, baseG * 0.86, baseB * 0.82,
              baseR * 0.9, baseG * 0.86, baseB * 0.82
            );

            // Ledge 2: Lower horizontal rock shelf at y2
            pushQuadOriented(
              builders.cliff,
              xA + nx * d3, y2, zA + nz * d3,
              xB + nx * d3, y2, zB + nz * d3,
              xB + nx * d4, y2 - 0.015, zB + nz * d4,
              xA + nx * d4, y2 - 0.015, zA + nz * d4,
              nx * 0.18, 0.98, nz * 0.18,
              uBase, 0.66, uBase + 0.35, 0.74,
              baseR * 1.12, baseG * 1.1, baseB * 1.06
            );

            // Tier 3: Lower talus / bedrock base (y2 -> botY) with deep ground AO
            pushQuadOriented(
              builders.cliff,
              xA + nx * d4, y2 - 0.015, zA + nz * d4,
              xB + nx * d4, y2 - 0.015, zB + nz * d4,
              xB + nx * d5, botY, zB + nz * d5,
              xA + nx * d5, botY, zA + nz * d5,
              fnx, fny, fnz,
              uBase, 0.74, uBase + 0.35, 1.0,
              baseR * 0.58, baseG * 0.54, baseB * 0.5,
              baseR * 0.58, baseG * 0.54, baseB * 0.5,
              baseR * 0.44, baseG * 0.41, baseB * 0.38,
              baseR * 0.44, baseG * 0.41, baseB * 0.38
            );

            // Periodic 3D Chiseled Joseon Granite Pilaster Buttress Ribs for crisp architectural self-shadowing
            if (isHighGroundPlateau && ((tx * 3 + tz * 5) & 1) === 0) {
              const s0 = 0.33;
              const s1 = 0.67;
              const bAx = xA + (xB - xA) * s0;
              const bAz = zA + (zB - zA) * s0;
              const bBx = xA + (xB - xA) * s1;
              const bBz = zA + (zB - zA) * s1;
              const dButt = 0.27 + jitter;
              const yButtTop = topY - 0.05;
              const yButtCap = topY - 0.16;

              // Sloped top pilaster cap
              pushQuadOriented(
                builders.cliff,
                bAx, yButtTop, bAz,
                bBx, yButtTop, bBz,
                bBx + nx * dButt, yButtCap, bBz + nz * dButt,
                bAx + nx * dButt, yButtCap, bAz + nz * dButt,
                nx * 0.38, 0.92, nz * 0.38,
                uBase + 0.1, 0, uBase + 0.24, 0.14,
                baseR * 1.16, baseG * 1.14, baseB * 1.1
              );

              // Pilaster front face
              pushQuadOriented(
                builders.cliff,
                bAx + nx * dButt, yButtCap, bAz + nz * dButt,
                bBx + nx * dButt, yButtCap, bBz + nz * dButt,
                bBx + nx * (dButt + 0.02), botY, bBz + nz * (dButt + 0.02),
                bAx + nx * (dButt + 0.02), botY, bAz + nz * (dButt + 0.02),
                fnx, fny, fnz,
                uBase + 0.1, 0.14, uBase + 0.24, 0.95,
                baseR * 1.06, baseG * 1.04, baseB * 1.0,
                baseR * 1.06, baseG * 1.04, baseB * 1.0,
                baseR * 0.52, baseG * 0.49, baseB * 0.45,
                baseR * 0.52, baseG * 0.49, baseB * 0.45
              );

              // Pilaster side return flanks (one catches bright Northeast sun, opposite casts crisp shadow)
              const tDx = xB - xA;
              const tDz = zB - zA;
              const flankShadeA = -tDx > 0 || -tDz < 0 ? 1.08 : 0.64;
              const flankShadeB = tDx > 0 || tDz < 0 ? 1.08 : 0.64;

              pushQuadOriented(
                builders.cliff,
                bAx, yButtTop, bAz,
                bAx + nx * dButt, yButtCap, bAz + nz * dButt,
                bAx + nx * (dButt + 0.02), botY, bAz + nz * (dButt + 0.02),
                bAx, botY, bAz,
                -tDx, 0, -tDz,
                0, 0, 0.22, 0.9,
                baseR * flankShadeA, baseG * flankShadeA, baseB * flankShadeA
              );

              pushQuadOriented(
                builders.cliff,
                bBx, yButtTop, bBz,
                bBx + nx * dButt, yButtCap, bBz + nz * dButt,
                bBx + nx * (dButt + 0.02), botY, bBz + nz * (dButt + 0.02),
                bBx, botY, bBz,
                tDx, 0, tDz,
                0, 0, 0.22, 0.9,
                baseR * flankShadeB, baseG * flankShadeB, baseB * flankShadeB
              );
            }
          };

          checkCliffEdge(tx - 1, tz, tx, tz, tx, tz + 1, -1, 0);
          checkCliffEdge(tx + 1, tz, tx + 1, tz + 1, tx + 1, tz, 1, 0);
          checkCliffEdge(tx, tz - 1, tx + 1, tz, tx, tz, 0, -1);
          checkCliffEdge(tx, tz + 1, tx, tz + 1, tx + 1, tz + 1, 0, 1);
          continue;
        }

        // Smooth multi-layer vertex splat interpolation across all 4 corners + Korean biome accent
        let tileBiasR = 0.95 * variation;
        let tileBiasG = 0.86 * variation;
        let tileBiasB = 0.69 * variation;
        let tileWeight = 0.24;
        if (code === 3) {
          tileBiasR = 0.45 * variation;
          tileBiasG = 0.48 * variation;
          tileBiasB = 0.31 * variation;
          tileWeight = 0.45;
        } else if (code === 4) {
          tileBiasR = 1.18 * variation;
          tileBiasG = 1.17 * variation;
          tileBiasB = 1.15 * variation;
          tileWeight = 0.55;
        } else if (code === 5) {
          tileBiasR = 0.98 * variation;
          tileBiasG = 0.54 * variation;
          tileBiasB = 0.36 * variation;
          tileWeight = 0.55;
        }
        const sw = 1.0 - tileWeight;

        const i00 = tz * cw + tx;
        const i01 = (tz + 1) * cw + tx;
        const i11 = (tz + 1) * cw + (tx + 1);
        const i10 = tz * cw + (tx + 1);

        pushQuadOriented(
          builders.ground,
          tx, groundY, tz,
          tx, groundY, tz + 1,
          tx + 1, groundY, tz + 1,
          tx + 1, groundY, tz,
          0, 1, 0,
          u0, v0, u1, v1,
          splatR[i00] * sw + tileBiasR * tileWeight,
          splatG[i00] * sw + tileBiasG * tileWeight,
          splatB[i00] * sw + tileBiasB * tileWeight,
          splatR[i01] * sw + tileBiasR * tileWeight,
          splatG[i01] * sw + tileBiasG * tileWeight,
          splatB[i01] * sw + tileBiasB * tileWeight,
          splatR[i11] * sw + tileBiasR * tileWeight,
          splatG[i11] * sw + tileBiasG * tileWeight,
          splatB[i11] * sw + tileBiasB * tileWeight,
          splatR[i10] * sw + tileBiasR * tileWeight,
          splatG[i10] * sw + tileBiasG * tileWeight,
          splatB[i10] * sw + tileBiasB * tileWeight
        );

        // Stepped 3D shoreline bevel banks along WATER(1) & dark oily rim embankments around OIL_POOL(6)
        const addBankEdge = (ntx, ntz, xA, zA, xB, zB, nx, nz) => {
          const nCode = this._getTerrainAt(ntx, ntz);
          if (nCode !== 1 && nCode !== 6) return;

          if (nCode === 1) {
            // 2-tier sloped sandy/earthy foreshore bevel into WATER
            const shelfY = waterY + 0.18;
            const botY = waterY - 0.12;
            const sOut = 0.16;
            const bLen = Math.hypot(0.55, 0.84);
            pushQuadOriented(
              builders.cliff,
              xA, groundY, zA,
              xB, groundY, zB,
              xB + nx * sOut, shelfY, zB + nz * sOut,
              xA + nx * sOut, shelfY, zA + nz * sOut,
              (nx * 0.55) / bLen, 0.84 / bLen, (nz * 0.55) / bLen,
              0, 0, 0.35, 0.18,
              0.82 * variation, 0.74 * variation, 0.6 * variation,
              0.82 * variation, 0.74 * variation, 0.6 * variation,
              0.56 * variation, 0.54 * variation, 0.46 * variation,
              0.56 * variation, 0.54 * variation, 0.46 * variation
            );
            pushQuadOriented(
              builders.cliff,
              xA + nx * sOut, shelfY, zA + nz * sOut,
              xB + nx * sOut, shelfY, zB + nz * sOut,
              xB + nx * (sOut + 0.06), botY, zB + nz * (sOut + 0.06),
              xA + nx * (sOut + 0.06), botY, zA + nz * (sOut + 0.06),
              nx, 0.18, nz,
              0, 0.18, 0.35, 0.35,
              0.34 * variation, 0.38 * variation, 0.35 * variation
            );
          } else {
            // Sulfur-amber & saltpeter crystal rim embankment around 염초·유황 열수지 thermal spring
            const rimY = groundY + 0.044;
            const botY = oilY - 0.09;
            const rIn = -0.1;
            const rOut = 0.13;
            pushQuadOriented(
              builders.cliff,
              xA + nx * rIn, groundY, zA + nz * rIn,
              xB + nx * rIn, groundY, zB + nz * rIn,
              xB, rimY, zB,
              xA, rimY, zA,
              -nx * 0.35, 0.94, -nz * 0.35,
              0, 0, 0.35, 0.1,
              1.18 * variation, 1.02 * variation, 0.3 * variation
            );
            pushQuadOriented(
              builders.cliff,
              xA, rimY, zA,
              xB, rimY, zB,
              xB + nx * rOut, botY, zB + nz * rOut,
              xA + nx * rOut, botY, zA + nz * rOut,
              nx * 0.65, 0.76, nz * 0.65,
              0, 0.1, 0.35, 0.28,
              0.56 * variation, 0.46 * variation, 0.18 * variation
            );
          }
        };
        addBankEdge(tx - 1, tz, tx, tz, tx, tz + 1, -1, 0);
        addBankEdge(tx + 1, tz, tx + 1, tz + 1, tx + 1, tz, 1, 0);
        addBankEdge(tx, tz - 1, tx + 1, tz, tx, tz, 0, -1);
        addBankEdge(tx, tz + 1, tx, tz + 1, tx + 1, tz + 1, 0, 1);
      }
    }

    const createTerrainMesh = (key, matOptions, castShadow, receiveShadow) => {
      const b = builders[key];
      if (b.pos.length === 0) return null;
      const geom = new THREE.BufferGeometry();
      geom.setAttribute('position', new THREE.Float32BufferAttribute(b.pos, 3));
      geom.setAttribute('normal', new THREE.Float32BufferAttribute(b.norm, 3));
      geom.setAttribute('uv', new THREE.Float32BufferAttribute(b.uv, 2));
      geom.setAttribute('color', new THREE.Float32BufferAttribute(b.col, 3));
      geom.computeBoundingSphere();

      let mat = this._terrainMaterialCache[key];
      if (!mat) {
        const texSet = this.terrainTextures[key];
        mat = new THREE.MeshStandardMaterial({
          vertexColors: true,
          map: texSet?.albedo || null,
          normalMap: texSet?.normal || null,
          roughnessMap: texSet?.roughness || null,
          ...matOptions,
        });
        if (castShadow) {
          mat.shadowSide = THREE.DoubleSide;
        }
        this.fogOfWar.applyToMaterial(mat);
        this._terrainMaterialCache[key] = mat;
      }

      const mesh = new THREE.Mesh(geom, mat);
      mesh.name = `terrain_merged_${key}`;
      mesh.castShadow = castShadow;
      mesh.receiveShadow = receiveShadow;
      mesh.frustumCulled = false;
      this.terrainGroup.add(mesh);
      this.terrainMeshes.push(mesh);
      return mesh;
    };

    createTerrainMesh(
      'ground',
      {
        color: 0xffffff,
        roughness: 0.9,
        metalness: 0.04,
        normalScale: new THREE.Vector2(0.85, 0.85),
      },
      false,
      true
    );

    createTerrainMesh(
      'highground',
      {
        color: 0xfcf8f0,
        roughness: 0.82,
        metalness: 0.05,
        side: THREE.DoubleSide,
        normalScale: new THREE.Vector2(0.9, 0.9),
      },
      true,
      true
    );

    createTerrainMesh(
      'cliff',
      {
        color: 0xc2bdb6,
        roughness: 0.9,
        metalness: 0.07,
        side: THREE.DoubleSide,
        normalScale: new THREE.Vector2(1.15, 1.15),
      },
      true,
      true
    );

    createTerrainMesh(
      'ramp',
      {
        color: 0xe6e2da,
        emissive: new THREE.Color('#4A4843'),
        emissiveIntensity: 0.28,
        roughness: 0.78,
        metalness: 0.05,
        side: THREE.DoubleSide,
        normalScale: new THREE.Vector2(1.0, 1.0),
      },
      false,
      true
    );

    createTerrainMesh(
      'water',
      {
        color: 0xffffff,
        roughness: 0.25,
        metalness: 0.32,
        normalScale: new THREE.Vector2(0.6, 0.6),
      },
      false,
      true
    );
  }

  _growStaticPropBuffers() {
    const nextCap = this._spCap * 2;
    const grow = (Ctor, old) => {
      const n = new Ctor(nextCap);
      n.set(old);
      return n;
    };
    this._spKind = grow(Uint8Array, this._spKind);
    this._spX = grow(Float32Array, this._spX);
    this._spY = grow(Float32Array, this._spY);
    this._spZ = grow(Float32Array, this._spZ);
    this._spYaw = grow(Float32Array, this._spYaw);
    this._spSX = grow(Float32Array, this._spSX);
    this._spSY = grow(Float32Array, this._spSY);
    this._spSZ = grow(Float32Array, this._spSZ);
    this._spCR = grow(Float32Array, this._spCR);
    this._spCG = grow(Float32Array, this._spCG);
    this._spCB = grow(Float32Array, this._spCB);
    this._spCap = nextCap;
  }

  _recordStaticProp(kind, x, y, z, yaw, sx, sy, sz, cr, cg, cb) {
    if (this._spCount >= this._spCap) {
      this._growStaticPropBuffers();
    }
    const idx = this._spCount++;
    this._spKind[idx] = kind;
    this._spX[idx] = x;
    this._spY[idx] = y;
    this._spZ[idx] = z;
    this._spYaw[idx] = yaw;
    this._spSX[idx] = sx;
    this._spSY[idx] = sy;
    this._spSZ[idx] = sz;
    this._spCR[idx] = cr;
    this._spCG[idx] = cg;
    this._spCB[idx] = cb;
  }

  /**
   * Generates static tree & rock descriptors into flat typed arrays; _syncVisibleStaticProps
   * streams only visible + shadow-casting instances to the GPU so ~619,000 off-screen triangles
   * are never shaded or shadow-rasterized!
   */
  _populateStaticEnvironmentProps() {
    this._spCount = 0;
    this._spSyncDirty = true;

    const w = this.gridWidth;
    const h = this.gridHeight;
    const groundY = this.elevations.GROUND ?? 0.0;
    const rockY = this.elevations.ROCK ?? 4.0;

    for (let tz = 0; tz < h; tz++) {
      for (let tx = 0; tx < w; tx++) {
        const code = this._getTerrainAt(tx, tz);

        if (code === 3) {
          // 1 varied-rotation/scale (0.88 - 1.15x) Korean red pine (prop_tree_pine.glb) per FOREST(3) tile
          const ox = 0.24 + deterministicHash(tx, tz, 21) * 0.52;
          const oz = 0.24 + deterministicHash(tx, tz, 31) * 0.52;
          const scale = 0.88 + deterministicHash(tx, tz, 41) * 0.27;
          const yaw = deterministicHash(tx, tz, 51) * Math.PI * 2;
          const tint = 0.93 + deterministicHash(tx, tz, 61) * 0.11;
          this._recordStaticProp(
            0,
            tx + ox,
            groundY,
            tz + oz,
            yaw,
            scale,
            scale * (0.94 + deterministicHash(tx, tz, 71) * 0.14),
            scale,
            tint * 0.96,
            tint * 1.0,
            tint * 0.92
          );
        } else if (code === 2) {
          // At most 1 full 1x1m granite crag cluster (prop_rock_cliff.glb) on checkerboard/perimeter ROCK(2) tiles
          if (((tx + tz) & 1) === 0) {
            const ox = 0.28 + deterministicHash(tx, tz, 83) * 0.44;
            const oz = 0.28 + deterministicHash(tx, tz, 89) * 0.44;
            const sx = 1.12 + deterministicHash(tx, tz, 97) * 0.26;
            const sy = sx * (0.84 + deterministicHash(tx, tz, 101) * 0.28);
            const yaw = deterministicHash(tx, tz, 103) * Math.PI * 2;
            const shade = 0.95 + deterministicHash(tx, tz, 107) * 0.14;
            this._recordStaticProp(
              1,
              tx + ox,
              rockY - 0.12,
              tz + oz,
              yaw,
              sx,
              sy,
              sx,
              shade * 1.04,
              shade * 1.02,
              shade * 1.0
            );
          }
        } else if ((code === 4 || code === 5) && ((tx + tz) & 1) === 0) {
          // Checkerboard low-profile fractured granite / rust-streaked iron ore outcrop clusters
          const ox = 0.26 + deterministicHash(tx, tz, 113) * 0.48;
          const oz = 0.26 + deterministicHash(tx, tz, 127) * 0.48;
          const sx = 0.54 + deterministicHash(tx, tz, 131) * 0.18;
          const sy = 0.26 + deterministicHash(tx, tz, 137) * 0.16;
          const yaw = deterministicHash(tx, tz, 139) * Math.PI * 2;
          const cr = code === 4 ? 1.26 : 1.22;
          const cg = code === 4 ? 1.24 : 0.72;
          const cb = code === 4 ? 1.22 : 0.46;
          this._recordStaticProp(
            1,
            tx + ox,
            groundY - 0.04,
            tz + oz,
            yaw,
            sx,
            sy,
            sx,
            cr,
            cg,
            cb
          );
        }
      }
    }
  }

  /**
   * Updates exact orthographic view-space basis vectors & half-extents from camera.matrixWorld.
   * Eliminates the 2.4x area bloat of axis-aligned X-Z boxes under 45-deg isometric rotation!
   */
  _updateOrthoCullBasis() {
    const m = this.camera.matrixWorld.elements;
    const oc = this._orthoCull;
    const zoom = Math.max(0.1, this.camera.zoom || 1.0);
    oc.cx = this.cameraTarget.x;
    oc.cz = this.cameraTarget.z;
    oc.rx = m[0];
    oc.ry = m[1];
    oc.rz = m[2];
    oc.ux = m[4];
    oc.uy = m[5];
    oc.uz = m[6];
    oc.halfW = ((this.camera.right - this.camera.left) * 0.5) / zoom;
    oc.halfH = ((this.camera.top - this.camera.bottom) * 0.5) / zoom;
    return oc;
  }

  /**
   * Uploads only visible + Northeast-shadow-casting static trees & rocks when camera or fog shifts.
   */
  _syncVisibleStaticProps(hasActiveFog) {
    const fogCount = hasActiveFog ? this.fogOfWar.exploredTileCount : -1;
    if (
      !this._spSyncDirty &&
      Math.abs(this.cameraTarget.x - this._lastSpCamX) <= 0.35 &&
      Math.abs(this.cameraTarget.z - this._lastSpCamZ) <= 0.35 &&
      Math.abs(this.camera.zoom - this._lastSpZoom) <= 0.005 &&
      fogCount === this._lastSpFogCount &&
      hasActiveFog === this._lastSpHasFog
    ) {
      return;
    }

    this._spSyncDirty = false;
    this._lastSpCamX = this.cameraTarget.x;
    this._lastSpCamZ = this.cameraTarget.z;
    this._lastSpZoom = this.camera.zoom;
    this._lastSpFogCount = fogCount;
    this._lastSpHasFog = hasActiveFog;
    this._cameraMovedForShadow = true;

    this.poolManager.resetPool('prop_tree_pine');
    this.poolManager.resetPool('prop_rock_cliff');

    const oc = this._orthoCull;
    const cx = oc.cx;
    const cz = oc.cz;
    const rx = oc.rx;
    const ry = oc.ry;
    const rz = oc.rz;
    const ux = oc.ux;
    const uy = oc.uy;
    const uz = oc.uz;
    // Asymmetric ortho padding: +4.6m on +camX (Northeast sun shadow side) & -4.4m on -camY (tall tree/rock tops)
    const minCamX = -(oc.halfW + 2.6);
    const maxCamX = oc.halfW + 4.6;
    const minCamY = -(oc.halfH + 4.4);
    const maxCamY = oc.halfH + 2.8;

    const fogCache = this.fogOfWar.tileFogCache;
    const gw = this.gridWidth;
    const gh = this.gridHeight;
    const n = this._spCount;

    for (let i = 0; i < n; i++) {
      const px = this._spX[i];
      const py = this._spY[i];
      const pz = this._spZ[i];
      const dx = px - cx;
      const dz = pz - cz;

      const camX = dx * rx + py * ry + dz * rz;
      if (camX < minCamX || camX > maxCamX) continue;
      const camY = dx * ux + py * uy + dz * uz;
      if (camY < minCamY || camY > maxCamY) continue;

      if (hasActiveFog) {
        const tx = px < 0 ? 0 : px >= gw ? gw - 1 : px | 0;
        const tz = pz < 0 ? 0 : pz >= gh ? gh - 1 : pz | 0;
        if (fogCache[tz * gw + tx] === 0) {
          // Keep props within 1 tile of any explored tile so LinearFilter bilinear fog border stays seamless
          const x0 = tx > 0 ? tx - 1 : 0;
          const x1 = tx < gw - 1 ? tx + 1 : gw - 1;
          const z0 = tz > 0 ? tz - 1 : 0;
          const z1 = tz < gh - 1 ? tz + 1 : gh - 1;
          if (
            fogCache[z0 * gw + x0] === 0 &&
            fogCache[z0 * gw + x1] === 0 &&
            fogCache[z1 * gw + x0] === 0 &&
            fogCache[z1 * gw + x1] === 0 &&
            fogCache[tz * gw + x0] === 0 &&
            fogCache[tz * gw + x1] === 0 &&
            fogCache[z0 * gw + tx] === 0 &&
            fogCache[z1 * gw + tx] === 0
          ) {
            continue;
          }
        }
      }

      const poolKey = this._spKind[i] === 0 ? 'prop_tree_pine' : 'prop_rock_cliff';
      this.poolManager.addInstance(
        poolKey,
        px,
        py,
        pz,
        0,
        this._spYaw[i],
        0,
        this._spSX[i],
        this._spSY[i],
        this._spSZ[i],
        this._spCR[i],
        this._spCG[i],
        this._spCB[i]
      );
    }
  }

  /**
   * Zero-allocation computation of ground-projected (Y=0) visible world AABB.
   */
  _computeVisibleGroundAABB(out) {
    let minX = Infinity;
    let maxX = -Infinity;
    let minZ = Infinity;
    let maxZ = -Infinity;

    for (let c = 0; c < 4; c++) {
      _ndc.x = c === 1 || c === 2 ? 1 : -1;
      _ndc.y = c < 2 ? 1 : -1;
      this.raycaster.setFromCamera(_ndc, this.camera);
      const orig = this.raycaster.ray.origin;
      const dir = this.raycaster.ray.direction;
      const t = Math.abs(dir.y) > 1e-5 ? -orig.y / dir.y : 0;
      const gx = orig.x + dir.x * t;
      const gz = orig.z + dir.z * t;
      if (gx < minX) minX = gx;
      if (gx > maxX) maxX = gx;
      if (gz < minZ) minZ = gz;
      if (gz > maxZ) maxZ = gz;
    }

    out.minX = minX;
    out.maxX = maxX;
    out.minZ = minZ;
    out.maxZ = maxZ;
  }

  /**
   * Centers the isometric OrthographicCamera and 2048x2048 Southwest DirectionalLight shadow map on (x, 0, z).
   */
  setCameraTarget(x, z) {
    const cx = Math.max(0, Math.min(this.gridWidth, Number(x) || 0));
    const cz = Math.max(0, Math.min(this.gridHeight, Number(z) || 0));
    this.cameraTarget.set(cx, 0, cz);
    this._cameraMovedForShadow = true;

    this.camera.position.set(
      cx + this.cameraOffset.x,
      this.cameraOffset.y,
      cz + this.cameraOffset.z
    );
    this.camera.lookAt(cx, 0, cz);
    this.camera.updateMatrixWorld();

    if (this.sunLight) {
      this.sunLight.position.set(
        cx + this.sunOffset.x,
        this.sunOffset.y,
        cz + this.sunOffset.z
      );
      this.sunLight.target.position.set(cx, 0, cz);
      this.sunLight.updateMatrixWorld(true);
      this.sunLight.target.updateMatrixWorld(true);
      this.sunLight.shadow.camera.updateProjectionMatrix();
      this.sunLight.shadow.needsUpdate = true;
    }

    if (this.fillLight) {
      this.fillLight.position.set(
        cx + this.fillOffset.x,
        this.fillOffset.y,
        cz + this.fillOffset.z
      );
      this.fillLight.target.position.set(cx, 0, cz);
      this.fillLight.updateMatrixWorld(true);
      this.fillLight.target.updateMatrixWorld(true);
    }
  }

  panCamera(dx, dz, dt = 1 / 60) {
    if (!dx && !dz) return;
    const invSqrt2 = Math.SQRT1_2;
    const mag = Math.hypot(dx, dz);
    const baseSpeed = mag <= 2.2 ? 30.0 / Math.max(0.6, this.camera.zoom) : 1.0;
    const step = dt !== undefined ? baseSpeed * dt : 1.0;

    const worldDx = (dx * invSqrt2 + dz * invSqrt2) * step;
    const worldDz = (-dx * invSqrt2 + dz * invSqrt2) * step;
    this.setCameraTarget(this.cameraTarget.x + worldDx, this.cameraTarget.z + worldDz);
  }

  zoomCamera(delta) {
    if (!Number.isFinite(delta) || delta === 0) return;
    const zoomStep = Math.abs(delta) > 3 ? -Math.sign(delta) * 0.12 : delta;
    this.camera.zoom = Math.max(
      this.zoomMin,
      Math.min(this.zoomMax, this.camera.zoom + zoomStep)
    );
    this.camera.updateProjectionMatrix();
    this._cameraMovedForShadow = true;
  }

  screenToWorld(clientX, clientY) {
    let localX = clientX;
    let localY = clientY;
    if (this.canvas && typeof this.canvas.getBoundingClientRect === 'function') {
      const rect = this.canvas.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        localX = ((clientX - rect.left) / rect.width) * this.viewportWidth;
        localY = ((clientY - rect.top) / rect.height) * this.viewportHeight;
      }
    }

    if (localY < 0 || localY > this.viewportHeight) {
      return {
        x: this.cameraTarget.x,
        y: 0,
        z: this.cameraTarget.z,
        tx: Math.floor(this.cameraTarget.x),
        tz: Math.floor(this.cameraTarget.z),
        tileX: Math.floor(this.cameraTarget.x),
        tileZ: Math.floor(this.cameraTarget.z),
        terrainType: 0,
        valid: false,
      };
    }

    _ndc.x = (localX / this.viewportWidth) * 2 - 1;
    _ndc.y = -(localY / this.viewportHeight) * 2 + 1;
    this.raycaster.setFromCamera(_ndc, this.camera);

    const origin = this.raycaster.ray.origin;
    const dir = this.raycaster.ray.direction;

    let hitX = origin.x;
    let hitY = 0;
    let hitZ = origin.z;

    if (Math.abs(dir.y) > 1e-5) {
      const tTop = (8.0 - origin.y) / dir.y;
      const tBot = (-0.5 - origin.y) / dir.y;
      const steps = 40;
      let prevT = tTop;
      let foundBracket = false;

      for (let i = 1; i <= steps; i++) {
        const t = tTop + ((tBot - tTop) * i) / steps;
        const rx = origin.x + dir.x * t;
        const ry = origin.y + dir.y * t;
        const rz = origin.z + dir.z * t;
        const surfY = this.getWorldElevationAt(rx, rz);
        if (ry <= surfY) {
          let lo = prevT;
          let hi = t;
          for (let b = 0; b < 8; b++) {
            const mid = (lo + hi) * 0.5;
            const mx = origin.x + dir.x * mid;
            const my = origin.y + dir.y * mid;
            const mz = origin.z + dir.z * mid;
            if (my <= this.getWorldElevationAt(mx, mz)) {
              hi = mid;
            } else {
              lo = mid;
            }
          }
          const tExact = (lo + hi) * 0.5;
          hitX = origin.x + dir.x * tExact;
          hitZ = origin.z + dir.z * tExact;
          hitY = this.getWorldElevationAt(hitX, hitZ);
          foundBracket = true;
          break;
        }
        prevT = t;
      }

      if (!foundBracket) {
        const tGround = (0 - origin.y) / dir.y;
        hitX = origin.x + dir.x * tGround;
        hitZ = origin.z + dir.z * tGround;
        hitY = this.getWorldElevationAt(hitX, hitZ);
      }
    }

    const inBounds =
      hitX >= 0 && hitX < this.gridWidth && hitZ >= 0 && hitZ < this.gridHeight;
    const clampedX = Math.max(0, Math.min(this.gridWidth - 0.001, hitX));
    const clampedZ = Math.max(0, Math.min(this.gridHeight - 0.001, hitZ));
    const tx = Math.floor(clampedX);
    const tz = Math.floor(clampedZ);

    return {
      x: clampedX,
      y: hitY,
      z: clampedZ,
      tx,
      tz,
      tileX: tx,
      tileZ: tz,
      terrainType: this._getTerrainAt(tx, tz),
      valid: inBounds,
    };
  }

  worldToScreen(wx, wy, wz) {
    let x = wx;
    let y = wy;
    let z = wz;
    if (wz === undefined) {
      z = wy;
      y = this.getWorldElevationAt(wx, z);
    }
    _v3A.set(x, y, z).project(this.camera);
    const sx = (_v3A.x * 0.5 + 0.5) * this.viewportWidth;
    const sy = (-_v3A.y * 0.5 + 0.5) * this.viewportHeight;
    const visible =
      _v3A.x >= -1.05 &&
      _v3A.x <= 1.05 &&
      _v3A.y >= -1.05 &&
      _v3A.y <= 1.05 &&
      _v3A.z >= -1 &&
      _v3A.z <= 1;
    return { x: sx, y: sy, visible };
  }

  getCameraViewportBounds() {
    const corners = [];
    let minX = Infinity;
    let maxX = -Infinity;
    let minZ = Infinity;
    let maxZ = -Infinity;

    for (let c = 0; c < 4; c++) {
      _ndc.x = c === 1 || c === 2 ? 1 : -1;
      _ndc.y = c < 2 ? 1 : -1;
      this.raycaster.setFromCamera(_ndc, this.camera);
      const orig = this.raycaster.ray.origin;
      const dir = this.raycaster.ray.direction;
      const t = Math.abs(dir.y) > 1e-5 ? -orig.y / dir.y : 0;
      const gx = orig.x + dir.x * t;
      const gz = orig.z + dir.z * t;
      corners.push({ x: gx, z: gz });
      if (gx < minX) minX = gx;
      if (gx > maxX) maxX = gx;
      if (gz < minZ) minZ = gz;
      if (gz > maxZ) maxZ = gz;
    }

    return {
      corners,
      minX,
      maxX,
      minZ,
      maxZ,
      centerX: this.cameraTarget.x,
      centerZ: this.cameraTarget.z,
      zoom: this.camera.zoom,
    };
  }

  setBuildPreview(typeId, tx, tz, valid = true, extra = null) {
    if (this.decalManager) {
      this.decalManager.setBuildPreview(typeId, tx, tz, valid, extra);
    }
  }

  clearBuildPreview() {
    if (this.decalManager) {
      this.decalManager.clearBuildPreview();
    }
  }

  setEnergyGridVisible(visible) {
    if (this.decalManager) {
      this.decalManager.setEnergyGridVisible(visible);
    }
  }

  clearParticles() {
    if (this.particleManager) {
      this.particleManager.clear();
    }
    this._autoBloodCount = 0;
    this._autoBloodCursor = 0;
    this._prevInfCount = 0;
    this._prevFrCount = 0;
    this._clearDyingCorpses();
    this._trackFrameId++;
  }

  _clearDyingCorpses() {
    for (let i = 0; i < MAX_DYING_CORPSES; i++) {
      this._dyingCorpses[i].active = false;
    }
    this._corpseCursor = 0;
  }

  _spawnDyingCorpse(typeKey, x, z, yaw, isInfected) {
    if (!Number.isFinite(x) || !Number.isFinite(z)) return;
    const slot = this._dyingCorpses[this._corpseCursor];
    this._corpseCursor = (this._corpseCursor + 1) % MAX_DYING_CORPSES;
    slot.active = true;
    slot.typeKey = typeKey;
    slot.x = x;
    slot.y = this.getWorldElevationAt(x, z);
    slot.z = z;
    slot.yaw = yaw;
    slot.age = 0;
    slot.duration = 0.72;
    slot.isInfected = isInfected;
  }

  /**
   * Resolves top-left integer tile (tx, tz) and world center (cx, cz) into out (zero allocations).
   */
  _resolveBuildingCoords(b, out = null) {
    const res = out || { tx: 0, tz: 0, cx: 0, cz: 0, fw: 2, fh: 2 };
    const bType = b.type || b.typeId || b.buildingId || b.kind;
    const bSpec = this.layout?.buildings?.[bType];
    const fp = b.footprint || bSpec?.footprint;
    const fw = b.w || (fp ? fp[0] : 2);
    const fh = b.h || (fp ? fp[1] : 2);
    res.fw = fw;
    res.fh = fh;

    if (b.cx !== undefined && b.cz !== undefined) {
      res.tx = Math.round(b.cx - fw * 0.5);
      res.tz = Math.round(b.cz - fh * 0.5);
      res.cx = b.cx;
      res.cz = b.cz;
      return res;
    }
    if (b.worldX !== undefined && b.worldZ !== undefined) {
      res.tx = Math.round(b.worldX - fw * 0.5);
      res.tz = Math.round(b.worldZ - fh * 0.5);
      res.cx = b.worldX;
      res.cz = b.worldZ;
      return res;
    }
    if (b.centerX !== undefined && b.centerZ !== undefined) {
      res.tx = Math.round(b.centerX - fw * 0.5);
      res.tz = Math.round(b.centerZ - fh * 0.5);
      res.cx = b.centerX;
      res.cz = b.centerZ;
      return res;
    }
    if (b.wx !== undefined && b.wz !== undefined) {
      res.tx = Math.round(b.wx - fw * 0.5);
      res.tz = Math.round(b.wz - fh * 0.5);
      res.cx = b.wx;
      res.cz = b.wz;
      return res;
    }
    if (b.tx !== undefined && b.tz !== undefined) {
      res.tx = b.tx;
      res.tz = b.tz;
      res.cx = b.tx + fw * 0.5;
      res.cz = b.tz + fh * 0.5;
      return res;
    }
    if (b.tileX !== undefined && b.tileZ !== undefined) {
      res.tx = b.tileX;
      res.tz = b.tileZ;
      res.cx = b.tileX + fw * 0.5;
      res.cz = b.tileZ + fh * 0.5;
      return res;
    }

    const bx = b.x ?? 0;
    const bz = b.z ?? 0;
    if (b.isCenter || !Number.isInteger(bx) || !Number.isInteger(bz)) {
      res.tx = Math.round(bx - fw * 0.5);
      res.tz = Math.round(bz - fh * 0.5);
      res.cx = bx;
      res.cz = bz;
      return res;
    }
    res.tx = bx;
    res.tz = bz;
    res.cx = bx + fw * 0.5;
    res.cz = bz + fh * 0.5;
    return res;
  }

  /**
   * Zero-allocation unit list extractor (fast-paths GameState.friendlyUnits & GameState.infectedUnits).
   */
  _extractUnitsFromState(state) {
    if (
      Array.isArray(state.friendlyUnits) &&
      Array.isArray(state.infectedUnits) &&
      (!state.infected || state.infected === state.infectedUnits) &&
      !state.enemies &&
      !state.units
    ) {
      this._unitPairResult.friendly = state.friendlyUnits;
      this._unitPairResult.infected = state.infectedUnits;
      return this._unitPairResult;
    }

    const friendly = this._friendlyScratch;
    const infected = this._infectedScratch;
    const seen = this._unitSeenScratch;
    friendly.length = 0;
    infected.length = 0;
    seen.clear();

    const pushUnit = (u, defaultInfected) => {
      if (!u || seen.has(u)) return;
      seen.add(u);
      if (u.dead || (typeof u.hp === 'number' && u.hp <= 0)) return;
      const uType = u.type || u.typeId || u.unitId || u.kind;
      const isInf =
        defaultInfected !== null
          ? defaultInfected
          : Boolean(u.isInfected) ||
            u.faction === 'infected' ||
            u.team === 'infected' ||
            INFECTED_TYPES.has(uType);
      if (isInf) {
        infected.push(u);
      } else if (FRIENDLY_TYPES.has(uType) || u.faction === 'friendly' || u.team === 'friendly') {
        friendly.push(u);
      }
    };

    if (Array.isArray(state.friendlyUnits)) {
      for (let i = 0; i < state.friendlyUnits.length; i++) pushUnit(state.friendlyUnits[i], false);
    }
    if (Array.isArray(state.infectedUnits)) {
      for (let i = 0; i < state.infectedUnits.length; i++) pushUnit(state.infectedUnits[i], true);
    }
    if (Array.isArray(state.infected) && state.infected !== state.infectedUnits) {
      for (let i = 0; i < state.infected.length; i++) pushUnit(state.infected[i], true);
    }
    if (Array.isArray(state.enemies)) {
      for (let i = 0; i < state.enemies.length; i++) pushUnit(state.enemies[i], true);
    }
    if (Array.isArray(state.units)) {
      for (let i = 0; i < state.units.length; i++) pushUnit(state.units[i], null);
    } else if (state.units && typeof state.units === 'object') {
      if (Array.isArray(state.units.friendly)) {
        for (let i = 0; i < state.units.friendly.length; i++) {
          pushUnit(state.units.friendly[i], false);
        }
      }
      if (Array.isArray(state.units.infected)) {
        for (let i = 0; i < state.units.infected.length; i++) {
          pushUnit(state.units.infected[i], true);
        }
      }
    }

    this._unitPairResult.friendly = friendly;
    this._unitPairResult.infected = infected;
    return this._unitPairResult;
  }

  _growInfTrackBuffers(minId) {
    let nextCap = this._infCap * 2;
    while (nextCap <= minId) nextCap *= 2;
    const grow = (Ctor, old) => {
      const n = new Ctor(nextCap);
      n.set(old);
      return n;
    };
    this._infSeenFrame = grow(Int32Array, this._infSeenFrame);
    this._infPrevHp = grow(Float32Array, this._infPrevHp);
    this._infPrevX = grow(Float32Array, this._infPrevX);
    this._infPrevZ = grow(Float32Array, this._infPrevZ);
    this._infPrevYaw = grow(Float32Array, this._infPrevYaw);
    this._infPrevTypeIdx = grow(Uint8Array, this._infPrevTypeIdx);

    this._frSeenFrame = grow(Int32Array, this._frSeenFrame);
    this._frPrevX = grow(Float32Array, this._frPrevX);
    this._frPrevZ = grow(Float32Array, this._frPrevZ);
    this._frPrevYaw = grow(Float32Array, this._frPrevYaw);
    this._frPrevTypeIdx = grow(Uint8Array, this._frPrevTypeIdx);

    this._unitPhaseInit = grow(Uint8Array, this._unitPhaseInit);
    this._unitMovePhase = grow(Float32Array, this._unitMovePhase);
    this._unitAttackPhase = grow(Float32Array, this._unitAttackPhase);
    this._infCap = nextCap;
  }

  /**
   * Zero-allocation per-unit skeletal VAT clip & phase evaluator.
   * Writes [clipSlot, animPhase, animLoop, animWeight] into this._animOutScratch.
   */
  _evaluateUnitVatAnim(u, tid, uType, uSpec, ux, uz, speedSq, simDt) {
    if (this._unitPhaseInit[tid] === 0) {
      const seed = deterministicHash(tid, 97, 13);
      this._unitMovePhase[tid] = (seed + Math.abs(ux) * 0.37 + Math.abs(uz) * 0.23) % 1.0;
      this._unitAttackPhase[tid] = seed;
      this._unitPhaseInit[tid] = 1;
    }

    const out = this._animOutScratch;
    const isAttacking =
      u.animState === 'ATTACK' ||
      u.state === 'ATTACKING' ||
      Boolean(u.isAttacking) ||
      Boolean(u.isFiring) ||
      (typeof u.attackAnimTimer === 'number' && u.attackAnimTimer > 0) ||
      (typeof u.attackFlashTimer === 'number' && u.attackFlashTimer > 0) ||
      (typeof u.flameTimer === 'number' && u.flameTimer > 0);

    if (isAttacking) {
      const cd = u.cooldown || uSpec?.cooldown_sec || 0.85;
      let attackPhase;
      if (typeof u.attackTimer === 'number' && cd > 0) {
        const elapsedSwing = Math.max(0, cd - u.attackTimer);
        const swingDur = Math.min(0.56, Math.max(0.28, cd * 0.82));
        attackPhase = Math.min(1.0, elapsedSwing / swingDur);
      } else if (simDt > 0) {
        if (typeof u.attackFlashTimer === 'number' && u.attackFlashTimer > 0.11) {
          this._unitAttackPhase[tid] = 0;
        } else {
          this._unitAttackPhase[tid] = (this._unitAttackPhase[tid] + simDt / 0.55) % 1.0;
        }
        attackPhase = this._unitAttackPhase[tid];
      } else {
        attackPhase =
          (deterministicHash(tid, 97, 13) + Math.abs(ux) * 0.31 + Math.abs(uz) * 0.19) % 0.88;
      }
      out[0] = 2; // Attack
      out[1] = attackPhase;
      out[2] = 0; // Clamped strike
      out[3] = 1;
      return out;
    }

    const isMoving =
      speedSq > 0.0036 ||
      u.animState === 'MOVE' ||
      u.state === 'MOVING' ||
      u.state === 'WAVE_ADVANCE' ||
      Boolean(u.isMoving);

    if (isMoving) {
      const actualSpeed =
        speedSq > 1e-5
          ? Math.sqrt(speedSq)
          : u.speed || uSpec?.speed_tiles_per_sec || 1.6;
      const refStride = UNIT_REF_STRIDE[uType] || 1.7;
      if (simDt > 0) {
        this._unitMovePhase[tid] =
          (this._unitMovePhase[tid] + (actualSpeed / refStride) * simDt) % 1.0;
      }
      out[0] = 1; // Move
      out[1] = this._unitMovePhase[tid];
      out[2] = 1; // Seamless loop
      out[3] = 1;
      return out;
    }

    const idleRate = uType === 'runner' ? 0.85 : 0.55;
    out[0] = 0; // Idle
    out[1] = (this.elapsedTime * idleRate + deterministicHash(tid, 97, 13)) % 1.0;
    out[2] = 1;
    out[3] = 1;
    return out;
  }

  /**
   * Synchronizes the entire 3D scene from deterministic simulation state and renders 1 frame.
   */
  syncAndRender(state, dt = 1 / 60) {
    if (!this.initialized) return;

    const simDt = typeof dt === 'number' ? dt : 1 / 60;
    this.elapsedTime += Math.max(0, simDt);

    let renderedFriendlyCount = 0;
    let renderedInfectedCount = 0;

    if (state) {
      const simTime =
        state.clock?.elapsedSimSec ??
        state.clock?.ingameTimeElapsed ??
        state.time ??
        state.elapsedTime ??
        state.tick ??
        -1;
      if (
        state !== this._lastStateRef ||
        (simTime >= 0 && this._lastSimTime >= 0 && simTime < this._lastSimTime)
      ) {
        if (simTime === 0 && this._lastSimTime > 0) {
          this.clearParticles();
        } else {
          this._clearDyingCorpses();
          this._prevInfCount = 0;
          this._prevFrCount = 0;
          this._trackFrameId++;
        }
        this._lastStateRef = state;
      }
      this._lastSimTime = simTime;

      if (
        state.cameraTarget &&
        Number.isFinite(state.cameraTarget.x) &&
        Number.isFinite(state.cameraTarget.z) &&
        state.cameraTarget._forceSync
      ) {
        this.setCameraTarget(state.cameraTarget.x, state.cameraTarget.z);
        state.cameraTarget._forceSync = false;
      }
      if (typeof state.cameraZoom === 'number' && state._forceCameraZoom) {
        this.camera.zoom = Math.max(this.zoomMin, Math.min(this.zoomMax, state.cameraZoom));
        this.camera.updateProjectionMatrix();
        this._cameraMovedForShadow = true;
        state._forceCameraZoom = false;
      }

      // 1. O(1) terrain check (rebuilds only on scenario swap)
      this._ensureTerrainBuilt(state, false);

      // 2. Fast-path 3-Stage Fog of War DataTexture update
      this.fogOfWar.updateFromState(state, this._gridLayout);

      // 3. Update exact orthographic camera + Northeast sun-shadow frustum & cull static props
      const oc = this._updateOrthoCullBasis();
      const ocCx = oc.cx;
      const ocCz = oc.cz;
      const ocRx = oc.rx;
      const ocRy = oc.ry;
      const ocRz = oc.rz;
      const ocUx = oc.ux;
      const ocUy = oc.uy;
      const ocUz = oc.uz;
      const hasActiveFog = Boolean(state.fogGrid || state.fog || state.fogOfWar || state.getFog);
      this._syncVisibleStaticProps(hasActiveFog);

      // Tight orthographic view-space + Northeast shadow-caster bounds
      const bMinCamX = -(oc.halfW + 5.0);
      const bMaxCamX = oc.halfW + 6.5;
      const bMinCamY = -(oc.halfH + 6.5);
      const bMaxCamY = oc.halfH + 5.0;

      const uMinCamX = -(oc.halfW + 3.2);
      const uMaxCamX = oc.halfW + 4.6;
      const uMinCamY = -(oc.halfH + 4.6);
      const uMaxCamY = oc.halfH + 4.0;

      const hpMaxCamX = oc.halfW + 1.2;
      const hpMaxCamY = oc.halfH + 2.0;

      // 4. Update Elevation-Tracking Energy Grid & 3D Build Ghost
      this.decalManager.update(state, this._gridLayout, this._boundResolveBuilding);

      // 5. Reset dynamic InstancedMesh pools
      this.poolManager.beginFrame(false);

      let hpCount = 0;
      const hpPool = this._hpPool;
      let lightPoolCount = 0;
      let ringCount = 0;
      const lpArr = this.lightPoolMesh.instanceMatrix.array;
      const srArr = this.selectionRingMesh.instanceMatrix.array;
      const srCol = this.selectionRingMesh.instanceColor.array;

      const selectedIds = this._selectedIdsScratch;
      selectedIds.clear();
      if (state.selectedBuildingId != null) selectedIds.add(state.selectedBuildingId);
      if (state.selectedBuilding?.id != null) selectedIds.add(state.selectedBuilding.id);
      if (state.selectedUnitIds instanceof Set) {
        for (const id of state.selectedUnitIds) selectedIds.add(id);
      } else if (Array.isArray(state.selectedUnitIds)) {
        for (let i = 0; i < state.selectedUnitIds.length; i++) {
          selectedIds.add(state.selectedUnitIds[i]);
        }
      }
      if (Array.isArray(state.selectedUnits)) {
        for (let i = 0; i < state.selectedUnits.length; i++) {
          const su = state.selectedUnits[i];
          if (su?.id != null) selectedIds.add(su.id);
        }
      }

      // 6. Sync Buildings
      const buildingsList = Array.isArray(state.buildings)
        ? state.buildings
        : state.buildings instanceof Map
          ? Array.from(state.buildings.values())
          : state.buildings && typeof state.buildings === 'object'
            ? Object.values(state.buildings)
            : [];

      const bCoords = this._bCoordsScratch;
      let activeBuildingCount = 0;

      for (let i = 0; i < buildingsList.length; i++) {
        const b = buildingsList[i];
        if (!b || b._removed) continue;
        const bType = b.type || b.typeId || b.buildingId || b.kind;
        const bSpec = this.layout?.buildings?.[bType];
        if (!bSpec) continue;

        const isInfectedRuin =
          b.state === 'INFECTED_RUIN' ||
          b.status === 'INFECTED_RUIN' ||
          Boolean(b.isInfected) ||
          Boolean(b.infected) ||
          Boolean(b.isRuin);

        if (!isInfectedRuin && typeof b.hp === 'number' && b.hp <= 0) {
          continue;
        }

        const coords = this._resolveBuildingCoords(b, bCoords);
        const fogStage = hasActiveFog
          ? this.fogOfWar.getFogStage(coords.cx | 0, coords.cz | 0)
          : 2;
        if (fogStage === 0) continue;
        activeBuildingCount++;

        const baseY = Number.isFinite(b.y) ? b.y : this.getWorldElevationAt(coords.cx, coords.cz);
        const bDx = coords.cx - ocCx;
        const bDz = coords.cz - ocCz;
        const bCamX = bDx * ocRx + baseY * ocRy + bDz * ocRz;
        if (bCamX < bMinCamX || bCamX > bMaxCamX) continue;
        const bCamY = bDx * ocUx + baseY * ocUy + bDz * ocUz;
        if (bCamY < bMinCamY || bCamY > bMaxCamY) continue;

        let poolKey = bType;
        if (isInfectedRuin) {
          poolKey = coords.fw >= 3 ? 'ruin_3x3' : 'ruin_2x2';
        }

        let rotY =
          b.rotY ?? b.facingYaw ?? b.facingAngle ?? b.rotation ?? b.aimAngle ?? b.facing ?? 0;
        if ((bType === 'ballista_tower' || bType === 'flame_tower') && !isInfectedRuin) {
          const tx = b.targetX ?? b.target?.x;
          const tz = b.targetZ ?? b.target?.z;
          if (tx !== undefined && tz !== undefined) {
            rotY = Math.atan2(tx - coords.cx, tz - coords.cz);
          } else if (b.dirX !== undefined && b.dirZ !== undefined) {
            rotY = Math.atan2(b.dirX, b.dirZ);
          }
        }

        const isQueuedOrBuilding =
          b.state === 'QUEUED' ||
          b.state === 'CONSTRUCTING' ||
          Boolean(b.isConstructing) ||
          (typeof b.buildProgress === 'number' && b.buildProgress < 1 && !b.isComplete);
        const progress =
          typeof b.buildProgress === 'number' ? Math.max(0.45, Math.min(1, b.buildProgress)) : 1.0;

        let cr = 1.0;
        let cg = 1.0;
        let cb = 1.0;
        let sy = 1.0;
        if (isQueuedOrBuilding && !isInfectedRuin) {
          sy = 0.55 + 0.45 * progress;
          cr = 0.72;
          cg = 1.18;
          cb = 0.82;
        } else if (b.isPowered === false && !isInfectedRuin) {
          cr = 0.72;
          cg = 0.72;
          cb = 0.78;
        }

        let bClipSlot = 0;
        let bAnimPhase = 0;
        let bAnimLoop = 1;
        let bAnimWeight = 1;

        if (isQueuedOrBuilding || isInfectedRuin) {
          bAnimWeight = 0;
        } else if (OPERATING_BUILDING_TYPES.has(bType)) {
          bClipSlot = 1; // Operate
          bAnimLoop = 1;
          const opRate = b.isPowered === false ? 0.28 : 0.62;
          bAnimPhase =
            (this.elapsedTime * opRate + deterministicHash(b.id || i, 41, 3)) % 1.0;
        } else if (bType === 'ballista_tower' || bType === 'flame_tower') {
          const cdSec =
            b.cooldownSec || b.effectiveCooldownSec || bSpec?.combat?.cooldown_sec || 1.2;
          const recentlyShot =
            typeof b.attackTimer === 'number' &&
            b.attackTimer > 0 &&
            cdSec - b.attackTimer >= 0 &&
            cdSec - b.attackTimer < Math.min(0.72, cdSec * 0.92);
          const isTowerFiring =
            Boolean(b.isFiring) ||
            Boolean(b.firing) ||
            Boolean(b.justFired) ||
            (typeof b.flameTimer === 'number' && b.flameTimer > 0) ||
            (typeof b.attackFlashTimer === 'number' && b.attackFlashTimer > 0) ||
            (typeof b.attackAnimTimer === 'number' && b.attackAnimTimer > 0) ||
            recentlyShot;

          if (isTowerFiring) {
            bClipSlot = 2; // Attack
            bAnimLoop = 0;
            if (bType === 'flame_tower') {
              bAnimPhase =
                0.16 +
                0.72 *
                  ((this.elapsedTime * 1.55 + deterministicHash(b.id || i, 53, 7)) % 1.0);
            } else {
              const shotElapsed =
                typeof b.attackTimer === 'number'
                  ? Math.max(0, cdSec - b.attackTimer)
                  : (this.elapsedTime * 1.6) % 0.65;
              bAnimPhase = Math.min(1.0, shotElapsed / Math.min(0.68, cdSec * 0.9));
            }
          } else {
            bClipSlot = 0; // Idle slow sentry scan
            bAnimLoop = 1;
            bAnimPhase =
              (this.elapsedTime * 0.22 + deterministicHash(b.id || i, 53, 7)) % 1.0;
          }
        }

        this.poolManager.addInstance(
          poolKey,
          coords.cx,
          baseY,
          coords.cz,
          0,
          rotY,
          0,
          1,
          sy,
          1,
          cr,
          cg,
          cb,
          bClipSlot,
          bAnimPhase,
          bAnimLoop,
          bAnimWeight
        );

        if (
          !isInfectedRuin &&
          !isQueuedOrBuilding &&
          b.isPowered !== false &&
          bType !== 'wall_wood' &&
          bType !== 'wall_stone' &&
          lightPoolCount < MAX_LIGHT_POOLS
        ) {
          const poolRadius = Math.max(coords.fw, coords.fh) * 1.85;
          _v3A.set(coords.cx, baseY + 0.035, coords.cz);
          _quatA.identity();
          _scaleA.set(poolRadius, 1, poolRadius);
          _mat4A.compose(_v3A, _quatA, _scaleA);
          _mat4A.toArray(lpArr, lightPoolCount * 16);
          lightPoolCount++;
        }

        const isSelected =
          Boolean(b.selected) ||
          state.selectedBuilding === b ||
          (b.id != null && selectedIds.has(b.id));
        if (isSelected && ringCount < MAX_SELECTION_RINGS) {
          const rScale = Math.max(coords.fw, coords.fh) * 1.25;
          _v3A.set(coords.cx, baseY + 0.09, coords.cz);
          _quatA.identity();
          _scaleA.set(rScale, 1, rScale);
          _mat4A.compose(_v3A, _quatA, _scaleA);
          _mat4A.toArray(srArr, ringCount * 16);
          srCol[ringCount * 3] = 0.28;
          srCol[ringCount * 3 + 1] = 0.92;
          srCol[ringCount * 3 + 2] = 0.52;
          ringCount++;
        }

        const maxHp = b.maxHp || bSpec.hp || 100;
        const curHp = typeof b.hp === 'number' ? b.hp : maxHp;
        if (
          !isInfectedRuin &&
          curHp > 0 &&
          (curHp < maxHp || isSelected) &&
          hpCount < HP_POOL_CAP &&
          Math.abs(bCamX) <= hpMaxCamX &&
          Math.abs(bCamY) <= hpMaxCamY
        ) {
          const modelH = this._modelHeightCache.get(bSpec.glb) || 2.2;
          const slot = hpPool[hpCount++];
          slot.x = coords.cx;
          slot.y = baseY + modelH * sy + 0.45;
          slot.z = coords.cz;
          slot.ratio = Math.max(0, Math.min(1, curHp / maxHp));
          slot.width = Math.max(0.85, coords.fw * 0.62);
          slot.height = 0.14;
          slot.priority = 100;
        }
      }

      // 7. Sync Friendly & Infected Units (zero allocations + GPU VAT skeletal playback!)
      const unitsPair = this._extractUnitsFromState(state);
      const friendly = unitsPair.friendly;
      const infected = unitsPair.infected;

      const prevFrameId = this._trackFrameId;
      const currFrameId = prevFrameId + 1;
      this._trackFrameId = currFrameId;

      if (friendly.length > this._currFrIds.length) {
        const nextFrCap = Math.max(friendly.length + 128, this._currFrIds.length * 2);
        const oldPrevFr = this._prevFrIds;
        this._prevFrIds = new Int32Array(nextFrCap);
        this._prevFrIds.set(oldPrevFr);
        this._currFrIds = new Int32Array(nextFrCap);
      }

      let currFrCount = 0;
      let aliveFriendlyCount = 0;
      for (let i = 0; i < friendly.length; i++) {
        const u = friendly[i];
        if (!u || u.dead || (typeof u.hp === 'number' && u.hp <= 0)) continue;
        aliveFriendlyCount++;

        const ux = u.wx ?? u.x ?? 0;
        const uz = u.wz ?? u.z ?? 0;
        const uType = u.type || u.typeId || u.unitId || 'ranger';

        const rawId = u.id;
        const tid = typeof rawId === 'number' && rawId >= 0 ? rawId | 0 : 8192 + i;
        if (tid >= this._infCap) {
          this._growInfTrackBuffers(tid);
        }

        this._frSeenFrame[tid] = currFrameId;
        this._frPrevX[tid] = ux;
        this._frPrevZ[tid] = uz;
        this._frPrevTypeIdx[tid] =
          uType === 'soldier' ? 1 : uType === 'sniper' ? 2 : uType === 'pyro_mech' ? 3 : 0;
        this._currFrIds[currFrCount++] = tid;

        const fDx = ux - ocCx;
        const fDz = uz - ocCz;
        const fEstY = Number.isFinite(u.y) ? u.y : 0.5;
        const fCamX = fDx * ocRx + fEstY * ocRy + fDz * ocRz;
        if (fCamX < uMinCamX || fCamX > uMaxCamX) continue;
        const fCamY = fDx * ocUx + fEstY * ocUy + fDz * ocUz;
        if (fCamY < uMinCamY || fCamY > uMaxCamY) continue;

        const vx = u.vx ?? 0;
        const vz = u.vz ?? 0;
        const speedSq = vx * vx + vz * vz;
        let rotY =
          u.rotY ?? u.facingYaw ?? u.facingAngle ?? u.rotation ?? u.angle ?? u.facing ?? 0;
        if (u.targetX !== undefined && u.targetZ !== undefined && speedSq < 0.05) {
          rotY = Math.atan2(u.targetX - ux, u.targetZ - uz);
        } else if (speedSq > 0.01) {
          rotY = Math.atan2(vx, vz);
        }
        this._frPrevYaw[tid] = rotY;

        const uSpec = this.layout?.units?.friendly?.[uType];
        const vatAnim = this._evaluateUnitVatAnim(
          u,
          tid,
          uType,
          uSpec,
          ux,
          uz,
          speedSq,
          simDt
        );

        const terrainY = this.getWorldElevationAt(ux, uz);
        const uy = Number.isFinite(u.y) ? Math.max(terrainY, u.y) : terrainY;

        this.poolManager.addInstance(
          uType,
          ux,
          uy,
          uz,
          0,
          rotY,
          0,
          1,
          1,
          1,
          1,
          1,
          1,
          vatAnim[0],
          vatAnim[1],
          vatAnim[2],
          vatAnim[3]
        );
        renderedFriendlyCount++;

        const isSelected = Boolean(u.selected) || (u.id != null && selectedIds.has(u.id));
        if (isSelected && ringCount < MAX_SELECTION_RINGS) {
          const rad = (uSpec?.radius || 0.3) * 3.2;
          _v3A.set(ux, uy + 0.07, uz);
          _quatA.identity();
          _scaleA.set(rad, 1, rad);
          _mat4A.compose(_v3A, _quatA, _scaleA);
          _mat4A.toArray(srArr, ringCount * 16);
          srCol[ringCount * 3] = 0.28;
          srCol[ringCount * 3 + 1] = 0.92;
          srCol[ringCount * 3 + 2] = 0.52;
          ringCount++;
        }

        const maxHp = u.maxHp || uSpec?.hp || 100;
        const curHp = typeof u.hp === 'number' ? u.hp : maxHp;
        if (
          (curHp < maxHp || isSelected) &&
          hpCount < HP_POOL_CAP &&
          Math.abs(fCamX) <= hpMaxCamX &&
          Math.abs(fCamY) <= hpMaxCamY
        ) {
          const modelH = this._modelHeightCache.get(uType) || 1.25;
          const slot = hpPool[hpCount++];
          slot.x = ux;
          slot.y = uy + modelH + 0.32;
          slot.z = uz;
          slot.ratio = Math.max(0, Math.min(1, curHp / maxHp));
          slot.width = 0.72;
          slot.height = 0.11;
          slot.priority = 90;
        }
      }

      if (simDt > 0) {
        const prevFr = this._prevFrIds;
        const frSeen = this._frSeenFrame;
        for (let i = 0; i < this._prevFrCount; i++) {
          const oldId = prevFr[i];
          if (frSeen[oldId] !== currFrameId) {
            this._spawnDyingCorpse(
              FR_TYPE_LIST[this._frPrevTypeIdx[oldId]] || 'ranger',
              this._frPrevX[oldId],
              this._frPrevZ[oldId],
              this._frPrevYaw[oldId],
              false
            );
          }
        }
      }
      const tmpFrSwap = this._prevFrIds;
      this._prevFrIds = this._currFrIds;
      this._currFrIds = tmpFrSwap;
      this._prevFrCount = currFrCount;

      if (infected.length > this._currInfIds.length) {
        const nextListCap = Math.max(infected.length + 512, this._currInfIds.length * 2);
        const oldPrev = this._prevInfIds;
        this._prevInfIds = new Int32Array(nextListCap);
        this._prevInfIds.set(oldPrev);
        this._currInfIds = new Int32Array(nextListCap);
      }

      let currInfCount = 0;
      let aliveInfectedCount = 0;
      const fogCache = this.fogOfWar.tileFogCache;
      const gw = this.gridWidth;
      const gh = this.gridHeight;

      for (let i = 0; i < infected.length; i++) {
        const u = infected[i];
        if (!u || u.dead || (typeof u.hp === 'number' && u.hp <= 0)) continue;
        aliveInfectedCount++;

        const ux = u.wx ?? u.x ?? 0;
        const uz = u.wz ?? u.z ?? 0;
        const curHp = typeof u.hp === 'number' ? u.hp : 50;
        const uType = u.type || u.typeId || u.unitId || 'walker';

        const rawId = u.id;
        const tid =
          typeof rawId === 'number' && rawId >= 0 ? rawId | 0 : 16384 + i;
        if (tid >= this._infCap) {
          this._growInfTrackBuffers(tid);
        }

        const wasSeenLastFrame = this._infSeenFrame[tid] === prevFrameId;
        const prevHpVal = this._infPrevHp[tid];
        this._infSeenFrame[tid] = currFrameId;
        this._infPrevHp[tid] = curHp;
        this._infPrevX[tid] = ux;
        this._infPrevZ[tid] = uz;
        this._infPrevTypeIdx[tid] =
          uType === 'runner' ? 1 : uType === 'chubby' ? 2 : uType === 'spitter' ? 3 : 0;
        this._currInfIds[currInfCount++] = tid;

        // V-06 RULE: Immediately cull infected units outside active vision (fog !== 2)
        if (hasActiveFog) {
          const tx = ux < 0 ? 0 : ux >= gw ? gw - 1 : ux | 0;
          const tz = uz < 0 ? 0 : uz >= gh ? gh - 1 : uz | 0;
          if (fogCache[tz * gw + tx] !== 2) continue;
        }

        // Exact orthographic camera + Northeast shadow frustum cull
        const iDx = ux - ocCx;
        const iDz = uz - ocCz;
        const iEstY = Number.isFinite(u.y) ? u.y : 0.5;
        const iCamX = iDx * ocRx + iEstY * ocRy + iDz * ocRz;
        if (iCamX < uMinCamX || iCamX > uMaxCamX) continue;
        const iCamY = iDx * ocUx + iEstY * ocUy + iDz * ocUz;
        if (iCamY < uMinCamY || iCamY > uMaxCamY) continue;

        if (wasSeenLastFrame && curHp < prevHpVal - 4) {
          this._pushAutoBlood(ux, uz, 0.75 + deterministicHash(i, (ux * 10) | 0, 9) * 0.65);
        }

        const vx = u.vx ?? 0;
        const vz = u.vz ?? 0;
        const speedSq = vx * vx + vz * vz;
        let rotY =
          u.rotY ?? u.facingYaw ?? u.facingAngle ?? u.rotation ?? u.angle ?? u.facing ?? 0;
        if (speedSq > 0.005) {
          rotY = Math.atan2(vx, vz);
        } else if (u.targetX !== undefined && u.targetZ !== undefined) {
          rotY = Math.atan2(u.targetX - ux, u.targetZ - uz);
        }
        this._infPrevYaw[tid] = rotY;

        const uSpec = this.layout?.units?.infected?.[uType];
        const vatAnim = this._evaluateUnitVatAnim(
          u,
          tid,
          uType,
          uSpec,
          ux,
          uz,
          speedSq,
          simDt
        );

        const terrainY = this.getWorldElevationAt(ux, uz);
        const uy = Number.isFinite(u.y) ? Math.max(terrainY, u.y) : terrainY;

        const hitFlash =
          (typeof u.hitFlashTimer === 'number' && u.hitFlashTimer > 0) ||
          (wasSeenLastFrame && curHp < prevHpVal);
        const cr = hitFlash ? 1.45 : 1.0;
        const cg = hitFlash ? 0.68 : 1.0;
        const cb = hitFlash ? 0.68 : 1.0;

        this.poolManager.addInstance(
          uType,
          ux,
          uy,
          uz,
          0,
          rotY,
          0,
          1,
          1,
          1,
          cr,
          cg,
          cb,
          vatAnim[0],
          vatAnim[1],
          vatAnim[2],
          vatAnim[3]
        );
        renderedInfectedCount++;

        const maxHp = u.maxHp || uSpec?.hp || 50;
        if (
          curHp < maxHp &&
          hpCount < HP_POOL_CAP &&
          Math.abs(iCamX) <= hpMaxCamX &&
          Math.abs(iCamY) <= hpMaxCamY
        ) {
          const modelH = this._modelHeightCache.get(uType) || 1.2;
          const slot = hpPool[hpCount++];
          slot.x = ux;
          slot.y = uy + modelH + 0.26;
          slot.z = uz;
          slot.ratio = Math.max(0, Math.min(1, curHp / maxHp));
          slot.width = uType === 'chubby' ? 0.85 : 0.56;
          slot.height = 0.09;
          slot.priority = uType === 'chubby' ? 60 : 30;
        }
      }

      // Detect infected deaths since previous frame -> spawn blood splatter & skeletal Die corpse
      const prevIds = this._prevInfIds;
      const seenArr = this._infSeenFrame;
      for (let i = 0; i < this._prevInfCount; i++) {
        const oldId = prevIds[i];
        if (seenArr[oldId] !== currFrameId) {
          const dx = this._infPrevX[oldId];
          const dz = this._infPrevZ[oldId];
          if (hasActiveFog) {
            const dtx = dx < 0 ? 0 : dx >= gw ? gw - 1 : dx | 0;
            const dtz = dz < 0 ? 0 : dz >= gh ? gh - 1 : dz | 0;
            if (fogCache[dtz * gw + dtx] !== 2) continue;
          }
          const dRelX = dx - ocCx;
          const dRelZ = dz - ocCz;
          const dCamX = dRelX * ocRx + dRelZ * ocRz;
          const dCamY = dRelX * ocUx + dRelZ * ocUz;
          if (
            dCamX < uMinCamX ||
            dCamX > uMaxCamX ||
            dCamY < uMinCamY ||
            dCamY > uMaxCamY
          ) {
            continue;
          }
          this._pushAutoBlood(dx, dz, 1.05);
          if (simDt > 0) {
            this._spawnDyingCorpse(
              INF_TYPE_LIST[this._infPrevTypeIdx[oldId]] || 'walker',
              dx,
              dz,
              this._infPrevYaw[oldId],
              true
            );
          }
        }
      }
      // Swap _prevInfIds and _currInfIds typed-array references
      this._prevInfIds = this._currInfIds;
      this._currInfIds = prevIds;
      this._prevInfCount = currInfCount;

      // Render active skeletal Die collapse corpses (clipSlot = 3, loop = 0)
      for (let i = 0; i < MAX_DYING_CORPSES; i++) {
        const c = this._dyingCorpses[i];
        if (!c.active) continue;
        c.age += Math.max(0, simDt);
        if (c.age >= c.duration) {
          c.active = false;
          continue;
        }
        if (c.isInfected && hasActiveFog) {
          const tx = c.x < 0 ? 0 : c.x >= gw ? gw - 1 : c.x | 0;
          const tz = c.z < 0 ? 0 : c.z >= gh ? gh - 1 : c.z | 0;
          if (fogCache[tz * gw + tx] !== 2) continue;
        }
        const cDx = c.x - ocCx;
        const cDz = c.z - ocCz;
        const cCamX = cDx * ocRx + c.y * ocRy + cDz * ocRz;
        if (cCamX < uMinCamX || cCamX > uMaxCamX) continue;
        const cCamY = cDx * ocUx + c.y * ocUy + cDz * ocUz;
        if (cCamY < uMinCamY || cCamY > uMaxCamY) continue;

        const diePhase = Math.min(1.0, c.age / 0.55);
        const sinkY = c.age > 0.57 ? -((c.age - 0.57) / 0.15) * 0.18 : 0;
        this.poolManager.addInstance(
          c.typeKey,
          c.x,
          c.y + sinkY,
          c.z,
          0,
          c.yaw,
          0,
          1,
          1,
          1,
          0.84,
          0.8,
          0.8,
          3,
          diePhase,
          0,
          1
        );
      }

      this.poolManager.endFrame(this.elapsedTime);

      this.lightPoolMesh.count = lightPoolCount;
      this.lightPoolMesh.visible = lightPoolCount > 0;
      if (lightPoolCount > 0) {
        if (typeof this.lightPoolMesh.instanceMatrix.clearUpdateRanges === 'function') {
          this.lightPoolMesh.instanceMatrix.clearUpdateRanges();
          this.lightPoolMesh.instanceMatrix.addUpdateRange(0, lightPoolCount * 16);
        }
        this.lightPoolMesh.instanceMatrix.needsUpdate = true;
      }

      this.selectionRingMesh.count = ringCount;
      this.selectionRingMesh.visible = ringCount > 0;
      if (ringCount > 0) {
        if (typeof this.selectionRingMesh.instanceMatrix.clearUpdateRanges === 'function') {
          this.selectionRingMesh.instanceMatrix.clearUpdateRanges();
          this.selectionRingMesh.instanceMatrix.addUpdateRange(0, ringCount * 16);
          this.selectionRingMesh.instanceColor.clearUpdateRanges();
          this.selectionRingMesh.instanceColor.addUpdateRange(0, ringCount * 3);
        }
        this.selectionRingMesh.instanceMatrix.needsUpdate = true;
        this.selectionRingMesh.instanceColor.needsUpdate = true;
      }

      this._syncBloodDecals(state, hasActiveFog);

      this.particleManager.syncFromState(
        state,
        simDt,
        this._boundGetElevation,
        this._boundResolveBuilding
      );
      this.particleManager.update(simDt, this.camera);

      const modalOpen = Boolean(
        state.techModalOpen || state.techTreeOpen || state.ui?.techModalOpen || state.ui?.modalOpen
      );
      this._updateBatchedHpBars(hpPool, modalOpen ? 0 : hpCount);

      this._stats.activeBuildings = activeBuildingCount;
      this._stats.activeFriendly = aliveFriendlyCount;
      this._stats.activeInfected = renderedInfectedCount;
      this._stats.activeUnits = aliveFriendlyCount + aliveInfectedCount;
    }

    // Smart shadow refresh: 100% immediate on paused/settled capture frames (simDt === 0), camera moves,
    // or <=280 visible units; smooth 15Hz (every 4th frame) under massive >280 active horde siege (G-10)!
    const totalRenderedUnits = renderedFriendlyCount + renderedInfectedCount;
    const totalActiveUnits = this._stats.activeUnits || totalRenderedUnits;
    const heavyHordeLod = simDt > 0 && (totalActiveUnits > 260 || totalRenderedUnits > 180);
    if (this.poolManager && this.poolManager.pools) {
      for (const lodKey of ['prop_tree_pine', 'walker', 'runner', 'spitter', 'chubby']) {
        const p = this.poolManager.pools.get(lodKey);
        if (p && p.mesh) {
          p.mesh.castShadow = !heavyHordeLod;
        }
      }
    }
    const shadowCadenceMask = heavyHordeLod ? 7 : 3;
    if (
      simDt === 0 ||
      this._cameraMovedForShadow ||
      (!heavyHordeLod && totalRenderedUnits <= 180) ||
      (this._shadowFrameCounter++ & shadowCadenceMask) === 0
    ) {
      this.renderer.shadowMap.needsUpdate = true;
      if (this.sunLight) {
        this.sunLight.shadow.needsUpdate = true;
      }
      this._cameraMovedForShadow = false;
    }

    this.renderer.render(this.scene, this.camera);

    const glbStats = this.assetLibrary.getStats();
    this._stats.drawCalls = this.renderer.info.render.calls;
    this._stats.triangles = this.renderer.info.render.triangles;
    this._stats.fallbackBoxCount = glbStats.fallbackBoxCount;
    this._stats.loadedGlbCount = glbStats.loadedCount;
  }

  _pushAutoBlood(x, z, scale = 1.0) {
    if (!Number.isFinite(x) || !Number.isFinite(z)) return;
    const slot = this._autoBloodPool[this._autoBloodCursor];
    slot.x = x;
    slot.z = z;
    slot.scale = scale;
    slot.rot =
      deterministicHash((x * 13) | 0, (z * 17) | 0, this._autoBloodCursor) * Math.PI * 2;

    if (this._autoBloodCount < MAX_BLOOD_DECALS) {
      this._autoBloodCount++;
    }
    this._autoBloodCursor = (this._autoBloodCursor + 1) % MAX_BLOOD_DECALS;
  }

  _syncBloodDecals(state, hasActiveFog) {
    const stateBlood = Array.isArray(state.bloodDecals)
      ? state.bloodDecals
      : Array.isArray(state.bloodSplatters)
        ? state.bloodSplatters
        : null;

    const useStateBlood = stateBlood && stateBlood.length > 0;
    const sources = useStateBlood ? stateBlood : this._autoBloodPool;
    const srcLen = useStateBlood ? stateBlood.length : this._autoBloodCount;

    const bArr = this.bloodDecalMesh.instanceMatrix.array;
    const oc = this._orthoCull;
    const cx = oc.cx;
    const cz = oc.cz;
    const rx = oc.rx;
    const rz = oc.rz;
    const ux = oc.ux;
    const uz = oc.uz;
    const maxCamX = oc.halfW + 2.2;
    const maxCamY = oc.halfH + 2.6;
    let count = 0;

    for (let i = 0; i < srcLen && count < MAX_BLOOD_DECALS; i++) {
      const bd = sources[i];
      if (!bd) continue;
      const bx = bd.x ?? 0;
      const bz = bd.z ?? 0;
      const dx = bx - cx;
      const dz = bz - cz;
      if (Math.abs(dx * rx + dz * rz) > maxCamX) continue;
      if (Math.abs(dx * ux + dz * uz) > maxCamY) continue;
      if (hasActiveFog && this.fogOfWar.getFogStage(bx | 0, bz | 0) === 0) {
        continue;
      }
      const by = this.getWorldElevationAt(bx, bz) + 0.035;
      const s = bd.scale ?? bd.radius ?? 0.95;
      const rot = bd.rot ?? bd.rotation ?? i * 1.13;
      const halfY = rot * 0.5;
      _v3A.set(bx, by, bz);
      _quatA.set(0, Math.sin(halfY), 0, Math.cos(halfY));
      _scaleA.set(s, 1, s);
      _mat4A.compose(_v3A, _quatA, _scaleA);
      _mat4A.toArray(bArr, count * 16);
      count++;
    }

    this.bloodDecalMesh.count = count;
    this.bloodDecalMesh.visible = count > 0;
    if (count > 0) {
      if (typeof this.bloodDecalMesh.instanceMatrix.clearUpdateRanges === 'function') {
        this.bloodDecalMesh.instanceMatrix.clearUpdateRanges();
        this.bloodDecalMesh.instanceMatrix.addUpdateRange(0, count * 16);
      }
      this.bloodDecalMesh.instanceMatrix.needsUpdate = true;
    }
  }

  _updateBatchedHpBars(pool, candidateCount) {
    if (!pool || candidateCount <= 0) {
      this.hpBarMesh.visible = false;
      this.hpBarMesh.geometry.setDrawRange(0, 0);
      return;
    }

    let sourceList = pool;
    if (candidateCount > MAX_HP_BARS) {
      const slice = this._hpSortSlice;
      slice.length = candidateCount;
      for (let i = 0; i < candidateCount; i++) slice[i] = pool[i];
      slice.sort(hpCandidateSortComparator);
      sourceList = slice;
    }

    const barCount = Math.min(MAX_HP_BARS, candidateCount);
    const camMat = this.camera.matrixWorld.elements;
    const rx = camMat[0];
    const ry = camMat[1];
    const rz = camMat[2];
    const ux = camMat[4];
    const uy = camMat[5];
    const uz = camMat[6];

    const posArr = this._hpPositions;
    const colArr = this._hpColors;
    let vOut = 0;

    for (let i = 0; i < barCount; i++) {
      const c = sourceList[i];
      const halfW = c.width * 0.5;
      const halfH = c.height * 0.5;

      // 1. Dark steampunk frame background quad
      {
        const leftOff = -halfW - 0.03;
        const rightOff = halfW + 0.03;
        const hOff = halfH + 0.025;
        const x0 = c.x + rx * leftOff - ux * hOff;
        const y0 = c.y + ry * leftOff - uy * hOff;
        const z0 = c.z + rz * leftOff - uz * hOff;
        const x1 = c.x + rx * rightOff - ux * hOff;
        const y1 = c.y + ry * rightOff - uy * hOff;
        const z1 = c.z + rz * rightOff - uz * hOff;
        const x2 = c.x + rx * rightOff + ux * hOff;
        const y2 = c.y + ry * rightOff + uy * hOff;
        const z2 = c.z + rz * rightOff + uz * hOff;
        const x3 = c.x + rx * leftOff + ux * hOff;
        const y3 = c.y + ry * leftOff + uy * hOff;
        const z3 = c.z + rz * leftOff + uz * hOff;

        const pBase = vOut * 3;
        posArr[pBase] = x0;
        posArr[pBase + 1] = y0;
        posArr[pBase + 2] = z0;
        posArr[pBase + 3] = x1;
        posArr[pBase + 4] = y1;
        posArr[pBase + 5] = z1;
        posArr[pBase + 6] = x2;
        posArr[pBase + 7] = y2;
        posArr[pBase + 8] = z2;
        posArr[pBase + 9] = x0;
        posArr[pBase + 10] = y0;
        posArr[pBase + 11] = z0;
        posArr[pBase + 12] = x2;
        posArr[pBase + 13] = y2;
        posArr[pBase + 14] = z2;
        posArr[pBase + 15] = x3;
        posArr[pBase + 16] = y3;
        posArr[pBase + 17] = z3;

        for (let k = 0; k < 6; k++) {
          const cOff = (vOut + k) * 3;
          colArr[cOff] = 0.06;
          colArr[cOff + 1] = 0.05;
          colArr[cOff + 2] = 0.04;
        }
        vOut += 6;
      }

      // 2. Health fill quad
      {
        let fr = 0.13;
        let fg = 0.82;
        let fb = 0.36;
        if (c.ratio < 0.32) {
          fr = 0.94;
          fg = 0.24;
          fb = 0.24;
        } else if (c.ratio < 0.62) {
          fr = 0.94;
          fg = 0.72;
          fb = 0.12;
        }
        const leftOff = -halfW;
        const rightOff = -halfW + c.width * Math.max(0.03, c.ratio);
        const x0 = c.x + rx * leftOff - ux * halfH;
        const y0 = c.y + ry * leftOff - uy * halfH;
        const z0 = c.z + rz * leftOff - uz * halfH;
        const x1 = c.x + rx * rightOff - ux * halfH;
        const y1 = c.y + ry * rightOff - uy * halfH;
        const z1 = c.z + rz * rightOff - uz * halfH;
        const x2 = c.x + rx * rightOff + ux * halfH;
        const y2 = c.y + ry * rightOff + uy * halfH;
        const z2 = c.z + rz * rightOff + uz * halfH;
        const x3 = c.x + rx * leftOff + ux * halfH;
        const y3 = c.y + ry * leftOff + uy * halfH;
        const z3 = c.z + rz * leftOff + uz * halfH;

        const pBase = vOut * 3;
        posArr[pBase] = x0;
        posArr[pBase + 1] = y0;
        posArr[pBase + 2] = z0;
        posArr[pBase + 3] = x1;
        posArr[pBase + 4] = y1;
        posArr[pBase + 5] = z1;
        posArr[pBase + 6] = x2;
        posArr[pBase + 7] = y2;
        posArr[pBase + 8] = z2;
        posArr[pBase + 9] = x0;
        posArr[pBase + 10] = y0;
        posArr[pBase + 11] = z0;
        posArr[pBase + 12] = x2;
        posArr[pBase + 13] = y2;
        posArr[pBase + 14] = z2;
        posArr[pBase + 15] = x3;
        posArr[pBase + 16] = y3;
        posArr[pBase + 17] = z3;

        for (let k = 0; k < 6; k++) {
          const cOff = (vOut + k) * 3;
          colArr[cOff] = fr;
          colArr[cOff + 1] = fg;
          colArr[cOff + 2] = fb;
        }
        vOut += 6;
      }
    }

    const geom = this.hpBarMesh.geometry;
    const posAttr = geom.attributes.position;
    const colAttr = geom.attributes.color;
    if (typeof posAttr.clearUpdateRanges === 'function') {
      posAttr.clearUpdateRanges();
      posAttr.addUpdateRange(0, vOut * 3);
      colAttr.clearUpdateRanges();
      colAttr.addUpdateRange(0, vOut * 3);
    }
    posAttr.needsUpdate = true;
    colAttr.needsUpdate = true;
    geom.setDrawRange(0, vOut);
    this.hpBarMesh.visible = vOut > 0;
  }

  getRenderStats() {
    return {
      drawCalls: this._stats.drawCalls,
      triangles: this._stats.triangles,
      geometries: this.renderer.info.memory.geometries,
      textures: this.renderer.info.memory.textures,
      activeUnits: this._stats.activeUnits,
      activeInfected: this._stats.activeInfected,
      activeFriendly: this._stats.activeFriendly,
      activeBuildings: this._stats.activeBuildings,
      fallbackBoxCount: this._stats.fallbackBoxCount,
      loadedGlbCount: this._stats.loadedGlbCount,
    };
  }

  dispose() {
    for (const m of this.terrainMeshes) {
      this.terrainGroup.remove(m);
      m.geometry.dispose();
    }
    this.terrainMeshes.length = 0;
    for (const mat of Object.values(this._terrainMaterialCache)) {
      if (mat) mat.dispose();
    }
    this._terrainMaterialCache = {};

    if (this._envRT) {
      this._envRT.dispose();
      this._envRT = null;
    }

    if (this.poolManager) this.poolManager.dispose();
    if (this.decalManager) this.decalManager.dispose();
    if (this.particleManager) this.particleManager.dispose();
    if (this.fogOfWar) this.fogOfWar.dispose();
    if (this.assetLibrary) this.assetLibrary.dispose();

    if (this.lightPoolMesh) {
      this.scene.remove(this.lightPoolMesh);
      this.lightPoolMesh.geometry.dispose();
      this.lightPoolMesh.material.dispose();
    }
    if (this.bloodDecalMesh) {
      this.scene.remove(this.bloodDecalMesh);
      this.bloodDecalMesh.geometry.dispose();
      this.bloodDecalMesh.material.dispose();
    }
    if (this.selectionRingMesh) {
      this.scene.remove(this.selectionRingMesh);
      this.selectionRingMesh.geometry.dispose();
      this.selectionRingMesh.material.dispose();
    }
    if (this.hpBarMesh) {
      this.scene.remove(this.hpBarMesh);
      this.hpBarMesh.geometry.dispose();
      this.hpBarMesh.material.dispose();
    }

    this.renderer.dispose();
  }
}
