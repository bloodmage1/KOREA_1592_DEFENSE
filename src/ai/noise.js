// src/ai/noise.js — 120x120 Double-Buffered Acoustic Propagation & 0.75x/s Decay System

const MAX_NOISE = 500.0;
const MIN_TRUNCATE_THRESHOLD = 1.0;

/**
 * Stamps acoustic noise onto tile (tx, tz), clamped strictly within [0.0, 500.0].
 */
export function addNoise(state, tx, tz, amount) {
  if (!state || !state.noiseGrid || amount <= 0) return;
  const w = state.gridWidth || state.width || state.config.world_config.grid_width;
  const h = state.gridHeight || state.height || state.config.world_config.grid_height;
  const ix = Math.floor(tx);
  const iz = Math.floor(tz);
  if (ix < 0 || ix >= w || iz < 0 || iz >= h) return;

  const idx = iz * w + ix;
  const nextVal = state.noiseGrid[idx] + amount;
  state.noiseGrid[idx] = nextVal > MAX_NOISE ? MAX_NOISE : nextVal < 0.0 ? 0.0 : nextVal;
}

/**
 * Executes the 1.0-second acoustic diffusion & decay step (SPEC.md §5.3):
 * - Double-buffered Float32Array pass (zero heap allocations after first tick).
 * - Conservative 4-cardinal transfer: each tile transfers 10% of its value to each of its
 *   4 cardinal neighbors (retaining 60% + 10% inflow from each cardinal neighbor) so total
 *   pre-decay acoustic energy is strictly conserved without runaway feedback amplification.
 * - Multiplies all tiles by 0.75 (25% global decay) and truncates values < 1.0 to 0.0.
 *   Example: 40.0 impulse at (40,40) -> t=1s: center = 18.0, 4 neighbors = 3.0;
 *            t=2s: center = 9.0, 4 neighbors = 2.7, outer < 1.0 truncated to 0.0.
 */
export function tickNoise1Sec(state) {
  if (!state || !state.noiseGrid) return;
  const w = state.gridWidth || state.width || state.config.world_config.grid_width;
  const h = state.gridHeight || state.height || state.config.world_config.grid_height;
  const size = w * h;
  const src = state.noiseGrid;

  if (!state._noiseScratch || state._noiseScratch.length !== size) {
    state._noiseScratch = new Float32Array(size);
  }
  const dst = state._noiseScratch;

  for (let z = 0; z < h; z++) {
    const rowOff = z * w;
    for (let x = 0; x < w; x++) {
      const idx = rowOff + x;
      let diffused = src[idx] * 0.6;

      if (x > 0) diffused += src[idx - 1] * 0.1;
      if (x + 1 < w) diffused += src[idx + 1] * 0.1;
      if (z > 0) diffused += src[idx - w] * 0.1;
      if (z + 1 < h) diffused += src[idx + w] * 0.1;

      let decayed = diffused * 0.75;
      if (decayed < MIN_TRUNCATE_THRESHOLD) {
        decayed = 0.0;
      } else if (decayed > MAX_NOISE) {
        decayed = MAX_NOISE;
      }
      dst[idx] = decayed;
    }
  }

  src.set(dst);
}
