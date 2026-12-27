// src/core/config.js — Runtime layout.json + Joseon 1592 Campaign & DEM loader (never hardcodes layout values)

let _cachedConfig = null;
let _cachedCampaign = null;
let _cachedBusanjin1592 = null;
const _cachedDemMaps = new Map();

function deepClone(obj) {
  if (obj === null || obj === undefined) return obj;
  if (typeof structuredClone === 'function') {
    return structuredClone(obj);
  }
  return JSON.parse(JSON.stringify(obj));
}

export function loadJoseonCampaign() {
  if (typeof window !== 'undefined' && window.__JOSEON_CAMPAIGN__) {
    return deepClone(window.__JOSEON_CAMPAIGN__);
  }
  if (_cachedCampaign) {
    return deepClone(_cachedCampaign);
  }
  if (typeof window !== 'undefined' && typeof XMLHttpRequest !== 'undefined') {
    try {
      const xhr = new XMLHttpRequest();
      xhr.open('GET', '/data/joseon_campaign.json', false);
      xhr.send(null);
      if (xhr.status >= 200 && xhr.status < 300 && xhr.responseText) {
        _cachedCampaign = JSON.parse(xhr.responseText);
        window.__JOSEON_CAMPAIGN__ = _cachedCampaign;
        return deepClone(_cachedCampaign);
      }
    } catch (_err) {
      // Safe fallback below
    }
  }
  return {};
}

export function loadBusanjin1592Map() {
  if (typeof window !== 'undefined' && window.__BUSANJIN_1592_MAP__) {
    return deepClone(window.__BUSANJIN_1592_MAP__);
  }
  if (_cachedBusanjin1592) {
    return deepClone(_cachedBusanjin1592);
  }
  if (typeof window !== 'undefined' && typeof XMLHttpRequest !== 'undefined') {
    try {
      const xhr = new XMLHttpRequest();
      xhr.open('GET', '/data/busanjin_1592_map.json', false);
      xhr.send(null);
      if (xhr.status >= 200 && xhr.status < 300 && xhr.responseText) {
        _cachedBusanjin1592 = JSON.parse(xhr.responseText);
        window.__BUSANJIN_1592_MAP__ = _cachedBusanjin1592;
        return deepClone(_cachedBusanjin1592);
      }
    } catch (_err) {
      // Safe fallback below
    }
  }
  return null;
}

export function loadBattleDemMap(battleId = '01_busanjin') {
  const safeId = String(battleId || '01_busanjin').trim() || '01_busanjin';
  if (
    typeof window !== 'undefined' &&
    window.__JOSEON_DEM_MAPS__ &&
    window.__JOSEON_DEM_MAPS__[safeId]
  ) {
    return window.__JOSEON_DEM_MAPS__[safeId];
  }
  if (_cachedDemMaps.has(safeId)) {
    return _cachedDemMaps.get(safeId);
  }
  if (typeof window !== 'undefined' && typeof XMLHttpRequest !== 'undefined') {
    let mapUrl = `/godot/data/maps/${encodeURIComponent(safeId)}_map.json`;
    const campaign =
      (typeof window !== 'undefined' && window.__JOSEON_CAMPAIGN__) || _cachedCampaign;
    if (campaign && Array.isArray(campaign.battles)) {
      const found = campaign.battles.find((b) => b && b.battle_id === safeId);
      if (found && found.map_file) {
        mapUrl = found.map_file.startsWith('/') ? found.map_file : `/${found.map_file}`;
      }
    }
    try {
      const xhr = new XMLHttpRequest();
      xhr.open('GET', mapUrl, false);
      xhr.send(null);
      if (xhr.status >= 200 && xhr.status < 300 && xhr.responseText) {
        const parsed = JSON.parse(xhr.responseText);
        _cachedDemMaps.set(safeId, parsed);
        if (typeof window !== 'undefined') {
          window.__JOSEON_DEM_MAPS__ = window.__JOSEON_DEM_MAPS__ || {};
          window.__JOSEON_DEM_MAPS__[safeId] = parsed;
        }
        return parsed;
      }
    } catch (_err) {
      // Safe fallback below
    }
  }
  return null;
}

function applyJoseonLocalization(cfg, campaign) {
  if (!cfg || typeof cfg !== 'object') return cfg;
  const camp = campaign && typeof campaign === 'object' ? campaign : {};
  cfg.joseon = camp;

  if (camp.resources && typeof camp.resources === 'object') {
    cfg.resource_labels = deepClone(camp.resources);
  }

  // 1. Buildings display names & descriptions ONLY (zero numeric/footprint changes)
  if (cfg.buildings && camp.buildings) {
    for (const [bId, bSpec] of Object.entries(cfg.buildings)) {
      const jb = camp.buildings[bId];
      if (!bSpec || !jb) continue;
      if (typeof jb.name === 'string' && jb.name) {
        bSpec.name = jb.name;
      }
      const desc = jb.description ?? jb.desc;
      if (typeof desc === 'string' && desc) {
        bSpec.description = desc;
      }
    }
  }

  // 2. Friendly & Infected unit display names & descriptions ONLY
  if (cfg.units && camp.units) {
    if (cfg.units.friendly) {
      for (const [uId, uSpec] of Object.entries(cfg.units.friendly)) {
        const ju = camp.units[uId] || (camp.units.friendly && camp.units.friendly[uId]);
        if (!uSpec || !ju) continue;
        if (typeof ju.name === 'string' && ju.name) {
          uSpec.name = ju.name;
        }
        const desc = ju.description ?? ju.desc;
        if (typeof desc === 'string' && desc) {
          uSpec.description = desc;
        }
      }
    }
    if (cfg.units.infected) {
      for (const [uId, uSpec] of Object.entries(cfg.units.infected)) {
        const ju = camp.units[uId] || (camp.units.infected && camp.units.infected[uId]);
        if (!uSpec || !ju) continue;
        if (typeof ju.name === 'string' && ju.name) {
          uSpec.name = ju.name;
        }
        const desc = ju.description ?? ju.desc;
        if (typeof desc === 'string' && desc) {
          uSpec.description = desc;
        }
      }
    }
  }

  // 3. Tech tree display names & descriptions ONLY
  if (Array.isArray(cfg.tech_tree) && camp.tech_tree) {
    for (let i = 0; i < cfg.tech_tree.length; i++) {
      const node = cfg.tech_tree[i];
      if (!node || !node.id) continue;
      const jt = Array.isArray(camp.tech_tree)
        ? camp.tech_tree.find((t) => t && t.id === node.id)
        : camp.tech_tree[node.id];
      if (!jt) continue;
      if (typeof jt.name === 'string' && jt.name) {
        node.name = jt.name;
      }
      const desc = jt.description ?? jt.desc;
      if (typeof desc === 'string' && desc) {
        node.description = desc;
      }
    }
  }

  // 4. Command grid category tab labels ONLY (preserving pixel coordinates)
  const tabs = cfg.ui_layout?.command_grid_panel?.category_tabs;
  if (Array.isArray(tabs) && camp.tabs) {
    for (let i = 0; i < tabs.length; i++) {
      const tab = tabs[i];
      if (!tab || !tab.id) continue;
      const label = camp.tabs[tab.id];
      if (typeof label === 'string' && label) {
        tab.label = label;
      }
    }
  }

  return cfg;
}

function loadRawLayoutConfig() {
  if (typeof window !== 'undefined' && window.__LAYOUT_CONFIG__) {
    return deepClone(window.__LAYOUT_CONFIG__);
  }
  if (_cachedConfig) {
    return deepClone(_cachedConfig);
  }
  if (typeof window !== 'undefined' && typeof XMLHttpRequest !== 'undefined') {
    const xhr = new XMLHttpRequest();
    xhr.open('GET', '/layout.json', false);
    xhr.send(null);
    if (xhr.status >= 200 && xhr.status < 300) {
      _cachedConfig = JSON.parse(xhr.responseText);
      window.__LAYOUT_CONFIG__ = _cachedConfig;
      return deepClone(_cachedConfig);
    }
  }
  throw new Error('Failed to load layout.json runtime configuration.');
}

export function loadLayoutConfig() {
  const cfg = loadRawLayoutConfig();
  const campaign = loadJoseonCampaign();
  return applyJoseonLocalization(cfg, campaign);
}
