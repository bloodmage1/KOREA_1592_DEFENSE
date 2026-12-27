// src/render3d/glbLoader.js
// Strict GLB Binary Asset Library & GPU Skeletal Vertex Animation Texture (VAT) Baker
// for all 30 required Blender .glb models.
// ZERO primitive fallback policy (fallbackBoxCount === 0).
// Every loaded .glb is normalized to a SINGLE indexed BufferGeometry + SINGLE opaque
// DoubleSide MeshStandardMaterial with calibrated linear COLOR_0 PBR albedo, and all
// 14 rigged skeletal models bake 4 canonical 16-frame animation clips (Idle, Move/Operate,
// Attack, Die) into RGBA32F DataTextures for 1-draw-call GPU instanced playback + shadows.

import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const DEFAULT_REQUIRED_GLBS = [
  'ballista_tower.glb',
  'chubby.glb',
  'command_center.glb',
  'cottage.glb',
  'flame_tower.glb',
  'foundry.glb',
  'hunter_cottage.glb',
  'oil_platform.glb',
  'power_plant.glb',
  'prop_rock_cliff.glb',
  'prop_tree_pine.glb',
  'pyro_mech.glb',
  'quarry.glb',
  'ranger.glb',
  'ruin_2x2.glb',
  'ruin_3x3.glb',
  'runner.glb',
  'sawmill.glb',
  'sniper.glb',
  'soldier.glb',
  'soldiers_center.glb',
  'spitter.glb',
  'stone_house.glb',
  'tent.glb',
  'tesla_tower.glb',
  'walker.glb',
  'wall_stone.glb',
  'wall_wood.glb',
  'warehouse.glb',
  'wood_workshop.glb',
];

const VAT_W = 256;
const FRAMES_PER_CLIP = 16;
const TOTAL_CLIP_SLOTS = 4;
const TOTAL_VAT_FRAMES = FRAMES_PER_CLIP * TOTAL_CLIP_SLOTS; // 64

const TRUE_EMISSIVE_MAT_RE =
  /glow|ember|molten|fire|flare|plasma|window|lantern|eye|monocle|goggle|sac|spore|dial|spill|hearth|flash|furnace_vent/i;

const _preMat = new THREE.Matrix4();
const _tmpBoneMat = new THREE.Matrix4();
const _normalMat3 = new THREE.Matrix3();
const _tmpPos = new THREE.Vector3();
const _tmpNorm = new THREE.Vector3();

/**
 * Resolves and reads binary files across Electron HTTP/file://, custom protocol, or Node fs.
 * @param {string} relPath Relative path from project root, e.g. "assets/models/tent.glb"
 * @returns {Promise<ArrayBuffer>}
 */
export async function loadProjectBinary(relPath) {
  const cleanRel = relPath.replace(/^[/\\]+/, '').replace(/\\/g, '/');

  // 1. Node fs fast path if available in Electron renderer context
  const nodeReq =
    (typeof window !== 'undefined' && typeof window.require === 'function' && window.require) ||
    (typeof globalThis !== 'undefined' &&
      typeof globalThis.require === 'function' &&
      globalThis.require) ||
    null;

  if (nodeReq) {
    try {
      const fs = nodeReq('fs');
      const path = nodeReq('path');
      const proc = typeof process !== 'undefined' ? process : null;
      const roots = [];
      if (proc && typeof proc.cwd === 'function') roots.push(proc.cwd());
      if (typeof __dirname === 'string') {
        roots.push(__dirname, path.resolve(__dirname, '..'), path.resolve(__dirname, '../..'));
      }
      for (const root of roots) {
        const candidate = path.resolve(root, cleanRel);
        if (fs.existsSync(candidate)) {
          const buf = fs.readFileSync(candidate);
          return buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
        }
      }
    } catch (_) {
      // Fall through to fetch
    }
  }

  // 2. Standard fetch across candidate URL prefixes
  const pathname =
    typeof window !== 'undefined' && window.location ? window.location.pathname || '' : '';
  const inSubdir = /\/(electron|src)\//i.test(pathname);
  const candidates = inSubdir
    ? [`../${cleanRel}`, `/${cleanRel}`, `./${cleanRel}`, `../../${cleanRel}`]
    : [`./${cleanRel}`, `/${cleanRel}`, `../${cleanRel}`];

  let lastErr = null;
  for (const url of candidates) {
    try {
      const resp = await fetch(url);
      if (resp.ok) {
        const ab = await resp.arrayBuffer();
        if (ab && ab.byteLength >= 20) {
          return ab;
        }
      }
    } catch (err) {
      lastErr = err;
    }
  }

  throw new Error(
    `Failed to load binary asset "${cleanRel}"${lastErr ? `: ${lastErr.message}` : ''}`
  );
}

/**
 * Calibrates linear RGB COLOR_0 vertex colors baked from Blender 5.3.1 multi-material PBR
 * presets + vertical/cavity AO + directional contrast + emissive highlights.
 * Never multiplies COLOR_0 by baseColorFactor (since Blender node materials can export
 * baseColorFactor = [0,0,0,1] on primitives whose true albedo lives in COLOR_0).
 */
function calibrateLinearVertexColors(existingColor, posCount, srcMat, modelStem = '') {
  const out = new Float32Array(posCount * 3);
  const baseColor = srcMat?.color || null;

  let maxPrimColor = 0;
  if (existingColor) {
    for (let i = 0; i < posCount; i++) {
      const rx = existingColor.getX(i);
      const gy = existingColor.getY(i);
      const bz = existingColor.getZ(i);
      if (rx > maxPrimColor) maxPrimColor = rx;
      if (gy > maxPrimColor) maxPrimColor = gy;
      if (bz > maxPrimColor) maxPrimColor = bz;
    }
  }

  const useExisting = Boolean(existingColor) && maxPrimColor >= 0.002;
  const fallbackR = baseColor ? Math.max(0, baseColor.r) : 0.5;
  const fallbackG = baseColor ? Math.max(0, baseColor.g) : 0.5;
  const fallbackB = baseColor ? Math.max(0, baseColor.b) : 0.5;

  const isPineTree = modelStem === 'prop_tree_pine';
  const em = srcMat?.emissive || null;
  const emIntensity = typeof srcMat?.emissiveIntensity === 'number' ? srcMat.emissiveIntensity : 1.0;
  const emStrength = em ? (em.r + em.g + em.b) * emIntensity : 0;
  const matName = srcMat?.name || '';
  const isTrueEmissivePart =
    !isPineTree && (emIntensity > 1.08 || TRUE_EMISSIVE_MAT_RE.test(matName));
  const applyEmBoost = isTrueEmissivePart && emStrength > 0.25;
  const emScale = Math.min(1.5, emIntensity) * 0.45;
  const emAddR = applyEmBoost && em ? em.r * emScale : 0;
  const emAddG = applyEmBoost && em ? em.g * emScale : 0;
  const emAddB = applyEmBoost && em ? em.b * emScale : 0;

  const isPineFloor = isPineTree && /forest_floor/i.test(matName);
  const isPineGranite = isPineTree && /granite|rock|stone/i.test(matName);
  const isPineNeedles = isPineTree && /pine_bluegreen|foliage|needle|leaf|canopy/i.test(matName);

  for (let i = 0; i < posCount; i++) {
    let r;
    let g;
    let b;
    if (useExisting) {
      r = Math.max(0, existingColor.getX(i));
      g = Math.max(0, existingColor.getY(i));
      b = Math.max(0, existingColor.getZ(i));
    } else {
      r = fallbackR;
      g = fallbackG;
      b = fallbackB;
    }

    if (isPineTree) {
      // Natural non-emissive Korean red pine (적송) calibration: clamp COLOR_0 <= 1.0 with zero chalky white blowout
      r = Math.min(1.0, r);
      g = Math.min(1.0, g);
      b = Math.min(1.0, b);
      if (isPineFloor) {
        r = Math.min(0.34, r * 0.24 + 0.02);
        g = Math.min(0.28, g * 0.18 + 0.018);
        b = Math.min(0.18, b * 0.11 + 0.01);
      } else if (isPineGranite) {
        r = Math.min(0.45, r * 0.4 + 0.03);
        g = Math.min(0.44, g * 0.39 + 0.03);
        b = Math.min(0.41, b * 0.36 + 0.028);
      } else if (isPineNeedles) {
        r = Math.min(0.32, (Math.pow(r, 0.88) * 1.04 + 0.006) * 0.76);
        g = Math.min(0.48, (Math.pow(g, 0.88) * 1.04 + 0.008) * 0.96);
        b = Math.min(0.26, (Math.pow(b, 0.88) * 1.04 + 0.004) * 0.46);
      } else {
        r = Math.min(0.65, Math.pow(r, 0.88) * 1.14 + 0.006);
        g = Math.min(0.65, Math.pow(g, 0.88) * 1.14 + 0.006);
        b = Math.min(0.65, Math.pow(b, 0.88) * 1.14 + 0.006);
      }
    } else {
      const rawMax = Math.max(r, g, b);
      if (rawMax > 0.72) {
        // Already baked emissive window / furnace / molten / plasma / spore highlight
        r = Math.min(1.38, r * 1.15);
        g = Math.min(1.38, g * 1.15);
        b = Math.min(1.38, b * 1.15);
      } else {
        // Balanced linear PBR diffuse albedo curve under ACESFilmicToneMapping
        r = Math.min(1.15, Math.pow(r, 0.88) * 1.22 + 0.008);
        g = Math.min(1.15, Math.pow(g, 0.88) * 1.22 + 0.008);
        b = Math.min(1.15, Math.pow(b, 0.88) * 1.22 + 0.008);
      }

      if (applyEmBoost && rawMax < 0.5) {
        r = Math.min(1.38, r + emAddR);
        g = Math.min(1.38, g + emAddG);
        b = Math.min(1.38, b + emAddB);
      }
    }

    const o = i * 3;
    out[o] = r;
    out[o + 1] = g;
    out[o + 2] = b;
  }

  return out;
}

/**
 * Injects GPU Vertex Animation Texture (VAT) sampling into any MeshStandardMaterial
 * or MeshDepthMaterial. Composes cleanly with FogOfWar3D.applyToMaterial via chained
 * onBeforeCompile & customProgramCacheKey.
 *
 * Per-instance attribute `aAnimState` (vec4):
 *   x = clipSlot (0=Idle, 1=Move/Operate, 2=Attack, 3=Die)
 *   y = phase    ([0..1])
 *   z = isLoop   (1.0 wrap-around loop, 0.0 clamped one-shot)
 *   w = weight   (1.0 active VAT, 0.0 rest pose)
 */
export function applyVatToMaterial(material, vat) {
  if (!material || !vat || material.userData?.vatPatched) {
    return material;
  }

  material.userData = material.userData || {};
  material.userData.vatPatched = true;
  material.userData.vat = vat;

  const prevOnBeforeCompile = material.onBeforeCompile;
  const prevCacheKey =
    typeof material.customProgramCacheKey === 'function'
      ? material.customProgramCacheKey.bind(material)
      : null;

  material.customProgramCacheKey = () => {
    const base = prevCacheKey ? prevCacheKey() : '';
    return `${base}|vat_v1`;
  };

  material.onBeforeCompile = (shader, renderer) => {
    if (prevOnBeforeCompile) {
      prevOnBeforeCompile(shader, renderer);
    }

    shader.uniforms.uVatPosTex = vat.uniforms.uVatPosTex;
    shader.uniforms.uVatNormTex = vat.uniforms.uVatNormTex;
    shader.uniforms.uVatTexHeight = vat.uniforms.uVatTexHeight;
    shader.uniforms.uVatRowsPerFrame = vat.uniforms.uVatRowsPerFrame;

    shader.vertexShader = shader.vertexShader.replace(
      '#include <common>',
      `#include <common>
attribute float aVatVid;
attribute vec4 aAnimState;
uniform sampler2D uVatPosTex;
uniform sampler2D uVatNormTex;
uniform float uVatTexHeight;
uniform float uVatRowsPerFrame;

void computeVatFrameUvs( out vec2 uv0, out vec2 uv1, out float frac ) {
  float slot = clamp( floor( aAnimState.x + 0.5 ), 0.0, 3.0 );
  float baseFrame = slot * 16.0;
  float idx0;
  float idx1;
  if ( aAnimState.z > 0.5 ) {
    float p = fract( aAnimState.y );
    float scaled = p * 16.0;
    idx0 = floor( scaled );
    frac = scaled - idx0;
    idx0 = mod( idx0, 16.0 );
    idx1 = mod( idx0 + 1.0, 16.0 );
  } else {
    float p = clamp( aAnimState.y, 0.0, 1.0 );
    float scaled = p * 15.0;
    idx0 = min( floor( scaled ), 15.0 );
    frac = clamp( scaled - idx0, 0.0, 1.0 );
    idx1 = min( idx0 + 1.0, 15.0 );
  }
  float vid = floor( aVatVid + 0.5 );
  float localRow = floor( vid / 256.0 );
  float col = vid - localRow * 256.0;
  float u = ( col + 0.5 ) / 256.0;
  uv0 = vec2( u, ( ( baseFrame + idx0 ) * uVatRowsPerFrame + localRow + 0.5 ) / uVatTexHeight );
  uv1 = vec2( u, ( ( baseFrame + idx1 ) * uVatRowsPerFrame + localRow + 0.5 ) / uVatTexHeight );
}`
    );

    if (shader.vertexShader.includes('#include <beginnormal_vertex>')) {
      shader.vertexShader = shader.vertexShader.replace(
        '#include <beginnormal_vertex>',
        `#include <beginnormal_vertex>
if ( aAnimState.w > 0.0001 ) {
  vec2 vatUv0N;
  vec2 vatUv1N;
  float vatFracN;
  computeVatFrameUvs( vatUv0N, vatUv1N, vatFracN );
  vec3 vatN0 = texture2D( uVatNormTex, vatUv0N ).xyz;
  vec3 vatN1 = texture2D( uVatNormTex, vatUv1N ).xyz;
  vec3 vatAnimNorm = mix( vatN0, vatN1, vatFracN );
  vec3 vatMixedNorm = mix( objectNormal, vatAnimNorm, aAnimState.w );
  float vatNormLen = length( vatMixedNorm );
  if ( vatNormLen > 0.0001 ) {
    objectNormal = vatMixedNorm / vatNormLen;
  }
}`
      );
    }

    shader.vertexShader = shader.vertexShader.replace(
      '#include <begin_vertex>',
      `#include <begin_vertex>
if ( aAnimState.w > 0.0001 ) {
  vec2 vatUv0P;
  vec2 vatUv1P;
  float vatFracP;
  computeVatFrameUvs( vatUv0P, vatUv1P, vatFracP );
  vec3 vatP0 = texture2D( uVatPosTex, vatUv0P ).xyz;
  vec3 vatP1 = texture2D( uVatPosTex, vatUv1P ).xyz;
  transformed += mix( vatP0, vatP1, vatFracP ) * aAnimState.w;
}`
    );
  };

  material.needsUpdate = true;
  return material;
}

export class GLBAssetLibrary {
  constructor() {
    this.loader = new GLTFLoader();
    /** @type {Map<string, object>} */
    this.assets = new Map();
    this.fallbackBoxCount = 0;
    this.requiredFiles = [];
  }

  /**
   * Derives the 30 required .glb filenames dynamically from layout.json.
   * @param {object} [layout]
   * @returns {string[]}
   */
  static getRequiredFilesFromLayout(layout) {
    if (!layout || !layout.buildings || !layout.units) {
      return [...DEFAULT_REQUIRED_GLBS];
    }
    const set = new Set();
    Object.values(layout.buildings).forEach((b) => {
      if (b.glb) set.add(b.glb);
      if (b.ruin_glb) set.add(b.ruin_glb);
    });
    if (layout.units.friendly) {
      Object.values(layout.units.friendly).forEach((u) => {
        if (u.glb) set.add(u.glb);
      });
    }
    if (layout.units.infected) {
      Object.values(layout.units.infected).forEach((u) => {
        if (u.glb) set.add(u.glb);
      });
    }
    if (layout.blender_asset_manifest?.instanced_models) {
      layout.blender_asset_manifest.instanced_models.forEach((m) => set.add(m));
    }
    return Array.from(set).sort();
  }

  /**
   * Loads and parses all 30 required .glb files into single-draw-call GPU templates.
   * @param {object} [layout]
   * @param {import('./fogShader.js').FogOfWar3D} [fogOfWar]
   */
  async loadAll(layout = null, fogOfWar = null) {
    const modelsDir = (layout?.blender_asset_manifest?.output_dir || 'assets/models/').replace(
      /\/+$/,
      ''
    );
    this.requiredFiles = GLBAssetLibrary.getRequiredFilesFromLayout(layout);

    await Promise.all(
      this.requiredFiles.map(async (fileName) => {
        const relPath = `${modelsDir}/${fileName}`;
        const arrayBuffer = await loadProjectBinary(relPath);
        const record = await this._parseAndNormalizeGlb(fileName, arrayBuffer, fogOfWar);
        const stem = fileName.replace(/\.glb$/i, '');
        this.assets.set(fileName, record);
        this.assets.set(stem, record);
      })
    );

    return this;
  }

  /**
   * Bakes 4 canonical 16-frame skeletal animation clips (0=Idle, 1=Move/Operate, 2=Attack, 3=Die)
   * into Nearest-filtered RGBA32F position-delta and object-normal DataTextures.
   */
  _bakeSkeletalVat(root, meshEntries, animations, mergedGeometry, yShift) {
    const totalVerts = mergedGeometry.attributes.position.count;
    const vidArray = new Float32Array(totalVerts);
    for (let i = 0; i < totalVerts; i++) {
      vidArray[i] = i;
    }
    mergedGeometry.setAttribute('aVatVid', new THREE.Float32BufferAttribute(vidArray, 1));

    // Resolve 4 canonical clip slots
    const slot0 = animations.find((c) => /idle/i.test(c.name)) || animations[0];
    const slot1 =
      animations.find((c) => /move|walk|run|operate/i.test(c.name)) || slot0;
    const slot2 = animations.find((c) => /attack|fire/i.test(c.name)) || slot1;
    const slot3 = animations.find((c) => /die|death/i.test(c.name)) || slot0;
    const slotClips = [slot0, slot1, slot2, slot3];
    const clipDurations = [
      Math.max(0.001, slot0.duration || 1.0),
      Math.max(0.001, slot1.duration || 1.0),
      Math.max(0.001, slot2.duration || 1.0),
      Math.max(0.001, slot3.duration || 1.0),
    ];

    const rowsPerFrame = Math.max(1, Math.ceil(totalVerts / VAT_W));
    const texH = TOTAL_VAT_FRAMES * rowsPerFrame;
    const posDeltaData = new Float32Array(VAT_W * texH * 4);
    const normData = new Float32Array(VAT_W * texH * 4);

    const restPosArr = mergedGeometry.attributes.position.array;
    const restNormArr = mergedGeometry.attributes.normal.array;

    // Snapshot pristine rest transforms for every scene node before mixer evaluation
    const savedNodes = [];
    root.traverse((node) => {
      savedNodes.push({
        node,
        pos: node.position.clone(),
        quat: node.quaternion.clone(),
        scale: node.scale.clone(),
      });
    });

    // Reusable bone matrix scratch array sized to largest skeleton in this model
    let maxBones = 0;
    for (let e = 0; e < meshEntries.length; e++) {
      const sk = meshEntries[e].mesh.skeleton;
      if (sk && sk.bones && sk.bones.length > maxBones) {
        maxBones = sk.bones.length;
      }
    }
    const boneMatsFlat = new Float32Array(Math.max(1, maxBones) * 16);

    const mixer = new THREE.AnimationMixer(root);

    for (let s = 0; s < TOTAL_CLIP_SLOTS; s++) {
      // Restore pristine rest pose prior to evaluating slot clip
      mixer.stopAllAction();
      mixer.uncacheRoot(root);
      for (let n = 0; n < savedNodes.length; n++) {
        const sn = savedNodes[n];
        sn.node.position.copy(sn.pos);
        sn.node.quaternion.copy(sn.quat);
        sn.node.scale.copy(sn.scale);
      }
      root.updateMatrixWorld(true);

      const clip = slotClips[s];
      const dur = clipDurations[s];
      const isLoop = s === 0 || s === 1;

      const action = mixer.clipAction(clip);
      action.reset();
      action.setLoop(THREE.LoopRepeat, Infinity);
      action.play();

      for (let f = 0; f < FRAMES_PER_CLIP; f++) {
        const t = isLoop
          ? (f / FRAMES_PER_CLIP) * dur
          : (f / (FRAMES_PER_CLIP - 1)) * Math.max(0, dur - 1e-4);

        mixer.setTime(t);
        root.updateMatrixWorld(true);

        const frameIdx = s * FRAMES_PER_CLIP + f;
        const frameBaseRow = frameIdx * rowsPerFrame;

        for (let e = 0; e < meshEntries.length; e++) {
          const entry = meshEntries[e];
          const mesh = entry.mesh;
          const localGeom = mesh.geometry;
          const localPosAttr = localGeom.attributes.position;
          const localNormAttr = entry.localNormalAttr;
          const vCount = entry.vertexCount;
          const vOffset = entry.vertexOffset;

          if (mesh.isSkinnedMesh && mesh.skeleton && localGeom.attributes.skinIndex) {
            const skeleton = mesh.skeleton;
            const bones = skeleton.bones;
            const boneInverses = skeleton.boneInverses;
            const numBones = bones.length;

            // Precompute combined matrix per bone:
            // M_b = mesh.matrixWorld * bindMatrixInverse * bone[b].matrixWorld * boneInverse[b] * bindMatrix
            _preMat.multiplyMatrices(mesh.matrixWorld, mesh.bindMatrixInverse);
            for (let b = 0; b < numBones; b++) {
              _tmpBoneMat.multiplyMatrices(bones[b].matrixWorld, boneInverses[b]);
              _tmpBoneMat.premultiply(_preMat);
              _tmpBoneMat.multiply(mesh.bindMatrix);
              const te = _tmpBoneMat.elements;
              const bo = b * 16;
              for (let k = 0; k < 16; k++) {
                boneMatsFlat[bo + k] = te[k];
              }
            }

            const skinIdxAttr = localGeom.attributes.skinIndex;
            const skinWgtAttr = localGeom.attributes.skinWeight;

            for (let i = 0; i < vCount; i++) {
              const w0 = skinWgtAttr.getX(i);
              const w1 = skinWgtAttr.getY(i);
              const w2 = skinWgtAttr.getZ(i);
              const w3 = skinWgtAttr.getW(i);

              let m0 = 0;
              let m1 = 0;
              let m2 = 0;
              let m4 = 0;
              let m5 = 0;
              let m6 = 0;
              let m8 = 0;
              let m9 = 0;
              let m10 = 0;
              let m12 = 0;
              let m13 = 0;
              let m14 = 0;

              if (w0 !== 0) {
                const b0 = skinIdxAttr.getX(i) * 16;
                m0 += w0 * boneMatsFlat[b0];
                m1 += w0 * boneMatsFlat[b0 + 1];
                m2 += w0 * boneMatsFlat[b0 + 2];
                m4 += w0 * boneMatsFlat[b0 + 4];
                m5 += w0 * boneMatsFlat[b0 + 5];
                m6 += w0 * boneMatsFlat[b0 + 6];
                m8 += w0 * boneMatsFlat[b0 + 8];
                m9 += w0 * boneMatsFlat[b0 + 9];
                m10 += w0 * boneMatsFlat[b0 + 10];
                m12 += w0 * boneMatsFlat[b0 + 12];
                m13 += w0 * boneMatsFlat[b0 + 13];
                m14 += w0 * boneMatsFlat[b0 + 14];
              }
              if (w1 !== 0) {
                const b1 = skinIdxAttr.getY(i) * 16;
                m0 += w1 * boneMatsFlat[b1];
                m1 += w1 * boneMatsFlat[b1 + 1];
                m2 += w1 * boneMatsFlat[b1 + 2];
                m4 += w1 * boneMatsFlat[b1 + 4];
                m5 += w1 * boneMatsFlat[b1 + 5];
                m6 += w1 * boneMatsFlat[b1 + 6];
                m8 += w1 * boneMatsFlat[b1 + 8];
                m9 += w1 * boneMatsFlat[b1 + 9];
                m10 += w1 * boneMatsFlat[b1 + 10];
                m12 += w1 * boneMatsFlat[b1 + 12];
                m13 += w1 * boneMatsFlat[b1 + 13];
                m14 += w1 * boneMatsFlat[b1 + 14];
              }
              if (w2 !== 0) {
                const b2 = skinIdxAttr.getZ(i) * 16;
                m0 += w2 * boneMatsFlat[b2];
                m1 += w2 * boneMatsFlat[b2 + 1];
                m2 += w2 * boneMatsFlat[b2 + 2];
                m4 += w2 * boneMatsFlat[b2 + 4];
                m5 += w2 * boneMatsFlat[b2 + 5];
                m6 += w2 * boneMatsFlat[b2 + 6];
                m8 += w2 * boneMatsFlat[b2 + 8];
                m9 += w2 * boneMatsFlat[b2 + 9];
                m10 += w2 * boneMatsFlat[b2 + 10];
                m12 += w2 * boneMatsFlat[b2 + 12];
                m13 += w2 * boneMatsFlat[b2 + 13];
                m14 += w2 * boneMatsFlat[b2 + 14];
              }
              if (w3 !== 0) {
                const b3 = skinIdxAttr.getW(i) * 16;
                m0 += w3 * boneMatsFlat[b3];
                m1 += w3 * boneMatsFlat[b3 + 1];
                m2 += w3 * boneMatsFlat[b3 + 2];
                m4 += w3 * boneMatsFlat[b3 + 4];
                m5 += w3 * boneMatsFlat[b3 + 5];
                m6 += w3 * boneMatsFlat[b3 + 6];
                m8 += w3 * boneMatsFlat[b3 + 8];
                m9 += w3 * boneMatsFlat[b3 + 9];
                m10 += w3 * boneMatsFlat[b3 + 10];
                m12 += w3 * boneMatsFlat[b3 + 12];
                m13 += w3 * boneMatsFlat[b3 + 13];
                m14 += w3 * boneMatsFlat[b3 + 14];
              }

              const lx = localPosAttr.getX(i);
              const ly = localPosAttr.getY(i);
              const lz = localPosAttr.getZ(i);

              const wx = m0 * lx + m4 * ly + m8 * lz + m12;
              const wy = m1 * lx + m5 * ly + m9 * lz + m13 + yShift;
              const wz = m2 * lx + m6 * ly + m10 * lz + m14;

              const globalVid = vOffset + i;
              const r3 = globalVid * 3;
              const dx = wx - restPosArr[r3];
              const dy = wy - restPosArr[r3 + 1];
              const dz = wz - restPosArr[r3 + 2];

              const lnx = localNormAttr.getX(i);
              const lny = localNormAttr.getY(i);
              const lnz = localNormAttr.getZ(i);
              let nx = m0 * lnx + m4 * lny + m8 * lnz;
              let ny = m1 * lnx + m5 * lny + m9 * lnz;
              let nz = m2 * lnx + m6 * lny + m10 * lnz;
              const nLen = Math.hypot(nx, ny, nz);
              if (nLen > 1e-6) {
                const invLen = 1.0 / nLen;
                nx *= invLen;
                ny *= invLen;
                nz *= invLen;
              } else {
                nx = restNormArr[r3];
                ny = restNormArr[r3 + 1];
                nz = restNormArr[r3 + 2];
              }

              const row = frameBaseRow + ((globalVid / VAT_W) | 0);
              const col = globalVid % VAT_W;
              const texIdx = (row * VAT_W + col) * 4;

              posDeltaData[texIdx] = dx;
              posDeltaData[texIdx + 1] = dy;
              posDeltaData[texIdx + 2] = dz;
              posDeltaData[texIdx + 3] = 1.0;

              normData[texIdx] = nx;
              normData[texIdx + 1] = ny;
              normData[texIdx + 2] = nz;
              normData[texIdx + 3] = 1.0;
            }
          } else {
            // Rigid child node animated by scene node hierarchy
            const matW = mesh.matrixWorld;
            _normalMat3.getNormalMatrix(matW);

            for (let i = 0; i < vCount; i++) {
              _tmpPos.fromBufferAttribute(localPosAttr, i).applyMatrix4(matW);
              _tmpPos.y += yShift;

              const globalVid = vOffset + i;
              const r3 = globalVid * 3;
              const dx = _tmpPos.x - restPosArr[r3];
              const dy = _tmpPos.y - restPosArr[r3 + 1];
              const dz = _tmpPos.z - restPosArr[r3 + 2];

              _tmpNorm.fromBufferAttribute(localNormAttr, i).applyMatrix3(_normalMat3);
              const nLen = _tmpNorm.length();
              let nx;
              let ny;
              let nz;
              if (nLen > 1e-6) {
                nx = _tmpNorm.x / nLen;
                ny = _tmpNorm.y / nLen;
                nz = _tmpNorm.z / nLen;
              } else {
                nx = restNormArr[r3];
                ny = restNormArr[r3 + 1];
                nz = restNormArr[r3 + 2];
              }

              const row = frameBaseRow + ((globalVid / VAT_W) | 0);
              const col = globalVid % VAT_W;
              const texIdx = (row * VAT_W + col) * 4;

              posDeltaData[texIdx] = dx;
              posDeltaData[texIdx + 1] = dy;
              posDeltaData[texIdx + 2] = dz;
              posDeltaData[texIdx + 3] = 1.0;

              normData[texIdx] = nx;
              normData[texIdx + 1] = ny;
              normData[texIdx + 2] = nz;
              normData[texIdx + 3] = 1.0;
            }
          }
        }
      }
    }

    mixer.stopAllAction();
    mixer.uncacheRoot(root);

    const posTex = new THREE.DataTexture(
      posDeltaData,
      VAT_W,
      texH,
      THREE.RGBAFormat,
      THREE.FloatType
    );
    posTex.minFilter = THREE.NearestFilter;
    posTex.magFilter = THREE.NearestFilter;
    posTex.wrapS = THREE.ClampToEdgeWrapping;
    posTex.wrapT = THREE.ClampToEdgeWrapping;
    posTex.generateMipmaps = false;
    posTex.flipY = false;
    posTex.needsUpdate = true;

    const normTex = new THREE.DataTexture(
      normData,
      VAT_W,
      texH,
      THREE.RGBAFormat,
      THREE.FloatType
    );
    normTex.minFilter = THREE.NearestFilter;
    normTex.magFilter = THREE.NearestFilter;
    normTex.wrapS = THREE.ClampToEdgeWrapping;
    normTex.wrapT = THREE.ClampToEdgeWrapping;
    normTex.generateMipmaps = false;
    normTex.flipY = false;
    normTex.needsUpdate = true;

    return {
      posTex,
      normTex,
      width: VAT_W,
      height: texH,
      rowsPerFrame,
      framesPerClip: FRAMES_PER_CLIP,
      clipDurations,
      clipNames: slotClips.map((c) => c.name || ''),
      uniforms: {
        uVatPosTex: { value: posTex },
        uVatNormTex: { value: normTex },
        uVatTexHeight: { value: texH },
        uVatRowsPerFrame: { value: rowsPerFrame },
      },
    };
  }

  /**
   * Parses a .glb ArrayBuffer via GLTFLoader.parse() and compiles all sub-meshes
   * into 1 single indexed BufferGeometry + 1 calibrated DoubleSide MeshStandardMaterial
   * (+ GPU VAT textures when rigged animations are present).
   */
  _parseAndNormalizeGlb(fileName, arrayBuffer, fogOfWar = null) {
    return new Promise((resolve, reject) => {
      if (!arrayBuffer || arrayBuffer.byteLength < 20) {
        reject(new Error(`Invalid GLB buffer for ${fileName}`));
        return;
      }
      const headerView = new DataView(arrayBuffer, 0, 12);
      const magic =
        String.fromCharCode(headerView.getUint8(0)) +
        String.fromCharCode(headerView.getUint8(1)) +
        String.fromCharCode(headerView.getUint8(2)) +
        String.fromCharCode(headerView.getUint8(3));
      if (magic !== 'glTF') {
        reject(new Error(`Corrupt GLB magic "${magic}" in ${fileName}`));
        return;
      }

      const stem = fileName.replace(/\.glb$/i, '');

      this.loader.parse(
        arrayBuffer,
        './assets/models/',
        (gltf) => {
          try {
            const root = gltf.scene || (gltf.scenes && gltf.scenes[0]);
            if (!root) {
              throw new Error(`GLB ${fileName} has no root scene`);
            }
            root.updateMatrixWorld(true);

            const meshEntries = [];
            let hasSkinnedMesh = false;
            let totalExpectedVerts = 0;

            root.traverse((obj) => {
              if (obj.isMesh && obj.geometry && obj.geometry.attributes?.position) {
                if (obj.isSkinnedMesh) {
                  hasSkinnedMesh = true;
                }
                const vCount = obj.geometry.attributes.position.count;
                meshEntries.push({
                  mesh: obj,
                  matrix: obj.matrixWorld.clone(),
                  material: Array.isArray(obj.material) ? obj.material[0] : obj.material,
                  vertexOffset: totalExpectedVerts,
                  vertexCount: vCount,
                  localNormalAttr: null,
                });
                totalExpectedVerts += vCount;
              }
            });

            if (meshEntries.length === 0) {
              throw new Error(`GLB ${fileName} contains zero mesh primitives`);
            }

            // Detect whether any mesh carries baked PBR textures
            let primaryTexturedMat = null;
            let bestTexturedVerts = -1;
            for (const entry of meshEntries) {
              const m = entry.material;
              if (
                m &&
                (m.map || m.normalMap || m.roughnessMap || m.metalnessMap || m.emissiveMap)
              ) {
                const vCount = entry.vertexCount;
                if (vCount > bestTexturedVerts) {
                  bestTexturedVerts = vCount;
                  primaryTexturedMat = m;
                }
              }
            }

            const hasTexture = Boolean(primaryTexturedMat);
            const IndexArrayCtor = totalExpectedVerts > 65535 ? Uint32Array : Uint16Array;
            const preparedGeoms = [];
            let weightedRoughness = 0;
            let weightedMetalness = 0;
            let totalVertices = 0;

            for (const entry of meshEntries) {
              const srcMat = entry.material || new THREE.MeshStandardMaterial();
              const srcGeom = entry.mesh.geometry;
              const geom = srcGeom.clone();
              const posCount = geom.attributes.position.count;

              // Ensure local normal attribute is available if VAT baking runs later
              if (!srcGeom.attributes.normal) {
                const tmpLocal = srcGeom.clone();
                tmpLocal.computeVertexNormals();
                entry.localNormalAttr = tmpLocal.attributes.normal;
              } else {
                entry.localNormalAttr = srcGeom.attributes.normal;
              }

              // Normalize index buffer to uniform IndexArrayCtor so mergeGeometries keeps indexed topology
              let cleanIndexAttr;
              if (geom.index) {
                const srcIdx = geom.index;
                const iCount = srcIdx.count;
                const idxArr = new IndexArrayCtor(iCount);
                for (let i = 0; i < iCount; i++) {
                  idxArr[i] = srcIdx.getX(i);
                }
                cleanIndexAttr = new THREE.BufferAttribute(idxArr, 1);
              } else {
                const idxArr = new IndexArrayCtor(posCount);
                for (let i = 0; i < posCount; i++) {
                  idxArr[i] = i;
                }
                cleanIndexAttr = new THREE.BufferAttribute(idxArr, 1);
              }

              geom.applyMatrix4(entry.matrix);

              if (!geom.attributes.normal) {
                geom.computeVertexNormals();
              } else {
                geom.normalizeNormals();
              }

              // Ensure UV attribute exists on every submesh
              let uvAttr = geom.attributes.uv;
              if (!uvAttr || uvAttr.itemSize !== 2) {
                const uvs = new Float32Array(posCount * 2);
                uvAttr = new THREE.Float32BufferAttribute(uvs, 2);
              } else if (
                !(uvAttr.array instanceof Float32Array) ||
                uvAttr.isInterleavedBufferAttribute
              ) {
                const uvs = new Float32Array(posCount * 2);
                for (let i = 0; i < posCount; i++) {
                  uvs[i * 2] = uvAttr.getX(i);
                  uvs[i * 2 + 1] = uvAttr.getY(i);
                }
                uvAttr = new THREE.Float32BufferAttribute(uvs, 2);
              }

              let colors;
              if (hasTexture) {
                const baseColor = srcMat.color ? srcMat.color.clone() : new THREE.Color(0xffffff);
                colors = new Float32Array(posCount * 3);
                const existingColor = geom.attributes.color;
                for (let i = 0; i < posCount; i++) {
                  let cr = baseColor.r;
                  let cg = baseColor.g;
                  let cb = baseColor.b;
                  if (existingColor) {
                    cr *= existingColor.getX(i);
                    cg *= existingColor.getY(i);
                    cb *= existingColor.getZ(i);
                  }
                  colors[i * 3] = cr;
                  colors[i * 3 + 1] = cg;
                  colors[i * 3 + 2] = cb;
                }
              } else {
                colors = calibrateLinearVertexColors(geom.attributes.color, posCount, srcMat, stem);
              }

              const cleanGeom = new THREE.BufferGeometry();
              cleanGeom.setIndex(cleanIndexAttr);

              const posAttr = geom.attributes.position;
              if (
                posAttr.isInterleavedBufferAttribute ||
                !(posAttr.array instanceof Float32Array)
              ) {
                const posArr = new Float32Array(posCount * 3);
                for (let i = 0; i < posCount; i++) {
                  posArr[i * 3] = posAttr.getX(i);
                  posArr[i * 3 + 1] = posAttr.getY(i);
                  posArr[i * 3 + 2] = posAttr.getZ(i);
                }
                cleanGeom.setAttribute('position', new THREE.Float32BufferAttribute(posArr, 3));
              } else {
                cleanGeom.setAttribute('position', posAttr.clone());
              }

              const normAttr = geom.attributes.normal;
              if (
                normAttr.isInterleavedBufferAttribute ||
                !(normAttr.array instanceof Float32Array)
              ) {
                const normArr = new Float32Array(posCount * 3);
                for (let i = 0; i < posCount; i++) {
                  normArr[i * 3] = normAttr.getX(i);
                  normArr[i * 3 + 1] = normAttr.getY(i);
                  normArr[i * 3 + 2] = normAttr.getZ(i);
                }
                cleanGeom.setAttribute('normal', new THREE.Float32BufferAttribute(normArr, 3));
              } else {
                cleanGeom.setAttribute('normal', normAttr.clone());
              }

              cleanGeom.setAttribute('uv', uvAttr);
              cleanGeom.setAttribute('color', new THREE.Float32BufferAttribute(colors, 3));

              preparedGeoms.push(cleanGeom);

              const rVal = typeof srcMat.roughness === 'number' ? srcMat.roughness : 0.65;
              const mVal = typeof srcMat.metalness === 'number' ? srcMat.metalness : 0.2;
              weightedRoughness += rVal * posCount;
              weightedMetalness += mVal * posCount;
              totalVertices += posCount;
            }

            const mergedGeometry =
              preparedGeoms.length === 1
                ? preparedGeoms[0]
                : mergeGeometries(preparedGeoms, false);

            if (!mergedGeometry) {
              throw new Error(`Failed to merge sub-geometries for ${fileName}`);
            }

            mergedGeometry.computeBoundingBox();
            const bbox = mergedGeometry.boundingBox;
            const rawMinY = bbox.min.y;
            let yShift = 0;

            // Exact Y=0 bottom pivot grounding (V-02)
            if (Math.abs(rawMinY) > 0.0005 && Math.abs(rawMinY) < 0.25) {
              yShift = -rawMinY;
              mergedGeometry.translate(0, yShift, 0);
              mergedGeometry.computeBoundingBox();
            }
            mergedGeometry.computeBoundingSphere();

            // Bake 4-slot GPU Skeletal VAT textures for all rigged animated GLBs
            let vat = null;
            if (
              Array.isArray(gltf.animations) &&
              gltf.animations.length > 0 &&
              hasSkinnedMesh
            ) {
              vat = this._bakeSkeletalVat(
                root,
                meshEntries,
                gltf.animations,
                mergedGeometry,
                yShift
              );
            }

            let unifiedMaterial;
            if (hasTexture && primaryTexturedMat) {
              if (primaryTexturedMat.map) {
                primaryTexturedMat.map.colorSpace = THREE.SRGBColorSpace;
              }
              if (primaryTexturedMat.emissiveMap) {
                primaryTexturedMat.emissiveMap.colorSpace = THREE.SRGBColorSpace;
              }
              const rawMetal =
                typeof primaryTexturedMat.metalness === 'number' &&
                primaryTexturedMat.metalness < 0.95
                  ? primaryTexturedMat.metalness
                  : 0.28;
              const rawRough =
                typeof primaryTexturedMat.roughness === 'number'
                  ? primaryTexturedMat.roughness
                  : 0.62;

              unifiedMaterial = new THREE.MeshStandardMaterial({
                color: 0xffffff,
                vertexColors: true,
                map: primaryTexturedMat.map || null,
                normalMap: primaryTexturedMat.normalMap || null,
                normalScale: new THREE.Vector2(0.55, 0.55),
                roughnessMap: primaryTexturedMat.roughnessMap || null,
                metalnessMap: primaryTexturedMat.metalnessMap || null,
                emissiveMap: primaryTexturedMat.emissiveMap || null,
                emissive: primaryTexturedMat.emissive
                  ? primaryTexturedMat.emissive.clone()
                  : new THREE.Color(0x000000),
                emissiveIntensity: primaryTexturedMat.emissiveIntensity ?? 1.0,
                metalness: Math.min(rawMetal, 0.32),
                roughness: Math.max(rawRough, 0.48),
              });
            } else {
              const avgRoughness =
                totalVertices > 0 ? weightedRoughness / totalVertices : 0.65;
              const avgMetalness =
                totalVertices > 0 ? weightedMetalness / totalVertices : 0.2;
              unifiedMaterial = new THREE.MeshStandardMaterial({
                color: 0xffffff,
                vertexColors: true,
                metalness: Math.min(Math.max(0.0, avgMetalness), 0.38),
                roughness: Math.max(Math.min(0.92, avgRoughness), 0.46),
              });
            }

            // V-02 CRITICAL MATERIAL SANITIZATION:
            // Eliminate any BLEND/MASK alpha stipple holes and BackSide shadow culling!
            unifiedMaterial.color.setHex(0xffffff);
            unifiedMaterial.vertexColors = true;
            unifiedMaterial.transparent = false;
            unifiedMaterial.opacity = 1.0;
            unifiedMaterial.alphaTest = 0.0;
            unifiedMaterial.depthWrite = true;
            unifiedMaterial.depthTest = true;
            unifiedMaterial.side = THREE.DoubleSide;
            unifiedMaterial.shadowSide = THREE.DoubleSide;

            if (stem === 'prop_tree_pine') {
              unifiedMaterial.roughness = Math.max(unifiedMaterial.roughness, 0.88);
              unifiedMaterial.metalness = Math.min(unifiedMaterial.metalness, 0.02);
              unifiedMaterial.envMapIntensity = 0.36;
            }

            if (vat) {
              applyVatToMaterial(unifiedMaterial, vat);
            }

            if (fogOfWar) {
              fogOfWar.applyToMaterial(unifiedMaterial);
            }

            const finalBox = mergedGeometry.boundingBox;
            const size = new THREE.Vector3();
            finalBox.getSize(size);
            const indexOrVertCount = mergedGeometry.index
              ? mergedGeometry.index.count
              : mergedGeometry.attributes.position.count;
            const triangles = Math.floor(indexOrVertCount / 3);

            resolve({
              name: stem,
              fileName,
              geometry: mergedGeometry,
              material: unifiedMaterial,
              vat,
              hasTexture,
              minY: finalBox.min.y,
              maxY: finalBox.max.y,
              size,
              triangles,
            });
          } catch (err) {
            reject(err);
          }
        },
        (err) => {
          reject(new Error(`GLTFLoader.parse failed for ${fileName}: ${err?.message || err}`));
        }
      );
    });
  }

  /**
   * Retrieves a normalized asset record by name ("tent" or "tent.glb").
   */
  get(nameOrFile) {
    if (!nameOrFile) return null;
    const direct = this.assets.get(nameOrFile);
    if (direct) return direct;
    const stem = String(nameOrFile).replace(/\.glb$/i, '');
    return this.assets.get(stem) || null;
  }

  has(nameOrFile) {
    return Boolean(this.get(nameOrFile));
  }

  /**
   * Instantiates a single-draw-call THREE.Mesh from the loaded .glb record.
   */
  createMesh(nameOrFile, options = {}) {
    const rec = this.get(nameOrFile);
    if (!rec) {
      throw new Error(`Required GLB asset "${nameOrFile}" is not loaded`);
    }
    let mat = options.material || rec.material;
    if (!options.material && options.cloneMaterial) {
      mat = rec.material.clone();
      if (rec.vat) {
        mat.userData = { ...mat.userData, vatPatched: false };
        applyVatToMaterial(mat, rec.vat);
      }
    }
    const mesh = new THREE.Mesh(rec.geometry, mat);
    mesh.castShadow = options.castShadow !== false;
    mesh.receiveShadow = options.receiveShadow !== false;
    mesh.name = rec.name;
    return mesh;
  }

  getStats() {
    return {
      requiredCount: this.requiredFiles.length,
      loadedCount: this.requiredFiles.filter((f) => this.assets.has(f)).length,
      fallbackBoxCount: this.fallbackBoxCount,
    };
  }

  dispose() {
    const seen = new Set();
    for (const rec of this.assets.values()) {
      if (seen.has(rec)) continue;
      seen.add(rec);
      rec.geometry.dispose();
      rec.material.dispose();
      if (rec.vat) {
        rec.vat.posTex.dispose();
        rec.vat.normTex.dispose();
      }
    }
    this.assets.clear();
  }
}
