// src/core/economy.js — Colony Pool Calculation & 8-Hour Economy Settlement Engine

const STOCKPILE_KEYS = ['gold', 'wood', 'stone', 'iron', 'oil'];

function computeHunterAdjacencyBonus(state, b, spec) {
  const adj = spec.adjacency_bonus;
  if (!adj || !Array.isArray(adj.terrains)) return 0;
  let matchingTiles = 0;
  for (let z = b.z - 1; z <= b.z + b.h; z++) {
    for (let x = b.x - 1; x <= b.x + b.w; x++) {
      const inside = x >= b.x && x < b.x + b.w && z >= b.z && z < b.z + b.h;
      if (inside || !state.inBounds(x, z)) continue;
      const t = state.getTerrain(x, z);
      if (adj.terrains.includes(t)) {
        matchingTiles++;
      }
    }
  }
  const bonus = matchingTiles * (adj.per_tile || 2);
  return Math.min(adj.max_bonus ?? 8, bonus);
}

function computeBuildingHarvestOutputs(state, b, spec, powerMult) {
  const out = { gold: 0, wood: 0, stone: 0, iron: 0, oil: 0 };
  const rule = spec.harvest_rule;
  if (!rule || b.state !== 'ACTIVE') return out;

  if (rule.fixed_tick_yield !== undefined && rule.output) {
    out[rule.output] += Math.floor(rule.fixed_tick_yield * powerMult);
    return out;
  }

  const yieldPerTile = rule.yield_per_tile || 2;
  const claimed = Array.isArray(b.claimedList) ? b.claimedList : [];

  if (rule.output) {
    const raw = claimed.length * yieldPerTile;
    out[rule.output] += Math.floor(raw * powerMult);
  } else if (rule.terrain_4_output || rule.terrain_5_output) {
    let t4Count = 0;
    let t5Count = 0;
    for (const tileIdx of claimed) {
      const t = state.terrain[tileIdx];
      if (t === 4) t4Count++;
      else if (t === 5) t5Count++;
    }
    if (rule.terrain_4_output && t4Count > 0) {
      out[rule.terrain_4_output] += Math.floor(t4Count * yieldPerTile * powerMult);
    }
    if (rule.terrain_5_output && t5Count > 0) {
      out[rule.terrain_5_output] += Math.floor(t5Count * yieldPerTile * powerMult);
    }
  }

  return out;
}

export function recomputePoolsAndIncome(state) {
  const config = state.config;
  const baseCaps = config.world_config.base_storage_caps;

  const caps = {
    gold: baseCaps.gold,
    wood: baseCaps.wood,
    stone: baseCaps.stone,
    iron: baseCaps.iron,
    oil: baseCaps.oil,
  };

  const pools = {
    colonists: 0,
    workers: 0,
    food: 0,
    energy: 0,
  };

  const income = {
    gold: 0,
    wood: 0,
    stone: 0,
    iron: 0,
    oil: 0,
  };

  for (const b of state.buildings) {
    if (!b || b.state === 'INFECTED_RUIN' || b._removed) continue;
    const spec = config.buildings[b.typeId];
    if (!spec) continue;

    const net = spec.net_effects || {};
    const isActive = b.state === 'ACTIVE';
    const isUnderConstruction = b.state === 'UNDER_CONSTRUCTION';
    const powerMult = b.typeId === 'command_center' || b.isPowered !== false ? 1.0 : 0.5;

    // Update combat tower effective cooldown dynamically based on power status (G-03: 1.5s -> 3.0s)
    if (spec.combat) {
      b.baseCooldownSec = spec.combat.cooldown_sec;
      b.effectiveCooldownSec = powerMult < 1.0 ? spec.combat.cooldown_sec * 2.0 : spec.combat.cooldown_sec;
      b.cooldownSec = b.effectiveCooldownSec;
    }

    if (isUnderConstruction) {
      // Reserve negative pool consumption immediately upon placement so queued ghosts cannot drive pools < 0
      if ((net.workers || 0) < 0) pools.workers += net.workers;
      if ((net.food || 0) < 0) pools.food += net.food;
      if ((net.energy || 0) < 0) pools.energy += net.energy;
      continue;
    }

    if (!isActive) continue;

    // Storage bonus (warehouse)
    if (spec.storage_bonus) {
      for (const k of STOCKPILE_KEYS) {
        if (spec.storage_bonus[k]) {
          caps[k] += spec.storage_bonus[k];
        }
      }
    }

    // Pool contributions
    if (net.colonists) {
      pools.colonists += net.colonists > 0 ? Math.floor(net.colonists * powerMult) : net.colonists;
    }
    if (net.workers) {
      pools.workers += net.workers > 0 ? Math.floor(net.workers * powerMult) : net.workers;
    }

    // Food contribution (including hunter_cottage WATER/FOREST adjacency bonus +2/tile up to +8)
    let bFood = net.food || 0;
    if (bFood > 0 && spec.adjacency_bonus && spec.adjacency_bonus.resource === 'food') {
      bFood += computeHunterAdjacencyBonus(state, b, spec);
    }
    if (bFood > 0) {
      pools.food += Math.floor(bFood * powerMult);
    } else if (bFood < 0) {
      pools.food += bFood;
    }

    // Energy contribution (power_plant drops +60 -> +20 when starved of wood)
    let bEnergy = net.energy || 0;
    if (bEnergy > 0 && spec.upkeep_resource_per_tick && b.starved) {
      if (spec.upkeep_resource_per_tick.fallback_energy_if_starved !== undefined) {
        bEnergy = spec.upkeep_resource_per_tick.fallback_energy_if_starved;
      }
    }
    if (bEnergy > 0) {
      pools.energy += Math.floor(bEnergy * powerMult);
    } else if (bEnergy < 0) {
      pools.energy += bEnergy;
    }

    // Gold tick income / upkeep
    const goldTick = net.gold_tick || 0;
    if (goldTick > 0) {
      income.gold += Math.floor(goldTick * powerMult);
    } else if (goldTick < 0) {
      income.gold += goldTick;
    }

    // Harvester resource production
    const harvest = computeBuildingHarvestOutputs(state, b, spec, powerMult);
    for (const k of STOCKPILE_KEYS) {
      income[k] += harvest[k];
    }
    b.lastTickOutput = harvest;

    // Building resource upkeep delta (e.g., power_plant -5 wood, flame_tower -2 oil)
    if (spec.upkeep_resource_per_tick) {
      for (const k of STOCKPILE_KEYS) {
        if (spec.upkeep_resource_per_tick[k]) {
          income[k] -= spec.upkeep_resource_per_tick[k];
        }
      }
    }

    // Queued unit training reserves workers immediately
    if (Array.isArray(b.trainQueue) && b.trainQueue.length > 0) {
      for (const q of b.trainQueue) {
        const uSpec = config.units.friendly[q.unitId];
        if (uSpec && uSpec.cost && uSpec.cost.workers) {
          pools.workers -= uSpec.cost.workers;
        }
      }
    }
  }

  // Active friendly units worker occupancy & tick upkeep
  for (const u of state.friendlyUnits) {
    if (!u || u.hp <= 0) continue;
    const uSpec = config.units.friendly[u.typeId];
    if (!uSpec) continue;
    if (uSpec.cost && uSpec.cost.workers) {
      pools.workers -= uSpec.cost.workers;
    }
    if (uSpec.tick_upkeep) {
      for (const k of STOCKPILE_KEYS) {
        if (uSpec.tick_upkeep[k]) {
          income[k] -= uSpec.tick_upkeep[k];
        }
      }
    }
  }

  state.storageCaps = caps;
  state.pools = pools;
  state.incomePerTick = income;

  // Clamp stockpiles if a warehouse was lost or infected
  for (const k of STOCKPILE_KEYS) {
    if (state.resources[k] > caps[k]) {
      state.resources[k] = caps[k];
    }
    if (state.resources[k] < 0) {
      state.resources[k] = 0;
    }
  }

  return { pools, storageCaps: caps, incomePerTick: income };
}

export function runEconomyTick(state) {
  const config = state.config;

  // 1. Process fuel/resource upkeep for active buildings first (power_plant 5 wood, flame_tower 2 oil)
  // Checking current stockpile before adding new tick harvest guarantees starvation triggers when wood === 0.
  for (const b of state.buildings) {
    if (!b || b.state !== 'ACTIVE' || b._removed) continue;
    const spec = config.buildings[b.typeId];
    if (!spec || !spec.upkeep_resource_per_tick) continue;

    let starved = false;
    for (const k of STOCKPILE_KEYS) {
      const req = spec.upkeep_resource_per_tick[k];
      if (!req) continue;
      if ((state.resources[k] || 0) >= req) {
        state.resources[k] -= req;
      } else {
        state.resources[k] = 0;
        starved = true;
      }
    }
    b.starved = starved;
  }

  // 2. Accumulate gold & harvest production from active buildings
  const delta = { gold: 0, wood: 0, stone: 0, iron: 0, oil: 0 };

  for (const b of state.buildings) {
    if (!b || b.state !== 'ACTIVE' || b._removed) continue;
    const spec = config.buildings[b.typeId];
    if (!spec) continue;

    const powerMult = b.typeId === 'command_center' || b.isPowered !== false ? 1.0 : 0.5;
    const net = spec.net_effects || {};
    const goldTick = net.gold_tick || 0;
    if (goldTick > 0) {
      delta.gold += Math.floor(goldTick * powerMult);
    } else if (goldTick < 0) {
      delta.gold += goldTick;
    }

    const harvest = computeBuildingHarvestOutputs(state, b, spec, powerMult);
    for (const k of STOCKPILE_KEYS) {
      delta[k] += harvest[k];
    }
  }

  // 3. Deduct friendly unit upkeep
  for (const u of state.friendlyUnits) {
    if (!u || u.hp <= 0) continue;
    const uSpec = config.units.friendly[u.typeId];
    if (!uSpec || !uSpec.tick_upkeep) continue;
    for (const k of STOCKPILE_KEYS) {
      if (uSpec.tick_upkeep[k]) {
        delta[k] -= uSpec.tick_upkeep[k];
      }
    }
  }

  // 4. Refresh storage caps & pool state (reflecting any newly starved/recovered power_plants)
  recomputePoolsAndIncome(state);

  // 5. Apply resource deltas and clamp strictly to [0, storageCaps[k]]
  for (const k of STOCKPILE_KEYS) {
    const nextVal = (state.resources[k] || 0) + delta[k];
    state.resources[k] = Math.max(0, Math.min(state.storageCaps[k], nextVal));
  }

  return delta;
}
