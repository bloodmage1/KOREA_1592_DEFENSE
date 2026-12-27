// src/render3d/particles.js
// 1592 Imjin War Joseon & Sengoku 3D Combat Particle & Volumetric Flame Renderer (V-05):
//   1. Directional 60° (flame_tower: 맹화유 화통 포루) / 50° (pyro_mech: 신기전·중갑 화통군)
//      Volumetric Flame Cone Plumes + Puffs:
//      - Reads state.flameEvents / state.flameCones / state.flameEffects / state.effects
//        (never mutating or splicing state arrays, and rendering cleanly even when dt === 0!)
//        PLUS active firing flame_tower / pyro_mech entities.
//      - Renders 28 layered glowing radial flame sprites + horizontal flame-tongue quads per active
//        cone at twin-nozzle turret height (baseElev + 1.55m -> 1.39m, arching cleanly over
//        1.08m wall_stone ramparts so depthTest never buries the fire!).
//      - Bright white-yellow (#FFF5B8) nozzle core -> vivid golden-amber (#FF8C1A) mid cone ->
//        fiery crimson (#DC2626) outer 60° fan tips, using NormalBlending and opacity <= 0.64 so
//        wall_stone silhouettes and top-layer HP bars behind the flames remain 100% crisp & readable!
//   2. Differentiated 1592 Joseon & Sengoku Projectiles (1 InstancedMesh):
//      - ranger (조선 각궁수): natural bamboo/wood arrow shaft (#D4A359) + bright feathered fletching (#F3EAD8)
//      - soldier (관군 장창·방패병): short-lived silver-steel spear-tip glint ('pike_thrust')
//      - sniper (조선 승자총통 사수): blazing bronze-cannon iron shot (#FFD166 bright core)
//      - ballista_tower (조선 신기전 화차 포루): fiery Singijeon (신기전) rocket fire-arrow (#FF6B1A)
//      - spitter / arquebus (왜군 텟포 조총병): crisp Tanegashima matchlock lead-shot tracer (zero green acid!)
//   3. Black-Powder Gunsmoke, Muzzle Flash & Singijeon Ember Trail Puffs (1 InstancedMesh):
//      - Warm orange-gold muzzle flashes, translucent grey-white gunpowder smoke puffs,
//        and glowing #FF6B1A Singijeon rocket-tail ember streaks.

import * as THREE from 'three';

const MAX_FLAME_PUFFS = 1600;
const MAX_FLAME_TONGUES = 256;
const MAX_BOLTS = 512;
const MAX_SMOKE_PUFFS = 512;

const FLAME_CONE_RINGS = [
  { count: 3, fracMin: 0.12, fracMax: 0.24, size: 0.72, cr: 1.0, cg: 0.96, cb: 0.72 },
  { count: 6, fracMin: 0.28, fracMax: 0.46, size: 0.96, cr: 1.0, cg: 0.76, cb: 0.2 },
  { count: 9, fracMin: 0.5, fracMax: 0.74, size: 1.18, cr: 1.0, cg: 0.48, cb: 0.06 },
  { count: 10, fracMin: 0.76, fracMax: 0.98, size: 1.26, cr: 0.92, cg: 0.22, cb: 0.05 },
];

const _pos = new THREE.Vector3();
const _quat = new THREE.Quaternion();
const _euler = new THREE.Euler(0, 0, 0, 'YXZ');
const _scale = new THREE.Vector3();
const _mat4 = new THREE.Matrix4();
const _dirVec = new THREE.Vector3();
const _zAxis = new THREE.Vector3(0, 0, 1);

function createSoftFlameGlowTexture() {
  const size = 64;
  const data = new Uint8Array(size * size * 4);
  const center = (size - 1) * 0.5;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const dx = (x - center) / center;
      const dy = (y - center) / center;
      const r = Math.sqrt(dx * dx + dy * dy);
      const falloff = Math.max(0, 1 - r);
      const alpha = Math.pow(falloff, 1.45);
      const coreBoost = Math.min(1, Math.pow(falloff, 0.45) * 1.08);
      const idx = (y * size + x) * 4;
      data[idx] = Math.round(255 * coreBoost);
      data[idx + 1] = Math.round(250 * coreBoost);
      data[idx + 2] = Math.round(235 * Math.pow(falloff, 0.75));
      data[idx + 3] = Math.round(238 * alpha);
    }
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.minFilter = THREE.LinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

function createGunpowderSmokeTexture() {
  const size = 64;
  const data = new Uint8Array(size * size * 4);
  const center = (size - 1) * 0.5;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const dx = (x - center) / center;
      const dy = (y - center) / center;
      const ang = Math.atan2(dy, dx);
      const wisp = 0.9 + 0.06 * Math.sin(ang * 5.0 + 0.7) + 0.04 * Math.cos(ang * 8.0 - 1.2);
      const r = Math.sqrt(dx * dx + dy * dy) / wisp;
      const falloff = Math.max(0, 1 - r);
      const alpha = Math.pow(falloff, 1.65);
      const lum = Math.round(240 + 15 * Math.pow(falloff, 0.6));
      const idx = (y * size + x) * 4;
      data[idx] = lum;
      data[idx + 1] = lum;
      data[idx + 2] = lum;
      data[idx + 3] = Math.round(224 * alpha);
    }
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.minFilter = THREE.LinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

function createFlameTongueTexture() {
  const w = 64;
  const h = 64;
  const data = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) {
    const v = y / (h - 1);
    for (let x = 0; x < w; x++) {
      const u = (x / (w - 1)) * 2 - 1;
      const edgeFade = Math.max(0, 1 - u * u);
      const lengthFade = Math.sin(Math.min(1, v * 1.15) * Math.PI * 0.92) * (1 - v * 0.35);
      const streak = 0.82 + 0.18 * Math.sin(u * 14.0 + v * 6.0);
      const alpha = Math.max(0, Math.min(1, Math.pow(edgeFade, 1.15) * lengthFade * streak));

      // Gradient baked in sRGB: #FFF5B8 nozzle -> #FF8C1A mid -> #DC2626 outer tip
      let r;
      let g;
      let b;
      if (v < 0.3) {
        const k = v / 0.3;
        r = 255;
        g = Math.round(245 - 65 * k);
        b = Math.round(184 * (1 - k) + 32 * k);
      } else if (v < 0.72) {
        const k = (v - 0.3) / 0.42;
        r = Math.round(255 - 15 * k);
        g = Math.round(180 - 112 * k);
        b = Math.round(32 * (1 - k) + 14 * k);
      } else {
        const k = (v - 0.72) / 0.28;
        r = Math.round(240 - 35 * k);
        g = Math.round(68 * (1 - k) + 28 * k);
        b = 14;
      }

      const idx = (y * w + x) * 4;
      data[idx] = r;
      data[idx + 1] = g;
      data[idx + 2] = b;
      data[idx + 3] = Math.round(220 * alpha);
    }
  }
  const tex = new THREE.DataTexture(data, w, h, THREE.RGBAFormat);
  tex.minFilter = THREE.LinearFilter;
  tex.magFilter = THREE.LinearFilter;
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.needsUpdate = true;
  return tex;
}

/**
 * Builds a unit 60° sector fan geometry in the X-Z plane extending from Z = 0.11 to Z = 1.0.
 */
function createUnitConeFanGeometry() {
  const segs = 8;
  const positions = [];
  const uvs = [];
  const innerR = 0.11;
  const outerR = 1.0;

  for (let i = 0; i < segs; i++) {
    const f0 = i / segs;
    const f1 = (i + 1) / segs;
    const u0 = f0 * 2 - 1;
    const u1 = f1 * 2 - 1;

    const x0In = u0 * innerR * 0.55;
    const z0In = innerR;
    const x1In = u1 * innerR * 0.55;
    const z1In = innerR;

    const x0Out = u0 * outerR * 0.57735; // tan(30°) = 0.57735 -> exact 60° full cone angle!
    const z0Out = outerR;
    const x1Out = u1 * outerR * 0.57735;
    const z1Out = outerR;

    positions.push(
      x0In, 0, z0In,
      x0Out, 0, z0Out,
      x1Out, 0, z1Out,
      x0In, 0, z0In,
      x1Out, 0, z1Out,
      x1In, 0, z1In
    );
    uvs.push(
      f0, 0,
      f0, 1,
      f1, 1,
      f0, 0,
      f1, 1,
      f1, 0
    );
  }

  const geom = new THREE.BufferGeometry();
  geom.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geom.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geom.computeVertexNormals();
  return geom;
}

/**
 * Builds a 2-plane crossed 3D projectile BufferGeometry along +Z (tip + shaft + feathered fletching)
 * with baked vertex color shading so bamboo shafts (#D4A359) + bright fletching (#F3EAD8),
 * Singijeon glowing rocket tails (#FF6B1A), and cannon/arquebus tracers read crisply in 1 draw call.
 */
function createJoseonProjectileGeometry() {
  const pos = [];
  const col = [];

  const pushTri = (ax, ay, az, ac, bx, by, bz, bc, cx, cy, cz, cc) => {
    pos.push(ax, ay, az, bx, by, bz, cx, cy, cz);
    col.push(ac[0], ac[1], ac[2], bc[0], bc[1], bc[2], cc[0], cc[1], cc[2]);
    // Double-sided back face so fast-rotating orthographic views never cull thin fins
    pos.push(ax, ay, az, cx, cy, cz, bx, by, bz);
    col.push(ac[0], ac[1], ac[2], cc[0], cc[1], cc[2], bc[0], bc[1], bc[2]);
  };

  const tipCol = [1.08, 1.08, 1.08];
  const neckCol = [0.96, 0.94, 0.9];
  const shaftCol = [0.85, 0.79, 0.7];
  const fletchCol = [1.14, 1.12, 1.08];

  // Horizontal (X-Z) and Vertical (Y-Z) crossed silhouette planes
  for (let plane = 0; plane < 2; plane++) {
    const px = plane === 0 ? 1 : 0;
    const py = plane === 1 ? 1 : 0;

    // 1. Forged arrowhead / shot tip (+0.22 -> +0.50)
    pushTri(
      0, 0, 0.5, tipCol,
      -0.068 * px, -0.068 * py, 0.22, neckCol,
      0.068 * px, 0.068 * py, 0.22, neckCol
    );

    // 2. Slender shaft (+0.22 -> -0.26)
    pushTri(
      -0.032 * px, -0.032 * py, 0.24, shaftCol,
      -0.03 * px, -0.03 * py, -0.26, shaftCol,
      0.03 * px, 0.03 * py, -0.26, shaftCol
    );
    pushTri(
      -0.032 * px, -0.032 * py, 0.24, shaftCol,
      0.03 * px, 0.03 * py, -0.26, shaftCol,
      0.032 * px, 0.032 * py, 0.24, shaftCol
    );

    // 3. Feathered fletching / Singijeon rocket tail (-0.22 -> -0.50)
    pushTri(
      0, 0, -0.2, shaftCol,
      -0.082 * px, -0.082 * py, -0.48, fletchCol,
      0, 0, -0.5, fletchCol
    );
    pushTri(
      0, 0, -0.2, shaftCol,
      0, 0, -0.5, fletchCol,
      0.082 * px, 0.082 * py, -0.48, fletchCol
    );
  }

  const geom = new THREE.BufferGeometry();
  geom.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geom.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  geom.computeVertexNormals();
  return geom;
}

function classifyProjectileWeapon(pType, pr = null) {
  if (
    pr?.isAcid ||
    pType === 'arquebus' ||
    pType === 'spitter' ||
    pType === 'acid' ||
    pType === 'spit' ||
    pType === 'teppo' ||
    pType === 'matchlock'
  ) {
    return 'arquebus';
  }
  if (
    pType === 'ballista_tower' ||
    pType === 'ballista' ||
    pType === 'singijeon' ||
    pType === 'fire_arrow' ||
    pType === 'hwacha'
  ) {
    return 'ballista_tower';
  }
  if (pType === 'sniper' || pType === 'chongtong' || pType === 'hand_cannon') {
    return 'sniper';
  }
  if (
    pType === 'pike_thrust' ||
    pType === 'soldier' ||
    pType === 'pike' ||
    pType === 'melee_glint'
  ) {
    return 'pike_thrust';
  }
  return 'ranger';
}

export class ParticleManager3D {
  /**
   * @param {THREE.Scene} scene
   */
  constructor(scene) {
    this.scene = scene;
    this._animClock = 0;

    // 1A. Horizontal Volumetric 60° Flame Cone Plume Sheet (NormalBlending, opacity 0.56 <= 0.64)
    this.tongueTex = createFlameTongueTexture();
    this.tongueGeom = createUnitConeFanGeometry();
    this.tongueMat = new THREE.MeshBasicMaterial({
      map: this.tongueTex,
      color: 0xffffff,
      transparent: true,
      opacity: 0.56,
      blending: THREE.NormalBlending,
      depthWrite: false,
      depthTest: true,
      side: THREE.DoubleSide,
    });
    this.tongueMesh = new THREE.InstancedMesh(this.tongueGeom, this.tongueMat, MAX_FLAME_TONGUES);
    this.tongueMesh.name = 'particles_flame_cone_sheets';
    this.tongueMesh.frustumCulled = false;
    this.tongueMesh.castShadow = false;
    this.tongueMesh.receiveShadow = false;
    this.tongueMesh.renderOrder = 31;
    this.tongueMesh.count = 0;
    this.tongueMesh.visible = false;
    this.tongueMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.scene.add(this.tongueMesh);

    // 1B. Billboard Radial Flame Puff Sprites (NormalBlending, opacity 0.64 -> V-05 wall & HP readability!)
    this.flameTex = createSoftFlameGlowTexture();
    this.flameGeom = new THREE.PlaneGeometry(1.0, 1.0);
    this.flameMat = new THREE.MeshBasicMaterial({
      map: this.flameTex,
      color: 0xffffff,
      transparent: true,
      opacity: 0.64,
      blending: THREE.NormalBlending,
      depthWrite: false,
      depthTest: true,
      side: THREE.DoubleSide,
    });
    this.flameMesh = new THREE.InstancedMesh(this.flameGeom, this.flameMat, MAX_FLAME_PUFFS);
    this.flameMesh.name = 'particles_flame_cones';
    this.flameMesh.frustumCulled = false;
    this.flameMesh.castShadow = false;
    this.flameMesh.receiveShadow = false;
    this.flameMesh.renderOrder = 32;
    this.flameMesh.count = 0;
    this.flameMesh.visible = false;
    this.flameMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.flameMesh.instanceColor = new THREE.InstancedBufferAttribute(
      new Float32Array(MAX_FLAME_PUFFS * 3).fill(1),
      3
    );
    this.flameMesh.instanceColor.setUsage(THREE.DynamicDrawUsage);
    this.scene.add(this.flameMesh);

    this.flames = new Array(MAX_FLAME_PUFFS);
    for (let i = 0; i < MAX_FLAME_PUFFS; i++) {
      this.flames[i] = {
        active: false,
        x: 0,
        y: 0,
        z: 0,
        vx: 0,
        vy: 0,
        vz: 0,
        age: 0,
        life: 0.36,
        startSize: 0.45,
        endSize: 1.15,
      };
    }
    this.flameCursor = 0;
    this.activeFlameCount = 0;
    this._activeConesThisFrame = [];

    // 2. 1592 Joseon & Sengoku Projectiles Pool (Gakgung Arrows, Pike Glints, Chongtong Shots,
    //    Singijeon Rocket Fire-Arrows & Tanegashima Arquebus Lead-Shot Tracers)
    this.boltGeom = createJoseonProjectileGeometry();
    this.boltMat = new THREE.MeshBasicMaterial({
      color: 0xffffff,
      vertexColors: true,
      transparent: true,
      opacity: 0.94,
      depthWrite: false,
    });
    this.boltMesh = new THREE.InstancedMesh(this.boltGeom, this.boltMat, MAX_BOLTS);
    this.boltMesh.name = 'particles_joseon_projectiles';
    this.boltMesh.frustumCulled = false;
    this.boltMesh.castShadow = false;
    this.boltMesh.receiveShadow = false;
    this.boltMesh.renderOrder = 28;
    this.boltMesh.count = 0;
    this.boltMesh.visible = false;
    this.boltMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.boltMesh.instanceColor = new THREE.InstancedBufferAttribute(
      new Float32Array(MAX_BOLTS * 3).fill(1),
      3
    );
    this.boltMesh.instanceColor.setUsage(THREE.DynamicDrawUsage);
    this.scene.add(this.boltMesh);

    // Zero-allocation pre-allocated transient projectile ring buffer
    this.boltsPool = new Array(MAX_BOLTS);
    for (let i = 0; i < MAX_BOLTS; i++) {
      this.boltsPool[i] = {
        active: false,
        x: 0,
        y: 0,
        z: 0,
        vx: 0,
        vy: 0,
        vz: 0,
        age: 0,
        life: 0.3,
        weapon: 'ranger',
      };
    }
    this.boltCursor = 0;

    // 3. Black-Powder Gunsmoke, Muzzle Flash & Singijeon Ember Trail Pool
    //    (Replaces toxic green zombie acid globs completely while keeping draw calls identical!)
    this.smokeTex = createGunpowderSmokeTexture();
    this.smokeGeom = new THREE.PlaneGeometry(1.0, 1.0);
    this.smokeMat = new THREE.MeshBasicMaterial({
      map: this.smokeTex,
      color: 0xffffff,
      transparent: true,
      opacity: 0.52,
      blending: THREE.NormalBlending,
      depthWrite: false,
      depthTest: true,
      side: THREE.DoubleSide,
    });
    this.smokeMesh = new THREE.InstancedMesh(this.smokeGeom, this.smokeMat, MAX_SMOKE_PUFFS);
    this.smokeMesh.name = 'particles_gunpowder_smoke_and_flash';
    this.smokeMesh.frustumCulled = false;
    this.smokeMesh.castShadow = false;
    this.smokeMesh.receiveShadow = false;
    this.smokeMesh.renderOrder = 29;
    this.smokeMesh.count = 0;
    this.smokeMesh.visible = false;
    this.smokeMesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.smokeMesh.instanceColor = new THREE.InstancedBufferAttribute(
      new Float32Array(MAX_SMOKE_PUFFS * 3).fill(1),
      3
    );
    this.smokeMesh.instanceColor.setUsage(THREE.DynamicDrawUsage);
    this.scene.add(this.smokeMesh);
    // Alias for backwards compatibility with any external reference checks
    this.acidMesh = this.smokeMesh;

    this.smokesPool = new Array(MAX_SMOKE_PUFFS);
    for (let i = 0; i < MAX_SMOKE_PUFFS; i++) {
      this.smokesPool[i] = {
        active: false,
        x: 0,
        y: 0,
        z: 0,
        vx: 0,
        vy: 0,
        vz: 0,
        age: 0,
        life: 0.35,
        startSize: 0.22,
        endSize: 0.62,
        cr: 0.85,
        cg: 0.87,
        cb: 0.9,
        isFlash: false,
      };
    }
    this.smokeCursor = 0;

    this._emitterTimers = new Map();
    this._seenEventIds = new Set();
    this._seenProjIds = new Set();
    this._coneDedupScratch = new Set();
    this._seenArraysScratch = new Set();
    this._effectArraysScratch = [null, null, null, null, null];
    this._stateProjectiles = null;
    this._getWorldElevationAt = null;
  }

  /**
   * Emits animated flame particles along a directional cone fan at wall-clearing turret height.
   */
  spawnFlameCone({
    x,
    y = 1.55,
    z,
    dirX = 0,
    dirZ = 1,
    range = 5.5,
    coneAngleDeg = 60,
    instantFill = false,
  }) {
    const len = Math.hypot(dirX, dirZ) || 1;
    const nx = dirX / len;
    const nz = dirZ / len;
    const baseYaw = Math.atan2(nx, nz);
    const halfConeRad = ((coneAngleDeg * Math.PI) / 180) * 0.5;
    const puffCount = 22;
    const travelDist = Math.max(1.8, range - 0.55);

    for (let i = 0; i < puffCount; i++) {
      const fanFrac = (i / (puffCount - 1)) * 2 - 1;
      const jitterAngle = (((i * 73) % 19) / 19 - 0.5) * 0.1;
      const yaw = baseYaw + fanFrac * halfConeRad + jitterAngle;
      const fx = Math.sin(yaw);
      const fz = Math.cos(yaw);

      const staggerFrac = instantFill
        ? ((i * 7) % puffCount) / puffCount
        : (((i * 5) % 11) / 11) * 0.38;

      const life = 0.36 + (i % 5) * 0.035;
      const speed = travelDist / life;
      const startDist = 0.55 + staggerFrac * travelDist * 0.85;

      const slot = this.flames[this.flameCursor];
      this.flameCursor = (this.flameCursor + 1) % MAX_FLAME_PUFFS;

      slot.active = true;
      slot.x = x + fx * startDist;
      slot.y = y - staggerFrac * 0.12 + ((i % 3) - 1) * 0.04;
      slot.z = z + fz * startDist;
      slot.vx = fx * speed * (1 - staggerFrac * 0.3);
      slot.vy = 0.14 + (i % 3) * 0.05;
      slot.vz = fz * speed * (1 - staggerFrac * 0.3);
      slot.age = staggerFrac * life * 0.8;
      slot.life = life;
      slot.startSize = 0.48;
      slot.endSize = Math.min(1.28, 0.65 + range * 0.11);
    }
  }

  _allocSmokePuff(
    x,
    y,
    z,
    vx,
    vy,
    vz,
    life,
    startSize,
    endSize,
    cr,
    cg,
    cb,
    isFlash = false
  ) {
    const s = this.smokesPool[this.smokeCursor];
    this.smokeCursor = (this.smokeCursor + 1) % MAX_SMOKE_PUFFS;
    s.active = true;
    s.x = x;
    s.y = y;
    s.z = z;
    s.vx = vx;
    s.vy = vy;
    s.vz = vz;
    s.age = 0;
    s.life = life;
    s.startSize = startSize;
    s.endSize = endSize;
    s.cr = cr;
    s.cg = cg;
    s.cb = cb;
    s.isFlash = isFlash;
  }

  /**
   * Emits authentic 1592 black-powder muzzle flash + translucent grey-white gunsmoke
   * (or Singijeon rocket launch ember plume) at firing origin.
   */
  spawnMuzzleFlashAndSmoke(x, y, z, dx, dz, weapon = 'arquebus') {
    const len = Math.hypot(dx, dz) || 1;
    const nx = dx / len;
    const nz = dz / len;
    const mx = x + nx * 0.34;
    const mz = z + nz * 0.34;

    if (weapon === 'ballista_tower') {
      // Singijeon (신기전) rocket launch ember burst + warm propellant smoke
      this._allocSmokePuff(mx, y, mz, nx * 1.4, 0.18, nz * 1.4, 0.16, 0.34, 0.56, 1.0, 0.45, 0.11, true);
      this._allocSmokePuff(
        x - nx * 0.18,
        y + 0.06,
        z - nz * 0.18,
        -nx * 0.55,
        0.42,
        -nz * 0.55,
        0.42,
        0.28,
        0.74,
        0.84,
        0.78,
        0.72,
        false
      );
      return;
    }

    const isChongtong = weapon === 'sniper';
    // 1. Warm orange-gold muzzle flash (#FFA938 / #FFD166)
    this._allocSmokePuff(
      mx,
      y,
      mz,
      nx * 1.6,
      0.08,
      nz * 1.6,
      isChongtong ? 0.13 : 0.1,
      isChongtong ? 0.32 : 0.24,
      isChongtong ? 0.54 : 0.4,
      1.0,
      isChongtong ? 0.82 : 0.68,
      isChongtong ? 0.38 : 0.22,
      true
    );

    // 2. Translucent grey-white black-powder smoke puffs
    const smokeR = isChongtong ? 0.92 : 0.84;
    const smokeG = isChongtong ? 0.94 : 0.86;
    const smokeB = isChongtong ? 0.96 : 0.89;
    this._allocSmokePuff(
      mx + nx * 0.14,
      y + 0.04,
      mz + nz * 0.14,
      nx * 0.95 - nz * 0.18,
      0.38,
      nz * 0.95 + nx * 0.18,
      isChongtong ? 0.46 : 0.38,
      isChongtong ? 0.26 : 0.2,
      isChongtong ? 0.78 : 0.58,
      smokeR,
      smokeG,
      smokeB,
      false
    );
    this._allocSmokePuff(
      mx + nx * 0.04,
      y + 0.08,
      mz + nz * 0.04,
      nx * 0.48 + nz * 0.16,
      0.52,
      nz * 0.48 - nx * 0.16,
      isChongtong ? 0.52 : 0.42,
      0.18,
      isChongtong ? 0.68 : 0.52,
      smokeR * 0.95,
      smokeG * 0.95,
      smokeB * 0.96,
      false
    );
  }

  spawnBallisticTracer({ x, y = 1.1, z, tx, ty = 0.8, tz, kind = 'ranger' }) {
    const weapon = classifyProjectileWeapon(kind, null);
    const dx = tx - x;
    const dy = ty - y;
    const dz = tz - z;
    const dist = Math.hypot(dx, dy, dz) || 1;
    const nx = dx / dist;
    const ny = dy / dist;
    const nz = dz / dist;

    const slot = this.boltsPool[this.boltCursor];
    this.boltCursor = (this.boltCursor + 1) % MAX_BOLTS;
    slot.active = true;
    slot.age = 0;
    slot.weapon = weapon;

    if (weapon === 'pike_thrust') {
      // Short-lived subtle silver-steel spear-tip glint (never a long rifle laser!)
      const reach = Math.min(0.85, dist);
      const life = 0.12;
      const spd = Math.max(2.5, reach / life);
      slot.x = x + nx * 0.35;
      slot.y = y;
      slot.z = z + nz * 0.35;
      slot.vx = nx * spd;
      slot.vy = ny * spd;
      slot.vz = nz * spd;
      slot.life = life;
      return;
    }

    const speed =
      weapon === 'sniper'
        ? 42
        : weapon === 'arquebus'
          ? 36
          : weapon === 'ballista_tower'
            ? 28
            : 24;

    slot.x = x;
    slot.y = y;
    slot.z = z;
    slot.vx = nx * speed;
    slot.vy = ny * speed;
    slot.vz = nz * speed;
    slot.life = Math.min(0.68, Math.max(0.1, dist / speed));

    if (weapon === 'arquebus' || weapon === 'sniper' || weapon === 'ballista_tower') {
      this.spawnMuzzleFlashAndSmoke(x, y, z, dx, dz, weapon);
    }
  }

  /**
   * Backwards-compatible spitter/arquebus hook: emits a crisp Tanegashima Matchlock Arquebus
   * lead-shot tracer + warm orange-gold muzzle flash + black-powder smoke (ZERO green acid!).
   */
  spawnAcidGlob({ x, y = 1.05, z, tx, ty = 0.85, tz }) {
    this.spawnBallisticTracer({
      x,
      y,
      z,
      tx,
      ty,
      tz,
      kind: 'arquebus',
    });
  }

  /**
   * Synchronizes active flame cones, firing flame_towers / pyro_mechs, and 1592 projectiles from state.
   * NEVER mutates or splices state.flameEvents so paused/settled capture frames always render full cones!
   */
  syncFromState(state, dt, getWorldElevationAt = null, resolveBuildingCoords = null) {
    this._activeConesThisFrame.length = 0;
    if (!state) return;

    this._getWorldElevationAt = getWorldElevationAt;
    const coneDedup = this._coneDedupScratch;
    coneDedup.clear();

    const registerActiveCone = (cx, cy, cz, dx, dz, range, coneAngleDeg, key) => {
      if (!Number.isFinite(cx) || !Number.isFinite(cz)) return;
      const dedupKey = ((Math.round(cx * 2) & 0x7fff) << 15) | (Math.round(cz * 2) & 0x7fff);
      if (coneDedup.has(dedupKey)) return;
      coneDedup.add(dedupKey);

      const len = Math.hypot(dx, dz);
      const nx = len > 1e-5 ? dx / len : 1;
      const nz = len > 1e-5 ? dz / len : 0;

      // Align with flame_tower.glb twin nozzles (~1.55m, clearing 1.08m wall_stone ramparts)
      const groundY = getWorldElevationAt ? getWorldElevationAt(cx, cz) : 0;
      const nozzleY =
        typeof cy === 'number' && Number.isFinite(cy)
          ? Math.max(groundY + 1.24, Math.min(groundY + 1.65, cy))
          : groundY + 1.55;

      this._activeConesThisFrame.push({
        x: cx,
        y: nozzleY,
        z: cz,
        nx,
        nz,
        yaw: Math.atan2(nx, nz),
        range: Math.max(2.5, range || 5.5),
        coneAngleDeg: coneAngleDeg || 60,
      });

      const timer = (this._emitterTimers.get(key) || 0) - Math.max(dt || 0, 0.016);
      if (timer <= 0) {
        this.spawnFlameCone({
          x: cx,
          y: nozzleY,
          z: cz,
          dirX: nx,
          dirZ: nz,
          range: Math.max(2.5, range || 5.5),
          coneAngleDeg: coneAngleDeg || 60,
          instantFill: (dt || 0) === 0 || this.activeFlameCount === 0,
        });
        this._emitterTimers.set(key, 0.11);
      } else {
        this._emitterTimers.set(key, timer);
      }
    };

    // 1. Read explicit state.flameEvents / flameCones / flameEffects / effects (deduplicating aliased arrays!)
    const seenArrays = this._seenArraysScratch;
    seenArrays.clear();
    const effectArrays = this._effectArraysScratch;
    effectArrays[0] = state.flameEvents;
    effectArrays[1] = state.flameCones;
    effectArrays[2] = state.flameEffects;
    effectArrays[3] = state.combatEffects;
    effectArrays[4] = state.effects;

    for (const arr of effectArrays) {
      if (!Array.isArray(arr) || seenArrays.has(arr)) continue;
      seenArrays.add(arr);

      for (let i = 0; i < arr.length; i++) {
        const ef = arr[i];
        if (!ef) continue;
        if (typeof ef.ttl === 'number' && ef.ttl <= 0) continue;

        const eType = ef.type || ef.kind || 'flame_cone';
        const isFlame =
          eType === 'flame' ||
          eType === 'flame_cone' ||
          eType === 'flame_tower' ||
          eType === 'pyro_mech' ||
          ef.coneAngleDeg !== undefined ||
          ef.angleDeg !== undefined ||
          ef.coneAngle !== undefined ||
          arr === state.flameEvents ||
          arr === state.flameCones ||
          arr === state.flameEffects;

        if (isFlame) {
          const ex = ef.x ?? ef.cx ?? 0;
          const ez = ef.z ?? ef.cz ?? 0;
          const angle = ef.angle ?? ef.yaw ?? ef.facingYaw ?? 0;
          let dx = ef.dirX ?? ef.dx;
          let dz = ef.dirZ ?? ef.dz;
          if (dx === undefined || dz === undefined) {
            if (ef.tx !== undefined && ef.tz !== undefined) {
              dx = ef.tx - ex;
              dz = ef.tz - ez;
            } else if (ef.angle !== undefined) {
              dx = Math.cos(angle);
              dz = Math.sin(angle);
            } else {
              dx = Math.sin(angle);
              dz = Math.cos(angle);
            }
          }
          const range = ef.range ?? 5.5;
          const coneDeg = ef.coneAngleDeg ?? ef.angleDeg ?? ef.coneAngle ?? 60;
          registerActiveCone(
            ex,
            ef.y,
            ez,
            dx,
            dz,
            range,
            coneDeg,
            `ev_${ef.id ?? i}_${ex.toFixed(1)}_${ez.toFixed(1)}`
          );
        } else if (
          eType === 'arquebus' ||
          eType === 'spitter' ||
          eType === 'acid' ||
          eType === 'spit' ||
          eType === 'teppo'
        ) {
          const evId = ef.id;
          if (evId === undefined || !this._seenEventIds.has(evId)) {
            if (evId !== undefined) this._seenEventIds.add(evId);
            this.spawnBallisticTracer({
              x: ef.x,
              y: ef.y ?? 1.05,
              z: ef.z,
              tx: ef.tx ?? ef.targetX ?? ef.x,
              ty: ef.ty ?? ef.targetY ?? 0.85,
              tz: ef.tz ?? ef.targetZ ?? ef.z,
              kind: 'arquebus',
            });
          }
        } else if (
          eType === 'bolt' ||
          eType === 'arrow' ||
          eType === 'ranger' ||
          eType === 'sniper' ||
          eType === 'chongtong' ||
          eType === 'ballista_tower' ||
          eType === 'singijeon' ||
          eType === 'fire_arrow' ||
          eType === 'pike_thrust' ||
          eType === 'soldier' ||
          eType === 'tracer' ||
          eType === 'shot'
        ) {
          const evId = ef.id;
          if (evId === undefined || !this._seenEventIds.has(evId)) {
            if (evId !== undefined) this._seenEventIds.add(evId);
            const rawKind = ef.sourceType || ef.weapon || eType;
            this.spawnBallisticTracer({
              x: ef.x,
              y: ef.y ?? 1.1,
              z: ef.z,
              tx: ef.tx ?? ef.targetX ?? ef.x,
              ty: ef.ty ?? ef.targetY ?? 0.8,
              tz: ef.tz ?? ef.targetZ ?? ef.z,
              kind: rawKind,
            });
          }
        }
      }
    }

    // 2. Detect firing flame_tower buildings directly from state.buildings
    const buildings = Array.isArray(state.buildings)
      ? state.buildings
      : state.buildings instanceof Map
        ? Array.from(state.buildings.values())
        : [];

    for (let i = 0; i < buildings.length; i++) {
      const b = buildings[i];
      if (!b || b._removed || b.hp <= 0) continue;
      const bType = b.type || b.typeId || b.buildingId;
      if (bType !== 'flame_tower') continue;

      const isFiring =
        Boolean(b.isFiring) ||
        Boolean(b.firing) ||
        (typeof b.flameTimer === 'number' && b.flameTimer > 0) ||
        (typeof b.attackFlashTimer === 'number' && b.attackFlashTimer > 0) ||
        (typeof b.attackAnimTimer === 'number' && b.attackAnimTimer > 0) ||
        Boolean(b.justFired);

      if (!isFiring) continue;

      let cx = b.cx ?? b.x ?? 0;
      let cz = b.cz ?? b.z ?? 0;
      if (resolveBuildingCoords) {
        const c = resolveBuildingCoords(b);
        cx = c.cx;
        cz = c.cz;
      }
      const elev = getWorldElevationAt ? getWorldElevationAt(cx, cz) : b.y || 0;
      const tx = b.targetX ?? b.target?.x;
      const tz = b.targetZ ?? b.target?.z;
      const yaw = b.facingYaw ?? b.aimAngle ?? b.rotY ?? b.facing ?? 0;
      const dx = b.dirX ?? (tx !== undefined ? tx - cx : Math.sin(yaw));
      const dz = b.dirZ ?? (tz !== undefined ? tz - cz : Math.cos(yaw));
      const range = (b.range || 5.5) + (elev >= 2.0 ? 2.0 : 0);

      registerActiveCone(cx, elev + 1.55, cz, dx, dz, range, 60, `ft_${b.id ?? i}`);
    }

    // 3. Detect firing pyro_mech units directly from friendly units
    const friendlyList = Array.isArray(state.friendlyUnits)
      ? state.friendlyUnits
      : Array.isArray(state.units?.friendly)
        ? state.units.friendly
        : Array.isArray(state.units)
          ? state.units
          : [];

    for (let i = 0; i < friendlyList.length; i++) {
      const u = friendlyList[i];
      if (!u || u.hp <= 0) continue;
      const uType = u.type || u.typeId || u.unitId;
      if (uType !== 'pyro_mech') continue;

      const isFiring =
        Boolean(u.isFiring) ||
        Boolean(u.firing) ||
        (typeof u.flameTimer === 'number' && u.flameTimer > 0) ||
        (typeof u.attackFlashTimer === 'number' && u.attackFlashTimer > 0) ||
        (typeof u.attackAnimTimer === 'number' && u.attackAnimTimer > 0);

      if (!isFiring) continue;

      const ux = u.x ?? 0;
      const uz = u.z ?? 0;
      const elev = getWorldElevationAt ? getWorldElevationAt(ux, uz) : u.y || 0;
      const tx = u.targetX ?? u.target?.x;
      const tz = u.targetZ ?? u.target?.z;
      const yaw = u.facingYaw ?? u.rotY ?? u.rotation ?? u.angle ?? u.facing ?? 0;
      const dx = u.dirX ?? (tx !== undefined ? tx - ux : Math.sin(yaw));
      const dz = u.dirZ ?? (tz !== undefined ? tz - uz : Math.cos(yaw));
      const range = (u.range || 4.5) + (elev >= 2.0 ? 2.0 : 0);

      registerActiveCone(ux, elev + 1.26, uz, dx, dz, range, 50, `pm_${u.id ?? i}`);
    }

    if (this._seenEventIds.size > 2000) {
      this._seenEventIds.clear();
    }
    if (this._seenProjIds.size > 2000) {
      this._seenProjIds.clear();
    }

    this._stateProjectiles = Array.isArray(state.projectiles) ? state.projectiles : null;
    if (this._stateProjectiles) {
      for (let i = 0; i < this._stateProjectiles.length; i++) {
        const pr = this._stateProjectiles[i];
        if (!pr) continue;
        const pid = pr.id;
        if (pid !== undefined && !this._seenProjIds.has(pid)) {
          this._seenProjIds.add(pid);
          const pType = pr.type || pr.kind || pr.sourceType || '';
          const weapon = classifyProjectileWeapon(pType, pr);
          if (weapon === 'arquebus' || weapon === 'sniper' || weapon === 'ballista_tower') {
            const px = pr.sx ?? pr.startX ?? pr.x ?? 0;
            const pz = pr.sz ?? pr.startZ ?? pr.z ?? 0;
            const py =
              pr.sy ??
              pr.y ??
              (getWorldElevationAt ? getWorldElevationAt(px, pz) + 1.05 : 1.05);
            const dx = pr.vx ?? (pr.tx !== undefined ? pr.tx - px : 0);
            const dz = pr.vz ?? (pr.tz !== undefined ? pr.tz - pz : 1);
            this.spawnMuzzleFlashAndSmoke(px, py, pz, dx, dz, weapon);
          }
        }
      }
    }
  }

  _writeProjectileStyle(weapon, bColArr, cOff) {
    if (weapon === 'ballista_tower') {
      // 조선 신기전 화차 포루: fiery Singijeon rocket fire-arrow (#FF6B1A glowing rocket tail)
      _scale.set(1.42, 1.42, 2.02);
      bColArr[cOff] = 1.0;
      bColArr[cOff + 1] = 0.42;
      bColArr[cOff + 2] = 0.1;
    } else if (weapon === 'sniper') {
      // 조선 승자총통 사수: blazing bronze-cannon iron shot (#FFD166 bright core)
      _scale.set(1.18, 1.18, 1.45);
      bColArr[cOff] = 1.0;
      bColArr[cOff + 1] = 0.82;
      bColArr[cOff + 2] = 0.4;
    } else if (weapon === 'arquebus') {
      // 왜군 다네가시마 조총병: crisp matchlock lead-shot tracer (warm amber-gold + lead glint)
      _scale.set(0.76, 0.76, 1.18);
      bColArr[cOff] = 1.0;
      bColArr[cOff + 1] = 0.84;
      bColArr[cOff + 2] = 0.54;
    } else if (weapon === 'pike_thrust') {
      // 관군 장창·방패병: subtle short-lived silver-steel spear-tip glint
      _scale.set(0.66, 0.66, 0.6);
      bColArr[cOff] = 0.86;
      bColArr[cOff + 1] = 0.9;
      bColArr[cOff + 2] = 0.95;
    } else {
      // 조선 각궁수 (ranger): natural bamboo/wood arrow shaft (#D4A359) + bright fletching (#F3EAD8)
      _scale.set(0.78, 0.78, 1.54);
      bColArr[cOff] = 0.88;
      bColArr[cOff + 1] = 0.73;
      bColArr[cOff + 2] = 0.46;
    }
  }

  /**
   * Steps particle simulation and writes batched volumetric 60° flame cones, puffs,
   * 1592 Joseon/Sengoku projectiles, and black-powder gunsmoke / muzzle-flash sprites.
   * @param {number} dt
   * @param {THREE.Camera} camera
   */
  update(dt, camera) {
    const stepDt = Math.max(0, Math.min(0.05, dt || 0));
    this._animClock += stepDt > 0 ? stepDt : 0.016;
    const camQuat = camera ? camera.quaternion : _quat;

    let flameIdx = 0;
    let tongueIdx = 0;
    const fMatArr = this.flameMesh.instanceMatrix.array;
    const fColArr = this.flameMesh.instanceColor.array;
    const tMatArr = this.tongueMesh.instanceMatrix.array;

    // 1A. Render layered 28-sprite + volumetric fan plume for every currently active flame cone (V-05)!
    for (let cIdx = 0; cIdx < this._activeConesThisFrame.length; cIdx++) {
      const cone = this._activeConesThisFrame[cIdx];
      const halfConeRad = ((cone.coneAngleDeg * Math.PI) / 180) * 0.5;
      const widthScale = Math.tan(halfConeRad) / 0.57735;

      if (tongueIdx + 1 < MAX_FLAME_TONGUES) {
        for (let layer = 0; layer < 2; layer++) {
          const flutter = 1.0 + 0.04 * Math.sin(this._animClock * 19 + cIdx * 3.1 + layer * 2.2);
          _pos.set(cone.x, cone.y + (layer === 0 ? 0.04 : -0.08), cone.z);
          _euler.set(0.035, cone.yaw + (layer === 0 ? 0.025 : -0.025), 0);
          _quat.setFromEuler(_euler);
          _scale.set(
            cone.range * widthScale * (layer === 0 ? 1.0 : 0.84) * flutter,
            1,
            cone.range * (layer === 0 ? 1.0 : 0.92) * flutter
          );
          _mat4.compose(_pos, _quat, _scale);
          _mat4.toArray(tMatArr, tongueIdx * 16);
          tongueIdx++;
        }
      }

      for (let r = 0; r < FLAME_CONE_RINGS.length; r++) {
        const rg = FLAME_CONE_RINGS[r];
        for (let s = 0; s < rg.count && flameIdx < MAX_FLAME_PUFFS; s++) {
          const u = rg.count === 1 ? 0 : (s / (rg.count - 1)) * 2 - 1;
          const subJitter = (((s * 37 + r * 13 + cIdx * 7) % 11) / 11 - 0.5) * 0.09;
          const rayYaw = cone.yaw + (u * 0.94 + subJitter) * halfConeRad;
          const radialT =
            rg.fracMin +
            (rg.fracMax - rg.fracMin) * (((s * 5 + r * 3) % rg.count) / Math.max(1, rg.count - 1));
          const pulseDist =
            radialT * cone.range +
            0.12 * Math.sin(this._animClock * 16 + s * 1.7 + r * 2.3);

          const px = cone.x + Math.sin(rayYaw) * pulseDist;
          const pz = cone.z + Math.cos(rayYaw) * pulseDist;
          const py = cone.y + 0.04 - radialT * 0.16 + ((s % 3) - 1) * 0.04;
          const sz = rg.size * (0.92 + 0.12 * Math.sin(this._animClock * 21 + s * 2.9));

          _pos.set(px, py, pz);
          _scale.set(sz, sz, sz);
          _mat4.compose(_pos, camQuat, _scale);
          _mat4.toArray(fMatArr, flameIdx * 16);

          const cOff = flameIdx * 3;
          fColArr[cOff] = rg.cr;
          fColArr[cOff + 1] = rg.cg;
          fColArr[cOff + 2] = rg.cb;
          flameIdx++;
        }
      }
    }

    // 1B. Step trailing animated flame particles
    for (let i = 0; i < MAX_FLAME_PUFFS; i++) {
      const p = this.flames[i];
      if (!p.active) continue;

      p.age += stepDt;
      if (p.age >= p.life) {
        p.active = false;
        continue;
      }
      if (flameIdx >= MAX_FLAME_PUFFS) continue;

      p.x += p.vx * stepDt;
      p.y += p.vy * stepDt;
      p.z += p.vz * stepDt;

      const t = Math.max(0, Math.min(1, p.age / p.life));
      const size = p.startSize + (p.endSize - p.startSize) * t;
      const tipFade = t > 0.78 ? 1 - ((t - 0.78) / 0.22) * 0.42 : 1.0;

      _pos.set(p.x, p.y, p.z);
      _scale.set(size * tipFade, size * tipFade, size * tipFade);
      _mat4.compose(_pos, camQuat, _scale);
      _mat4.toArray(fMatArr, flameIdx * 16);

      let cr;
      let cg;
      let cb;
      if (t < 0.26) {
        const k = t / 0.26;
        cr = 1.0;
        cg = 0.96 - 0.28 * k;
        cb = 0.72 * (1 - k) + 0.16 * k;
      } else if (t < 0.68) {
        const k = (t - 0.26) / 0.42;
        cr = 1.0 - 0.06 * k;
        cg = 0.68 - 0.42 * k;
        cb = 0.16 * (1 - k) + 0.05 * k;
      } else {
        const k = (t - 0.68) / 0.32;
        cr = 0.94 - 0.28 * k;
        cg = 0.26 * (1 - k) + 0.08 * k;
        cb = 0.05;
      }

      const cOff = flameIdx * 3;
      fColArr[cOff] = cr;
      fColArr[cOff + 1] = cg;
      fColArr[cOff + 2] = cb;
      flameIdx++;
    }

    this.tongueMesh.count = tongueIdx;
    this.tongueMesh.visible = tongueIdx > 0;
    if (tongueIdx > 0) {
      if (typeof this.tongueMesh.instanceMatrix.clearUpdateRanges === 'function') {
        this.tongueMesh.instanceMatrix.clearUpdateRanges();
        this.tongueMesh.instanceMatrix.addUpdateRange(0, tongueIdx * 16);
      }
      this.tongueMesh.instanceMatrix.needsUpdate = true;
    }

    this.activeFlameCount = flameIdx;
    this.flameMesh.count = flameIdx;
    this.flameMesh.visible = flameIdx > 0;
    if (flameIdx > 0) {
      if (typeof this.flameMesh.instanceMatrix.clearUpdateRanges === 'function') {
        this.flameMesh.instanceMatrix.clearUpdateRanges();
        this.flameMesh.instanceMatrix.addUpdateRange(0, flameIdx * 16);
        this.flameMesh.instanceColor.clearUpdateRanges();
        this.flameMesh.instanceColor.addUpdateRange(0, flameIdx * 3);
      }
      this.flameMesh.instanceMatrix.needsUpdate = true;
      this.flameMesh.instanceColor.needsUpdate = true;
    }

    // 2. Update 1592 Joseon & Sengoku Projectiles + Black-Powder Smoke & Singijeon Ember Trails
    let boltIdx = 0;
    let smokeIdx = 0;
    const bMatArr = this.boltMesh.instanceMatrix.array;
    const bColArr = this.boltMesh.instanceColor.array;
    const sMatArr = this.smokeMesh.instanceMatrix.array;
    const sColArr = this.smokeMesh.instanceColor.array;

    const appendInFlightTrailPuff = (px, py, pz, dirX, dirY, dirZ, weapon) => {
      if (smokeIdx >= MAX_SMOKE_PUFFS) return;
      if (weapon === 'ballista_tower') {
        // Fiery Singijeon (#FF6B1A) rocket tail glow + trailing ember streak
        _pos.set(px - dirX * 0.85, py - dirY * 0.85, pz - dirZ * 0.85);
        const emberSz = 0.42 + 0.06 * Math.sin(this._animClock * 28.0 + px * 3.1);
        _scale.set(emberSz, emberSz, emberSz);
        _mat4.compose(_pos, camQuat, _scale);
        _mat4.toArray(sMatArr, smokeIdx * 16);
        const cOff = smokeIdx * 3;
        sColArr[cOff] = 1.0;
        sColArr[cOff + 1] = 0.44;
        sColArr[cOff + 2] = 0.11;
        smokeIdx++;

        if (smokeIdx < MAX_SMOKE_PUFFS) {
          _pos.set(px - dirX * 1.45, py - dirY * 1.45 + 0.04, pz - dirZ * 1.45);
          _scale.set(0.36, 0.36, 0.36);
          _mat4.compose(_pos, camQuat, _scale);
          _mat4.toArray(sMatArr, smokeIdx * 16);
          const c2 = smokeIdx * 3;
          sColArr[c2] = 0.92;
          sColArr[c2 + 1] = 0.56;
          sColArr[c2 + 2] = 0.24;
          smokeIdx++;
        }
      } else if (weapon === 'sniper' || weapon === 'arquebus') {
        // Subtle trailing gunpowder smoke wisp behind Chongtong iron shot & Tanegashima lead shot
        _pos.set(px - dirX * 0.62, py - dirY * 0.62 + 0.02, pz - dirZ * 0.62);
        const wispSz = weapon === 'sniper' ? 0.32 : 0.24;
        _scale.set(wispSz, wispSz, wispSz);
        _mat4.compose(_pos, camQuat, _scale);
        _mat4.toArray(sMatArr, smokeIdx * 16);
        const cOff = smokeIdx * 3;
        sColArr[cOff] = weapon === 'sniper' ? 0.92 : 0.85;
        sColArr[cOff + 1] = weapon === 'sniper' ? 0.94 : 0.87;
        sColArr[cOff + 2] = weapon === 'sniper' ? 0.96 : 0.9;
        smokeIdx++;
      }
    };

    if (this._stateProjectiles) {
      for (let i = 0; i < this._stateProjectiles.length; i++) {
        const pr = this._stateProjectiles[i];
        if (!pr || boltIdx >= MAX_BOLTS) continue;
        const pType = pr.type || pr.kind || pr.sourceType || '';
        const weapon = classifyProjectileWeapon(pType, pr);

        const px = pr.x ?? 0;
        const pz = pr.z ?? 0;
        const py =
          pr.y ??
          (this._getWorldElevationAt ? this._getWorldElevationAt(px, pz) + 0.98 : 0.98);

        const vx = pr.vx ?? (pr.tx !== undefined ? pr.tx - px : 0);
        const vy = pr.vy ?? (pr.ty !== undefined ? pr.ty - py : 0);
        const vz = pr.vz ?? (pr.tz !== undefined ? pr.tz - pz : 1);
        _dirVec.set(vx, vy, vz);
        if (_dirVec.lengthSq() < 1e-6) _dirVec.set(0, 0, 1);
        else _dirVec.normalize();

        _quat.setFromUnitVectors(_zAxis, _dirVec);
        _pos.set(px, py, pz);
        this._writeProjectileStyle(weapon, bColArr, boltIdx * 3);
        _mat4.compose(_pos, _quat, _scale);
        _mat4.toArray(bMatArr, boltIdx * 16);
        boltIdx++;

        appendInFlightTrailPuff(px, py, pz, _dirVec.x, _dirVec.y, _dirVec.z, weapon);
      }
    }

    // Step transient projectile pool (zero heap allocations)
    for (let i = 0; i < MAX_BOLTS; i++) {
      const b = this.boltsPool[i];
      if (!b.active) continue;
      b.age += stepDt;
      if (b.age >= b.life) {
        b.active = false;
        continue;
      }
      b.x += b.vx * stepDt;
      b.y += b.vy * stepDt;
      b.z += b.vz * stepDt;

      if (boltIdx < MAX_BOLTS) {
        _dirVec.set(b.vx, b.vy, b.vz);
        if (_dirVec.lengthSq() < 1e-6) _dirVec.set(0, 0, 1);
        else _dirVec.normalize();

        _quat.setFromUnitVectors(_zAxis, _dirVec);
        _pos.set(b.x, b.y, b.z);
        this._writeProjectileStyle(b.weapon, bColArr, boltIdx * 3);
        _mat4.compose(_pos, _quat, _scale);
        _mat4.toArray(bMatArr, boltIdx * 16);
        boltIdx++;

        if (b.weapon === 'ballista_tower') {
          appendInFlightTrailPuff(b.x, b.y, b.z, _dirVec.x, _dirVec.y, _dirVec.z, b.weapon);
        }
      }
    }

    // Step black-powder smoke & muzzle flash puffs (zero heap allocations)
    for (let i = 0; i < MAX_SMOKE_PUFFS; i++) {
      const s = this.smokesPool[i];
      if (!s.active) continue;
      s.age += stepDt;
      if (s.age >= s.life) {
        s.active = false;
        continue;
      }
      if (smokeIdx >= MAX_SMOKE_PUFFS) continue;

      const drag = s.isFlash ? 0.88 : 0.94;
      if (stepDt > 0) {
        s.vx *= drag;
        s.vz *= drag;
        s.x += s.vx * stepDt;
        s.y += s.vy * stepDt;
        s.z += s.vz * stepDt;
      }

      const t = Math.max(0, Math.min(1, s.age / s.life));
      let sz = s.startSize + (s.endSize - s.startSize) * t;
      if (t > 0.7) {
        sz *= 1 - ((t - 0.7) / 0.3) * 0.45;
      }

      _pos.set(s.x, s.y, s.z);
      _scale.set(sz, sz, sz);
      _mat4.compose(_pos, camQuat, _scale);
      _mat4.toArray(sMatArr, smokeIdx * 16);

      const cOff = smokeIdx * 3;
      const fade = s.isFlash ? 1.0 - t * 0.35 : 1.0 - t * 0.18;
      sColArr[cOff] = s.cr * fade;
      sColArr[cOff + 1] = s.cg * fade;
      sColArr[cOff + 2] = s.cb * fade;
      smokeIdx++;
    }

    this.boltMesh.count = boltIdx;
    this.boltMesh.visible = boltIdx > 0;
    if (boltIdx > 0) {
      if (typeof this.boltMesh.instanceMatrix.clearUpdateRanges === 'function') {
        this.boltMesh.instanceMatrix.clearUpdateRanges();
        this.boltMesh.instanceMatrix.addUpdateRange(0, boltIdx * 16);
        this.boltMesh.instanceColor.clearUpdateRanges();
        this.boltMesh.instanceColor.addUpdateRange(0, boltIdx * 3);
      }
      this.boltMesh.instanceMatrix.needsUpdate = true;
      this.boltMesh.instanceColor.needsUpdate = true;
    }

    this.smokeMesh.count = smokeIdx;
    this.smokeMesh.visible = smokeIdx > 0;
    if (smokeIdx > 0) {
      if (typeof this.smokeMesh.instanceMatrix.clearUpdateRanges === 'function') {
        this.smokeMesh.instanceMatrix.clearUpdateRanges();
        this.smokeMesh.instanceMatrix.addUpdateRange(0, smokeIdx * 16);
        this.smokeMesh.instanceColor.clearUpdateRanges();
        this.smokeMesh.instanceColor.addUpdateRange(0, smokeIdx * 3);
      }
      this.smokeMesh.instanceMatrix.needsUpdate = true;
      this.smokeMesh.instanceColor.needsUpdate = true;
    }
  }

  /**
   * Immediately clears all active flame cones, tongue sheets, projectiles, and gunsmoke puffs.
   */
  clear() {
    for (let i = 0; i < MAX_FLAME_PUFFS; i++) {
      this.flames[i].active = false;
    }
    for (let i = 0; i < MAX_BOLTS; i++) {
      this.boltsPool[i].active = false;
    }
    for (let i = 0; i < MAX_SMOKE_PUFFS; i++) {
      this.smokesPool[i].active = false;
    }

    this._activeConesThisFrame.length = 0;
    this.activeFlameCount = 0;
    this.flameMesh.count = 0;
    this.flameMesh.visible = false;
    this.tongueMesh.count = 0;
    this.tongueMesh.visible = false;

    this.boltMesh.count = 0;
    this.boltMesh.visible = false;

    this.smokeMesh.count = 0;
    this.smokeMesh.visible = false;

    this._emitterTimers.clear();
    this._seenEventIds.clear();
    this._seenProjIds.clear();
    this._stateProjectiles = null;
  }

  dispose() {
    this.clear();
    this.scene.remove(this.tongueMesh);
    this.scene.remove(this.flameMesh);
    this.scene.remove(this.boltMesh);
    this.scene.remove(this.smokeMesh);
    this.tongueGeom.dispose();
    this.tongueMat.dispose();
    this.tongueTex.dispose();
    this.flameGeom.dispose();
    this.flameMat.dispose();
    this.flameTex.dispose();
    this.boltGeom.dispose();
    this.boltMat.dispose();
    this.smokeGeom.dispose();
    this.smokeMat.dispose();
    this.smokeTex.dispose();
  }
}
