// src/ai/flowField.js — Zero-Allocation 120x120 Dijkstra Flow Field & Flat Spatial Hash

import { canStepBetween } from './elevation.js';

const TERRAIN_WATER = 1;
const TERRAIN_ROCK = 2;
const TERRAIN_FOREST = 3;

const NEIGHBOR_DX = [1, -1, 0, 0, 1, 1, -1, -1];
const NEIGHBOR_DZ = [0, 0, 1, -1, 1, -1, 1, -1];
const NEIGHBOR_DIST = [1.0, 1.0, 1.0, 1.0, Math.SQRT2, Math.SQRT2, Math.SQRT2, Math.SQRT2];

/**
 * Zero-allocation 120x120 Dijkstra Integration + Vector Flow Field using an indexed binary min-heap.
 * Respects 3D elevation/ramp transitions via canStepBetween and weights destructible walls at (40 + hp / 25).
 */
export class FlowField {
  constructor(width = 120, height = 120) {
    this.width = width;
    this.height = height;
    this.size = width * height;

    this.costGrid = new Float32Array(this.size);
    this.integrationGrid = new Float32Array(this.size);
    this.dirX = new Float32Array(this.size);
    this.dirZ = new Float32Array(this.size);

    // Indexed binary min-heap (zero per-rebuild allocations, O(log N) decrease-key)
    this._heapNodes = new Int32Array(this.size);
    this._heapPos = new Int32Array(this.size);
    this._heapSize = 0;

    this.targetX = 60;
    this.targetZ = 60;
  }

  _ensureSize(w, h) {
    if (w === this.width && h === this.height) return;
    this.width = w;
    this.height = h;
    this.size = w * h;
    this.costGrid = new Float32Array(this.size);
    this.integrationGrid = new Float32Array(this.size);
    this.dirX = new Float32Array(this.size);
    this.dirZ = new Float32Array(this.size);
    this._heapNodes = new Int32Array(this.size);
    this._heapPos = new Int32Array(this.size);
  }

  _heapSwap(i, j) {
    const nodes = this._heapNodes;
    const pos = this._heapPos;
    const ni = nodes[i];
    const nj = nodes[j];
    nodes[i] = nj;
    nodes[j] = ni;
    pos[nj] = i;
    pos[ni] = j;
  }

  _heapBubbleUp(idx) {
    const nodes = this._heapNodes;
    const dist = this.integrationGrid;
    let i = idx;
    while (i > 0) {
      const parent = (i - 1) >> 1;
      if (dist[nodes[i]] < dist[nodes[parent]]) {
        this._heapSwap(i, parent);
        i = parent;
      } else {
        break;
      }
    }
  }

  _heapSinkDown(idx) {
    const nodes = this._heapNodes;
    const dist = this.integrationGrid;
    const n = this._heapSize;
    let i = idx;
    while (true) {
      const left = (i << 1) + 1;
      const right = left + 1;
      let smallest = i;
      if (left < n && dist[nodes[left]] < dist[nodes[smallest]]) {
        smallest = left;
      }
      if (right < n && dist[nodes[right]] < dist[nodes[smallest]]) {
        smallest = right;
      }
      if (smallest !== i) {
        this._heapSwap(i, smallest);
        i = smallest;
      } else {
        break;
      }
    }
  }

  _heapPushOrDecrease(tileIdx) {
    const existingPos = this._heapPos[tileIdx];
    if (existingPos !== -1) {
      this._heapBubbleUp(existingPos);
    } else {
      const pos = this._heapSize;
      this._heapNodes[pos] = tileIdx;
      this._heapPos[tileIdx] = pos;
      this._heapSize = pos + 1;
      this._heapBubbleUp(pos);
    }
  }

  _heapPop() {
    const top = this._heapNodes[0];
    this._heapPos[top] = -1;
    this._heapSize--;
    if (this._heapSize > 0) {
      const last = this._heapNodes[this._heapSize];
      this._heapNodes[0] = last;
      this._heapPos[last] = 0;
      this._heapSinkDown(0);
    }
    return top;
  }

  rebuild(state, targetX, targetZ) {
    const w = state.gridWidth || state.width || state.config.world_config.grid_width;
    const h = state.gridHeight || state.height || state.config.world_config.grid_height;
    this._ensureSize(w, h);

    const spawnCfg = state.config.world_config.command_center_spawn;
    const rawTx = targetX !== undefined && targetX !== null ? targetX : spawnCfg.x;
    const rawTz = targetZ !== undefined && targetZ !== null ? targetZ : spawnCfg.z;
    const tx = Math.max(0, Math.min(w - 1, Math.floor(rawTx)));
    const tz = Math.max(0, Math.min(h - 1, Math.floor(rawTz)));
    this.targetX = tx;
    this.targetZ = tz;

    const costGrid = this.costGrid;
    const integrationGrid = this.integrationGrid;
    const terrain = state.terrain;
    const size = this.size;

    // 1. Base terrain traversal cost
    for (let i = 0; i < size; i++) {
      const t = terrain[i];
      if (t === TERRAIN_WATER || t === TERRAIN_ROCK || t === TERRAIN_FOREST) {
        costGrid[i] = Infinity;
      } else {
        costGrid[i] = 1.0;
      }
      integrationGrid[i] = Infinity;
      this._heapPos[i] = -1;
    }
    this._heapSize = 0;

    // 2. Building traversal weights (walls = 40 + hp / 25, INFECTED_RUIN = Infinity)
    let targetBuilding = null;
    const buildings = state.buildings || [];
    for (let i = 0; i < buildings.length; i++) {
      const b = buildings[i];
      if (!b || b._removed) continue;
      const bType = b.typeId || b.type;
      const def = state.config.buildings[bType];
      const bx = b.x;
      const bz = b.z;
      const bw = b.w || (def ? def.footprint[0] : 1);
      const bh = b.h || (def ? def.footprint[1] : 1);

      if (tx >= bx && tx < bx + bw && tz >= bz && tz < bz + bh && b.state !== 'INFECTED_RUIN' && b.hp > 0) {
        targetBuilding = b;
      }

      let tileCost;
      if (b.state === 'INFECTED_RUIN') {
        tileCost = Infinity;
      } else if (b.hp <= 0) {
        continue;
      } else if (bType === 'wall_wood' || bType === 'wall_stone') {
        tileCost = 40.0 + b.hp / 25.0;
      } else {
        tileCost = 60.0 + b.hp / 25.0;
      }

      for (let z = bz; z < bz + bh; z++) {
        if (z < 0 || z >= h) continue;
        const rowOff = z * w;
        for (let x = bx; x < bx + bw; x++) {
          if (x < 0 || x >= w) continue;
          costGrid[rowOff + x] = tileCost;
        }
      }
    }

    // 3. Seed target tile(s) at distance 0
    if (targetBuilding) {
      const def = state.config.buildings[targetBuilding.typeId || targetBuilding.type];
      const bw = targetBuilding.w || (def ? def.footprint[0] : 1);
      const bh = targetBuilding.h || (def ? def.footprint[1] : 1);
      for (let z = targetBuilding.z; z < targetBuilding.z + bh; z++) {
        if (z < 0 || z >= h) continue;
        const rowOff = z * w;
        for (let x = targetBuilding.x; x < targetBuilding.x + bw; x++) {
          if (x < 0 || x >= w) continue;
          const idx = rowOff + x;
          integrationGrid[idx] = 0.0;
          this._heapPushOrDecrease(idx);
        }
      }
    } else {
      let seedIdx = tz * w + tx;
      if (!Number.isFinite(costGrid[seedIdx])) {
        // Nearest walkable tile fallback if target landed on an obstacle
        let found = -1;
        for (let r = 1; r <= 8 && found === -1; r++) {
          for (let dz = -r; dz <= r && found === -1; dz++) {
            const sz = tz + dz;
            if (sz < 0 || sz >= h) continue;
            for (let dx = -r; dx <= r; dx++) {
              const sx = tx + dx;
              if (sx < 0 || sx >= w) continue;
              const si = sz * w + sx;
              if (Number.isFinite(costGrid[si])) {
                found = si;
                break;
              }
            }
          }
        }
        if (found !== -1) seedIdx = found;
      }
      integrationGrid[seedIdx] = 0.0;
      this._heapPushOrDecrease(seedIdx);
    }

    // 4. Backward Dijkstra relaxation (checks canStepBetween(state, nx, nz, cx, cz))
    while (this._heapSize > 0) {
      const curr = this._heapPop();
      const currDist = integrationGrid[curr];
      const cx = curr % w;
      const cz = (curr / w) | 0;

      for (let d = 0; d < 8; d++) {
        const dx = NEIGHBOR_DX[d];
        const dz = NEIGHBOR_DZ[d];
        const nx = cx + dx;
        const nz = cz + dz;
        if (nx < 0 || nx >= w || nz < 0 || nz >= h) continue;

        const nIdx = nz * w + nx;
        const nCost = costGrid[nIdx];
        if (!Number.isFinite(nCost)) continue;

        // Prevent diagonal squeezing between touching walls/buildings/ruins
        if (dx !== 0 && dz !== 0) {
          if (costGrid[cz * w + nx] > 1.0 || costGrid[nz * w + cx] > 1.0) {
            continue;
          }
        }

        // Unit steps FROM (nx, nz) TO (cx, cz)
        if (!canStepBetween(state, nx, nz, cx, cz)) {
          continue;
        }

        const nextDist = currDist + nCost * NEIGHBOR_DIST[d];
        if (nextDist < integrationGrid[nIdx]) {
          integrationGrid[nIdx] = nextDist;
          this._heapPushOrDecrease(nIdx);
        }
      }
    }

    // 5. Compute normalized steepest-descent vector field
    const dirX = this.dirX;
    const dirZ = this.dirZ;

    for (let z = 0; z < h; z++) {
      const rowOff = z * w;
      for (let x = 0; x < w; x++) {
        const idx = rowOff + x;
        const myDist = integrationGrid[idx];
        if (!Number.isFinite(myDist) || myDist <= 0.0) {
          dirX[idx] = 0.0;
          dirZ[idx] = 0.0;
          continue;
        }

        let bestSlope = -Infinity;
        let bestDx = 0.0;
        let bestDz = 0.0;

        for (let d = 0; d < 8; d++) {
          const dx = NEIGHBOR_DX[d];
          const dz = NEIGHBOR_DZ[d];
          const nx = x + dx;
          const nz = z + dz;
          if (nx < 0 || nx >= w || nz < 0 || nz >= h) continue;

          const nIdx = nz * w + nx;
          const nDist = integrationGrid[nIdx];
          if (!Number.isFinite(nDist) || nDist >= myDist) continue;

          if (dx !== 0 && dz !== 0) {
            if (costGrid[z * w + nx] > 1.0 || costGrid[nz * w + x] > 1.0) {
              continue;
            }
          }

          if (!canStepBetween(state, x, z, nx, nz)) {
            continue;
          }

          const slope = (myDist - nDist) / NEIGHBOR_DIST[d];
          if (slope > bestSlope) {
            bestSlope = slope;
            bestDx = dx;
            bestDz = dz;
          }
        }

        if (bestDx !== 0.0 || bestDz !== 0.0) {
          const invLen = 1.0 / Math.hypot(bestDx, bestDz);
          dirX[idx] = bestDx * invLen;
          dirZ[idx] = bestDz * invLen;
        } else {
          dirX[idx] = 0.0;
          dirZ[idx] = 0.0;
        }
      }
    }
  }

  sampleDirection(x, z, out = null) {
    const tx = Math.max(0, Math.min(this.width - 1, Math.floor(x)));
    const tz = Math.max(0, Math.min(this.height - 1, Math.floor(z)));
    const idx = tz * this.width + tx;
    const vx = this.dirX[idx];
    const vz = this.dirZ[idx];
    if (out) {
      out.x = vx;
      out.z = vz;
      return out;
    }
    return { x: vx, z: vz };
  }
}

/**
 * Zero-allocation flat linked-list spatial hash grid (default cellSize = 2.0) for Boids separation & target queries.
 */
export class SpatialHash {
  constructor(worldWidth = 120, worldHeight = 120, cellSize = 2.0, initialCapacity = 4096) {
    this.worldWidth = worldWidth;
    this.worldHeight = worldHeight;
    this.cellSize = cellSize;
    this.invCellSize = 1.0 / cellSize;
    this.cols = Math.max(1, Math.ceil(worldWidth / cellSize));
    this.rows = Math.max(1, Math.ceil(worldHeight / cellSize));

    this.head = new Int32Array(this.cols * this.rows);
    this.head.fill(-1);

    this.capacity = initialCapacity;
    this.next = new Int32Array(this.capacity);
    this.entId = new Array(this.capacity);
    this.entX = new Float32Array(this.capacity);
    this.entZ = new Float32Array(this.capacity);
    this.count = 0;
  }

  _grow() {
    const nextCap = this.capacity * 2;
    const newNext = new Int32Array(nextCap);
    newNext.set(this.next);
    const newX = new Float32Array(nextCap);
    newX.set(this.entX);
    const newZ = new Float32Array(nextCap);
    newZ.set(this.entZ);
    this.entId.length = nextCap;
    this.next = newNext;
    this.entX = newX;
    this.entZ = newZ;
    this.capacity = nextCap;
  }

  clear() {
    this.head.fill(-1);
    this.count = 0;
  }

  insert(id, x, z) {
    if (this.count >= this.capacity) {
      this._grow();
    }
    let cx = Math.floor(x * this.invCellSize);
    let cz = Math.floor(z * this.invCellSize);
    if (cx < 0) cx = 0;
    else if (cx >= this.cols) cx = this.cols - 1;
    if (cz < 0) cz = 0;
    else if (cz >= this.rows) cz = this.rows - 1;

    const cellIdx = cz * this.cols + cx;
    const slot = this.count++;
    this.entId[slot] = id;
    this.entX[slot] = x;
    this.entZ[slot] = z;
    this.next[slot] = this.head[cellIdx];
    this.head[cellIdx] = slot;
  }

  queryRadius(x, z, r, outArray = []) {
    outArray.length = 0;
    const rSq = r * r;
    let minCx = Math.floor((x - r) * this.invCellSize);
    let maxCx = Math.floor((x + r) * this.invCellSize);
    let minCz = Math.floor((z - r) * this.invCellSize);
    let maxCz = Math.floor((z + r) * this.invCellSize);

    if (minCx < 0) minCx = 0;
    if (maxCx >= this.cols) maxCx = this.cols - 1;
    if (minCz < 0) minCz = 0;
    if (maxCz >= this.rows) maxCz = this.rows - 1;

    for (let cz = minCz; cz <= maxCz; cz++) {
      const rowOff = cz * this.cols;
      for (let cx = minCx; cx <= maxCx; cx++) {
        let slot = this.head[rowOff + cx];
        while (slot !== -1) {
          const dx = this.entX[slot] - x;
          const dz = this.entZ[slot] - z;
          if (dx * dx + dz * dz <= rSq) {
            outArray.push(this.entId[slot]);
          }
          slot = this.next[slot];
        }
      }
    }

    return outArray;
  }
}
