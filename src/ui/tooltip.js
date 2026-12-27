// ============================================================================
// src/ui/tooltip.js
// Joseon Dynasty Tactical Ledger Tooltip (z-index: 950, pointer-events: none)
// + Imjin War (1592) Localization Resolver (`state.config` + `joseon_campaign.json` fallback)
// + Custom Multi-Layered Pictorial Joseon SVG Artwork & State Query Helpers
// ============================================================================

export const JOSEON_CAMPAIGN_DATA = {
  resources: {
    colonists: { name: '백성', unit: '명' },
    workers: { name: '장정', unit: '명' },
    food: { name: '군량', unit: '석' },
    energy: { name: '보급력', unit: '' },
    gold: { name: '군자금', unit: '냥' },
    wood: { name: '목재', unit: '' },
    stone: { name: '석재', unit: '' },
    iron: { name: '철', unit: '' },
    oil: { name: '화약', unit: '' }
  },
  tabs: {
    tab_colonists: '민가/군량',
    tab_resources: '채집/보급',
    tab_industry: '장인/군기',
    tab_military: '병영/축성',
    tab_tech_modal: '병서연구'
  },
  buildings: {
    command_center: {
      name: '조선 궁궐 정전',
      desc: '조선 방어군의 총지휘 본영(근정전 양식). 백성과 장정을 통솔하고 기본 보급망과 군자금을 공급합니다. 함락 시 전투에서 패배합니다.'
    },
    tent: {
      name: '일반 움집',
      desc: '1단계 백성 거처. 수혈 터 위에 볏짚 이엉을 얹은 기본 민가로 장정과 군자금 세수를 제공하며, 함락 시 왜군 방화로 약탈병이 합류합니다.'
    },
    cottage: {
      name: '평민 초가집',
      desc: '2단계 백성 거처. 황토담과 두툼한 초가지붕을 갖춘 민가로 더 많은 장정과 군자금을 확보합니다.'
    },
    stone_house: {
      name: '한옥 기와집',
      desc: '3단계 양반·부호 기와집. 화강암 기단과 팔작 흑기와 지붕으로 내구도와 군자금 세수·장정 동원력이 크게 상승합니다.'
    },
    hunter_cottage: {
      name: '둔전 농막·어살',
      desc: '적송 숲과 해안·하천 인접지에서 군량미를 채집·어획합니다. 숲·물 타일이 인접할수록 군량 수확량이 증가합니다.'
    },
    sawmill: {
      name: '조선 제재소',
      desc: '인접한 한국 적송 숲에서 원목을 벌채하고 거두리톱으로 켜서 축성·화차 제작용 목재를 생산합니다.'
    },
    quarry: {
      name: '채석장·철장',
      desc: '거중기와 대장 시설로 화강암 석맥에서는 축성용 석재를, 철광맥에서는 갑주·총통 주조용 철을 채굴합니다.'
    },
    oil_platform: {
      name: '염초청(화약소)',
      desc: '유황·염초지 위에 설치하여 무쇠 대가마솥에서 염초를 정제, 총통·신기전·맹화유 운용에 필수인 화약을 생산합니다.'
    },
    tesla_tower: {
      name: '봉수대',
      desc: '화강암 연대 위 봉화와 오방기로 아군 지휘·보급 영역을 확장합니다. 파괴 시 반경 내 건물의 효율이 50%로 급감합니다.'
    },
    power_plant: {
      name: '군수 보급청',
      desc: '대형 물레방아 수차와 대취사장 아궁이를 가동해 대규모 보급력(+60)을 공급합니다. 매 정산마다 목재 5를 연료로 소모합니다.'
    },
    warehouse: {
      name: '사창·군량고',
      desc: '고상식 기와 군량·군기 창고로 군자금(+2000) 및 목재·석재·철·화약(+100) 비축 상한을 대폭 확장합니다.'
    },
    wood_workshop: {
      name: '선공감·장인방',
      desc: '1단계 군사·토목 기술 연구소. 초가 개량, 사창 비축, 읍성 석성 축성술, 장창·두정갑 교범, 신기전 화차 포루를 연구합니다.'
    },
    foundry: {
      name: '군기시(화포국)',
      desc: '2단계 화약·중화기 연구소. 발풀무 용광로에서 청동 총통을 주조하며 승자총통, 염초 정제, 맹화유 화통, 중갑 화차병을 해금합니다.'
    },
    soldiers_center: {
      name: '훈련도감 병영',
      desc: '조선 방어군 정예 병력(각궁수, 관군 장창·방패병, 승자총통 사수, 신기전·화통군)을 훈련·배치하는 군영입니다.'
    },
    wall_wood: {
      name: '야전 목책·녹각목',
      desc: '통나무 말뚝과 사선 녹각목 가시로 왜군의 돌격을 저지하는 1차 방벽입니다. 아군 화살과 총통 사격은 너머로 통과합니다.'
    },
    wall_stone: {
      name: '읍성 화강암 석성',
      desc: '여장과 총안을 갖춘 견고한 조선 화강암 성벽. 성벽 뒤 아군은 왜군 조총(텟포) 사격 피해를 75% 경감받습니다.'
    },
    ballista_tower: {
      name: '신기전 화차 포루',
      desc: '화강암 포루 위 360도 회전 신기전 화차를 거치한 원거리 화력탑. 고지대(+2.5m) 배치 시 사거리와 시야가 +2.0 증가합니다.'
    },
    flame_tower: {
      name: '맹화유 화통 포루',
      desc: '전방 60도 원뿔 범위에 맹화유 화염을 분사하여 밀집 돌격하는 왜군 무리를 광역 소각하는 근접 방어 포루입니다.'
    },
    raise_dondae: {
      name: '석축 지대 높이기 (돈대)',
      desc: '평지(0.0m)에 화강암 축대를 쌓아 +2.5m 고지대(돈대)로 실시간 융기시킵니다. 좌클릭(2×2) 또는 드래그로 자유롭게 성곽 지대를 넓힐 수 있으며, 위에서는 사거리 +2.0·왜군 조총 피해 75% 경감을 받습니다. (타일당 25냥·석재 2)'
    },
    build_ramp: {
      name: '박석 경사로 설치',
      desc: '고지대(+2.5m) 절벽과 평지(0.0m)를 잇는 2×2 화강암 박석 계단 경사로를 설치해 아군 병력이 돈대 위로 오르내리게 합니다. 인접 절벽을 자동 감지하며 [G] 키로 방향을 회전합니다. (60냥·석재 4)'
    }
  },
  units: {
    ranger: {
      name: '조선 각궁수',
      desc: '복합 만곡궁(각궁)으로 무장한 조선 원거리 궁수. 발사 소음이 매우 적어 주변 왜군을 자극하지 않고 정밀 사격하며 고지대에서 사거리가 증가합니다.'
    },
    soldier: {
      name: '관군 장창·방패병',
      desc: '두정갑과 원형 등패, 긴 장창으로 길목을 틀어막는 조선 근접 주력 보병. 전면 등패로 왜군 조총 사격 피해를 35% 방호하며 근접 장창 찌르기로 적을 저지합니다.'
    },
    sniper: {
      name: '승자총통 사수',
      desc: '청동 승자총통과 철환으로 중갑 사무라이까지 단숨에 관통하는 장거리 화약 사수. 발포 굉음이 커 주변 왜군을 유인합니다.'
    },
    pyro_mech: {
      name: '신기전·중갑 화통군',
      desc: '중장갑 두정갑과 휴대용 다연장 화통·신기전 발사기로 전방 50도 부채꼴 범위의 왜군 군집을 불태우는 최정예 중화기병입니다.'
    },
    walker: {
      name: '왜군 야리 아시가루',
      desc: '진가사 투구와 긴 대나무 창(나가야리)으로 무장하고 대규모로 진격해 오는 왜군 기본 장창 졸병입니다.'
    },
    runner: {
      name: '왜군 가타나 돌격병',
      desc: '등에 사시모노 깃발을 꽂고 일본도를 뽑아 든 채 고속 질주해 방어선과 민가를 방화·강습하는 왜군 선봉 돌격병입니다.'
    },
    spitter: {
      name: '왜군 텟포 조총병',
      desc: '화승총(다네가시마 조총)으로 원거리 사격을 가하는 왜군 조총병. 단, 고지대(+2.5m)나 화강암 석성(여장) 뒤 조선군 사격 시 명중·위력이 25%로 급감합니다.'
    },
    chubby: {
      name: '오오요로이 중갑 사무라이',
      desc: '뿔 가부토와 중후한 오오요로이 대갑으로 무장하고 가나보·대태도로 성벽과 방어선을 분쇄하는 왜군 중장갑 무장입니다.'
    }
  },
  tech_tree: {
    tech_cottage: {
      name: '평민 초가 개량',
      desc: '움집을 황토담과 두툼한 볏짚 이엉의 평민 초가집으로 개량합니다.'
    },
    tech_ballista: {
      name: '신기전 화차 포루',
      desc: '다연장 화약 로켓 화살을 발사하는 신기전 화차 포루 축조술을 확립합니다.'
    },
    tech_logistics: {
      name: '사창 군량 비축법',
      desc: '고상식 사창·군량고를 건립하여 군자금과 5대 전략 물자 저장 상한을 늘립니다.'
    },
    tech_assault_rifle: {
      name: '두정갑·장창 제식화',
      desc: '훈련도감에서 등패와 장창으로 무장한 관군 장창·방패병을 양성합니다.'
    },
    tech_stone_wall: {
      name: '읍성 화강암 축성술',
      desc: '여장과 총안을 갖춘 조선 화강암 석성을 축조해 왜군 조총 사격을 방호합니다.'
    },
    tech_foundry: {
      name: '군기시 화포 주조술',
      desc: '전통 발풀무 용광로를 갖춘 군기시(화포국)를 건립하여 화약 병기 기술을 엽니다.'
    },
    tech_sniper: {
      name: '승자총통 제식 보급',
      desc: '장거리 중갑 관통 화력을 지닌 조선 승자총통 사수를 훈련합니다.'
    },
    tech_oil_platform: {
      name: '염초 화약 정제술',
      desc: '염초청을 설치해 유황·염초지에서 고순도 흑색화약과 맹화유를 정제합니다.'
    },
    tech_flame_tower: {
      name: '맹화유 화통 방어망',
      desc: '청동 쌍화통에서 맹화유 불길을 뿜어내는 맹화유 화통 포루를 건설합니다.'
    },
    tech_pyro_mech: {
      name: '중장갑 신기전·화통대',
      desc: '최정예 중장갑 신기전·화통군을 실전 배치합니다.'
    },
    tech_stone_house: {
      name: '한옥 기와 축조술',
      desc: '초가집을 장대석 기단과 팔작 흑기와 지붕의 한옥 기와집으로 증축합니다.'
    }
  }
};

// Raw steampunk placeholder names from read-only layout.json so we always prefer
// localized Joseon campaign names whenever a test passes an unmerged layout.json object.
const RAW_LAYOUT_PLACEHOLDER_NAMES = new Set([
  '본부', '텐트', '목조 주택', '석조 주택', '식량 채집소', '벌목소', '채석/채굴장',
  '석유 플랫폼', '송전탑', '증기 발전소', '물류 창고', '목공 연구소', '주조 연구소',
  '병영', '목재 방벽', '석재 방벽', '대형 발리스타', '화염 방어탑',
  '정찰 궁수', '돌격 소총수', '중형 저격수', '화염 기갑병',
  '저속 감염자', '고속 감염자', '중갑 감염자', '산성 원거리 감염자',
  '목조 건축학', '대형 장력 병기', '물류 규격화', '자동화 소총',
  '석재 성벽 공학', '고온 주조 공학', '정밀 광학 조준기', '심층 시추 공학',
  '고압 화염 방어망', '중장갑 화염 기갑', '고밀도 석조 주거',
  '주거/식량', '자원/전력', '연구/물류', '군사/방벽', '기술트리',
  '골드', '석유', '주민', '인력', '식량', '전력'
]);

function extractCampaignPack(config, state) {
  return (
    state?.campaign ||
    state?.joseonCampaign ||
    state?.config?.campaign ||
    state?.config?.joseonCampaign ||
    config?.campaign ||
    config?.joseonCampaign ||
    null
  );
}

function pickLocalizedString(candidates, fallback) {
  for (const c of candidates) {
    if (typeof c === 'string' && c.trim().length > 0 && !RAW_LAYOUT_PLACEHOLDER_NAMES.has(c.trim())) {
      return c.trim();
    }
  }
  return fallback;
}

export function getResourceLabel(key, config = null, state = null) {
  const pack = extractCampaignPack(config, state);
  const fallback = JOSEON_CAMPAIGN_DATA.resources[key]?.name || key;
  return pickLocalizedString(
    [
      pack?.resources?.[key]?.name,
      state?.config?.resources?.[key]?.name,
      config?.resources?.[key]?.name
    ],
    fallback
  );
}

export function getTabLabel(tabId, rawLabel = '', config = null, state = null) {
  const pack = extractCampaignPack(config, state);
  const fallback = JOSEON_CAMPAIGN_DATA.tabs[tabId] || rawLabel || tabId;
  return pickLocalizedString(
    [
      pack?.tabs?.[tabId],
      state?.config?.tabs?.[tabId],
      config?.tabs?.[tabId],
      rawLabel
    ],
    fallback
  );
}

export function getBuildingName(id, bDef = null, config = null, state = null) {
  const pack = extractCampaignPack(config, state);
  const fallback = JOSEON_CAMPAIGN_DATA.buildings[id]?.name || bDef?.name || id;
  return pickLocalizedString(
    [
      pack?.buildings?.[id]?.name,
      state?.config?.buildings?.[id]?.name,
      config?.buildings?.[id]?.name,
      bDef?.localizedName,
      bDef?.joseonName,
      bDef?.name
    ],
    fallback
  );
}

export function getBuildingDescription(id, config = null, state = null) {
  const pack = extractCampaignPack(config, state);
  const fallback = JOSEON_CAMPAIGN_DATA.buildings[id]?.desc || '조선 방어군 군사·내정 시설물입니다.';
  return pickLocalizedString(
    [
      pack?.buildings?.[id]?.desc,
      state?.config?.buildings?.[id]?.desc,
      state?.config?.buildings?.[id]?.description,
      config?.buildings?.[id]?.desc,
      config?.buildings?.[id]?.description
    ],
    fallback
  );
}

export function getUnitName(id, uDef = null, config = null, state = null) {
  const pack = extractCampaignPack(config, state);
  const fallback = JOSEON_CAMPAIGN_DATA.units[id]?.name || uDef?.name || id;
  return pickLocalizedString(
    [
      pack?.units?.[id]?.name,
      state?.config?.units?.friendly?.[id]?.name,
      state?.config?.units?.infected?.[id]?.name,
      state?.config?.units?.[id]?.name,
      config?.units?.friendly?.[id]?.name,
      config?.units?.infected?.[id]?.name,
      uDef?.localizedName,
      uDef?.joseonName,
      uDef?.name
    ],
    fallback
  );
}

export function getUnitDescription(id, config = null, state = null) {
  const pack = extractCampaignPack(config, state);
  const fallback = JOSEON_CAMPAIGN_DATA.units[id]?.desc || '임진왜란 전술 병력입니다.';
  return pickLocalizedString(
    [
      pack?.units?.[id]?.desc,
      state?.config?.units?.friendly?.[id]?.desc,
      state?.config?.units?.infected?.[id]?.desc,
      state?.config?.units?.[id]?.desc,
      config?.units?.friendly?.[id]?.desc,
      config?.units?.infected?.[id]?.desc
    ],
    fallback
  );
}

export function getTechName(id, techDef = null, config = null, state = null) {
  const pack = extractCampaignPack(config, state);
  const fallback = JOSEON_CAMPAIGN_DATA.tech_tree[id]?.name || techDef?.name || id;
  const stateTech = Array.isArray(state?.config?.tech_tree)
    ? state.config.tech_tree.find((t) => t.id === id)
    : state?.config?.tech_tree?.[id];
  const cfgTech = Array.isArray(config?.tech_tree)
    ? config.tech_tree.find((t) => t.id === id)
    : config?.tech_tree?.[id];
  return pickLocalizedString(
    [
      pack?.tech_tree?.[id]?.name,
      stateTech?.name,
      cfgTech?.name,
      techDef?.localizedName,
      techDef?.name
    ],
    fallback
  );
}

export function getTechDescription(id, techDef = null, config = null, state = null) {
  const pack = extractCampaignPack(config, state);
  const fallback = JOSEON_CAMPAIGN_DATA.tech_tree[id]?.desc || '조선 군기·축성 병서 연구 항목입니다.';
  const stateTech = Array.isArray(state?.config?.tech_tree)
    ? state.config.tech_tree.find((t) => t.id === id)
    : state?.config?.tech_tree?.[id];
  const cfgTech = Array.isArray(config?.tech_tree)
    ? config.tech_tree.find((t) => t.id === id)
    : config?.tech_tree?.[id];
  return pickLocalizedString(
    [
      pack?.tech_tree?.[id]?.desc,
      stateTech?.desc,
      cfgTech?.desc,
      techDef?.desc
    ],
    fallback
  );
}

/**
 * Normalize whether a technology ID is completed in runtime game state.
 */
export function isTechCompleted(state, techId) {
  if (!techId) return true;
  if (!state) return false;
  const candidates = [
    state.completedTechs,
    state.unlockedTechs,
    state.researchedTechs,
    state.tech?.completed,
    state.tech?.completedTechs,
    state.research?.completed,
    state.researchState?.completed
  ];
  for (const c of candidates) {
    if (!c) continue;
    if (c instanceof Set) {
      if (c.has(techId)) return true;
    } else if (Array.isArray(c)) {
      if (c.includes(techId)) return true;
    } else if (typeof c === 'object') {
      if (c[techId] === true) return true;
    }
  }
  return false;
}

/**
 * Extract active research info: { techId, progressRatio, remainingSec, totalSec } or null.
 */
export function getActiveResearchInfo(state, techConfigMap = null) {
  if (!state) return null;
  const raw =
    state.activeResearch ??
    state.currentResearch ??
    state.tech?.activeResearch ??
    state.tech?.active ??
    state.research?.active ??
    state.researchState?.active ??
    null;

  if (!raw) return null;
  if (typeof raw === 'string') {
    const def = techConfigMap ? techConfigMap.get(raw) : null;
    return {
      techId: raw,
      progressRatio: 0,
      remainingSec: def ? def.research_time_sec : 0,
      totalSec: def ? def.research_time_sec : 1
    };
  }

  const techId = raw.techId ?? raw.id ?? raw.tech_id ?? null;
  if (!techId) return null;

  const def = techConfigMap ? techConfigMap.get(techId) : null;
  const totalSec = Number(
    raw.totalSec ?? raw.duration ?? raw.totalTime ?? raw.research_time_sec ?? def?.research_time_sec ?? 20
  ) || 20;

  let progressRatio = 0;
  if (typeof raw.progressRatio === 'number') {
    progressRatio = raw.progressRatio;
  } else if (typeof raw.progress === 'number') {
    progressRatio = raw.progress <= 1.0001 && raw.remaining !== undefined
      ? raw.progress
      : (raw.progress <= 1.0 ? raw.progress : raw.progress / totalSec);
  } else if (typeof raw.elapsed === 'number') {
    progressRatio = raw.elapsed / totalSec;
  } else if (typeof raw.elapsedSec === 'number') {
    progressRatio = raw.elapsedSec / totalSec;
  } else if (typeof raw.remaining === 'number') {
    progressRatio = 1 - raw.remaining / totalSec;
  } else if (typeof raw.remainingSec === 'number') {
    progressRatio = 1 - raw.remainingSec / totalSec;
  }

  progressRatio = Math.max(0, Math.min(1, progressRatio));
  const remainingSec = Math.max(0, Number(raw.remainingSec ?? raw.remaining ?? (totalSec * (1 - progressRatio))));
  return { techId, progressRatio, remainingSec, totalSec };
}

/**
 * Iterate over building entities regardless of Array / Map / Object container.
 */
export function getBuildingsArray(state) {
  if (!state) return [];
  const src = state.buildings ?? state.entities?.buildings ?? state.world?.buildings ?? null;
  if (!src) return [];
  if (Array.isArray(src)) return src;
  if (src instanceof Map) return Array.from(src.values());
  if (typeof src === 'object') return Object.values(src);
  return [];
}

/**
 * Check if at least one active (completed, non-ruined, alive) building of `buildingType` exists.
 */
export function hasActiveBuilding(state, buildingType) {
  if (!buildingType) return true;
  if (!state) return false;

  if (state.activeBuildingTypes) {
    if (state.activeBuildingTypes instanceof Set && state.activeBuildingTypes.has(buildingType)) return true;
    if (Array.isArray(state.activeBuildingTypes) && state.activeBuildingTypes.includes(buildingType)) return true;
  }
  if (state.buildingCounts && Number(state.buildingCounts[buildingType]) > 0) {
    return true;
  }

  const list = getBuildingsArray(state);
  for (let i = 0; i < list.length; i++) {
    const b = list[i];
    if (!b) continue;
    const bType = b.type ?? b.typeId ?? b.buildingType ?? b.buildingId ?? b.kind ?? b.id;
    if (bType !== buildingType) continue;
    if (typeof b.hp === 'number' && b.hp <= 0) continue;
    const st = String(b.state ?? b.status ?? '').toUpperCase();
    if (
      st === 'INFECTED_RUIN' ||
      st === 'RUIN' ||
      st === 'CONSTRUCTING' ||
      st === 'BUILDING' ||
      st === 'UNDER_CONSTRUCTION' ||
      st === 'DESTROYED' ||
      st === 'DEAD'
    ) {
      continue;
    }
    if (b.isInfected || b.infected || b.ruined || b.isConstructing || b.underConstruction) continue;
    if (b.completed === false) continue;
    return true;
  }
  return false;
}

/**
 * Extract current stockpile amount for `key` (`gold`, `wood`, `stone`, `iron`, `oil`).
 */
export function getResourceAmount(state, key) {
  if (!state) return 0;
  const val =
    state.resources?.[key] ??
    state.stockpile?.[key] ??
    state.economy?.resources?.[key] ??
    state[key];
  if (typeof val === 'number' && Number.isFinite(val)) return Math.floor(val);
  if (val && typeof val.current === 'number') return Math.floor(val.current);
  if (val && typeof val.amount === 'number') return Math.floor(val.amount);
  return 0;
}

/**
 * Extract current available pool metric (`colonists`, `workers`, `food`, `energy`).
 */
export function getPoolValue(state, key) {
  if (!state) return 0;
  const raw =
    state.pool?.[key] ??
    state.pools?.[key] ??
    state.resources?.[key] ??
    state.economy?.pool?.[key] ??
    state.economy?.[key] ??
    state[key];
  if (typeof raw === 'number' && Number.isFinite(raw)) return Math.floor(raw);
  if (raw && typeof raw === 'object') {
    if (typeof raw.available === 'number') return Math.floor(raw.available);
    if (typeof raw.free === 'number') return Math.floor(raw.free);
    if (typeof raw.net === 'number') return Math.floor(raw.net);
    if (typeof raw.current === 'number') return Math.floor(raw.current);
    if (typeof raw.total === 'number' && typeof raw.used === 'number') {
      return Math.floor(raw.total - raw.used);
    }
  }
  return 0;
}

/**
 * Check if player can currently afford a building or unit cost + negative pool upkeep.
 */
export function canAffordItem(state, cost = {}, netEffects = null) {
  if (!state) return true;
  for (const [k, req] of Object.entries(cost || {})) {
    const needed = Number(req) || 0;
    if (needed <= 0) continue;
    const have = k === 'workers' || k === 'food' || k === 'energy' || k === 'colonists'
      ? getPoolValue(state, k)
      : getResourceAmount(state, k);
    if (have < needed) return false;
  }
  if (netEffects) {
    for (const poolKey of ['workers', 'food', 'energy']) {
      const delta = Number(netEffects[poolKey]) || 0;
      if (delta < 0 && getPoolValue(state, poolKey) < Math.abs(delta)) {
        return false;
      }
    }
  }
  return true;
}

/**
 * Custom Multi-Layered Pictorial Joseon SVG Icons for 9 Resources & 4 Tactical Stats
 */
export function getResourceSvgIcon(key) {
  switch (key) {
    case 'gold':
      // 상평통보 엽전 (Sangpyeong Tongbo Brass Coin with Square Hole)
      return `<svg viewBox="0 0 24 24" fill="none">
        <circle cx="12" cy="12" r="9.4" fill="#D99B26" stroke="#FEF08A" stroke-width="1.5"/>
        <circle cx="12" cy="12" r="7.3" stroke="#78350F" stroke-width="1"/>
        <rect x="9.1" y="9.1" width="5.8" height="5.8" rx="0.6" fill="#1C1611" stroke="#FDE68A" stroke-width="1.2"/>
        <path d="M12 3.8v2.4M12 17.8v2.4M3.8 12h2.4M17.8 12h2.4" stroke="#713F12" stroke-width="1.4" stroke-linecap="round"/>
      </svg>`;
    case 'wood':
      // 적송 목재 (Korean Red Pine Timber Logs)
      return `<svg viewBox="0 0 24 24" fill="none">
        <rect x="2.5" y="13" width="16.5" height="5.5" rx="2.7" fill="#7C2D12" stroke="#FDBA74" stroke-width="1.2"/>
        <circle cx="17.8" cy="15.7" r="2.2" fill="#FDE68A" stroke="#9A3412" stroke-width="1"/>
        <rect x="4.8" y="6.5" width="16" height="5.5" rx="2.7" fill="#9A3412" stroke="#FED7AA" stroke-width="1.2"/>
        <circle cx="19.5" cy="9.2" r="2.2" fill="#FEF3C7" stroke="#7C2D12" stroke-width="1"/>
      </svg>`;
    case 'stone':
      // 화강암 석재 (Dressed Joseon Fortress Granite Ashlar Blocks)
      return `<svg viewBox="0 0 24 24" fill="none">
        <rect x="2.5" y="12.5" width="9" height="6.5" rx="1" fill="#94A3B8" stroke="#E2E8F0" stroke-width="1.2"/>
        <rect x="12.5" y="12.5" width="9" height="6.5" rx="1" fill="#64748B" stroke="#CBD5E1" stroke-width="1.2"/>
        <rect x="6.5" y="5.5" width="11" height="6.2" rx="1" fill="#CBD5E1" stroke="#F8FAFC" stroke-width="1.2"/>
        <line x1="8.5" y1="8.5" x2="15.5" y2="8.5" stroke="#64748B" stroke-width="1"/>
      </svg>`;
    case 'iron':
      // 무쇠 철괴 (Joseon Cast-Iron Ingots)
      return `<svg viewBox="0 0 24 24" fill="none">
        <polygon points="3,18 6,11 14,11 17,18" fill="#334155" stroke="#93C5FD" stroke-width="1.3" stroke-linejoin="round"/>
        <polygon points="8,14 11,6.5 18.5,6.5 21,14" fill="#475569" stroke="#E0F2FE" stroke-width="1.3" stroke-linejoin="round"/>
        <line x1="11.8" y1="9.2" x2="17.8" y2="9.2" stroke="#BAE6FD" stroke-width="1.3" stroke-linecap="round"/>
      </svg>`;
    case 'oil':
      // 염초 화약항아리 (Joseon Onggi Gunpowder Jar with Crimson Cloth Seal & Spark)
      return `<svg viewBox="0 0 24 24" fill="none">
        <path d="M8 8.5h8l2.5 4.2c.8 2.8-.6 6.8-3.3 7.8H8.8c-2.7-1-4.1-5-3.3-7.8L8 8.5z" fill="#3B2314" stroke="#EAC784" stroke-width="1.3"/>
        <path d="M7.2 6.2h9.6l-1.2 2.5H8.4L7.2 6.2z" fill="#B91C1C" stroke="#FCA5A5" stroke-width="1.1"/>
        <path d="M12 11.2c1.8 1.8 2.3 3.4 1 4.9-.8.8-2 .8-2.8 0-1.1-1.5-.4-3.1 1.8-4.9z" fill="#F97316" stroke="#FEF08A" stroke-width="0.9"/>
      </svg>`;
    case 'colonists':
      // 갓 쓴 백성 (Joseon Citizen wearing Traditional Black Gat)
      return `<svg viewBox="0 0 24 24" fill="none">
        <ellipse cx="12" cy="7.5" rx="7.8" ry="1.8" fill="#1E1B18" stroke="#EAC784" stroke-width="1.1"/>
        <rect x="8.8" y="3.2" width="6.4" height="4.2" rx="1.2" fill="#27231F" stroke="#C89D54" stroke-width="1.1"/>
        <circle cx="12" cy="11.2" r="2.8" fill="#F3E5AB" stroke="#8C6D3F" stroke-width="1"/>
        <path d="M5.8 20.2c.5-3.3 3-5.4 6.2-5.4s5.7 2.1 6.2 5.4" fill="#D6C7A9" stroke="#F3E5AB" stroke-width="1.2"/>
        <path d="M10 15l2 2.8L14 15" stroke="#8C6D3F" stroke-width="1.1"/>
      </svg>`;
    case 'workers':
      // 장정 (Able-Bodied Joseon Corvée Worker with Headband & Wooden Mallet)
      return `<svg viewBox="0 0 24 24" fill="none">
        <circle cx="10.2" cy="8.5" r="3.2" fill="#F3E5AB" stroke="#8C6D3F" stroke-width="1.1"/>
        <path d="M7 7.6h6.5" stroke="#DC2626" stroke-width="1.6" stroke-linecap="round"/>
        <path d="M4.5 19.8c.5-3.2 2.7-5.3 5.7-5.3s5.2 2.1 5.7 5.3" fill="#92400E" stroke="#FDE68A" stroke-width="1.2"/>
        <rect x="14.5" y="4.5" width="6.2" height="3.8" rx="0.8" transform="rotate(25 14.5 4.5)" fill="#C89D54" stroke="#FEF08A" stroke-width="1.1"/>
        <line x1="16.2" y1="8.5" x2="12.8" y2="17.5" stroke="#EAC784" stroke-width="1.6" stroke-linecap="round"/>
      </svg>`;
    case 'food':
      // 군량 쌀가마 (Joseon Woven Straw Rice Sack & Golden Rice Ear)
      return `<svg viewBox="0 0 24 24" fill="none">
        <rect x="4.5" y="7.5" width="13.5" height="12" rx="2.6" fill="#CA8A04" stroke="#FEF08A" stroke-width="1.3"/>
        <line x1="4.8" y1="11.5" x2="17.7" y2="11.5" stroke="#713F12" stroke-width="1.3"/>
        <line x1="4.8" y1="15.5" x2="17.7" y2="15.5" stroke="#713F12" stroke-width="1.3"/>
        <path d="M18.5 18V5.5c0-1.2 1.2-2.2 2.5-2.5" stroke="#4ADE80" stroke-width="1.5" stroke-linecap="round"/>
        <circle cx="19.8" cy="7.2" r="1.4" fill="#FDE047"/>
        <circle cx="20.5" cy="10.2" r="1.4" fill="#FDE047"/>
      </svg>`;
    case 'energy':
      // 봉화 보급력 (Joseon Stone Beacon Tower & Signal Flame)
      return `<svg viewBox="0 0 24 24" fill="none">
        <polygon points="7,20.5 9,12.5 15,12.5 17,20.5" fill="#64748B" stroke="#CBD5E1" stroke-width="1.2"/>
        <rect x="8.2" y="11" width="7.6" height="2" rx="0.6" fill="#94A3B8"/>
        <path d="M12 2.5c3 2.8 4.2 5.2 2.4 7.6-1.2 1.3-3.6 1.3-4.8 0-1.8-2.4-.6-4.8 2.4-7.6z" fill="#F97316" stroke="#FEF08A" stroke-width="1.2"/>
        <circle cx="12" cy="8.2" r="1.4" fill="#FEF08A"/>
      </svg>`;
    case 'damage':
      // 환도와 화살 (Joseon Curved Hwando Sword)
      return `<svg viewBox="0 0 24 24" fill="none">
        <path d="M18.5 4c.5 3.5-3.2 8.2-9.5 13.5l-2-2C12.3 10.2 16 5.5 18.5 4z" fill="#E2E8F0" stroke="#FCA5A5" stroke-width="1.1"/>
        <path d="M5 19l3.2-3.2M6 14.5l3.5 3.5" stroke="#EAC784" stroke-width="1.7" stroke-linecap="round"/>
      </svg>`;
    case 'armor':
      // 등패·두정갑 (Joseon Round Rattan Shield with Brass Boss)
      return `<svg viewBox="0 0 24 24" fill="none">
        <circle cx="12" cy="12" r="8.2" fill="#78350F" stroke="#EAC784" stroke-width="1.5"/>
        <circle cx="12" cy="12" r="5" stroke="#C89D54" stroke-width="1.1" stroke-dasharray="2 2"/>
        <circle cx="12" cy="12" r="2.2" fill="#FDE047"/>
      </svg>`;
    case 'range':
      // 국궁 과녁 (Joseon Archery Target)
      return `<svg viewBox="0 0 24 24" fill="none">
        <rect x="4.5" y="3.5" width="15" height="17" rx="2" fill="#F3E5AB" stroke="#8C6D3F" stroke-width="1.4"/>
        <circle cx="12" cy="12" r="4.8" stroke="#1E293B" stroke-width="1.3"/>
        <circle cx="12" cy="12" r="2.2" fill="#DC2626"/>
      </svg>`;
    case 'speed':
      // 군령 깃발 (Joseon Tactical Pennant Streaming in Wind)
      return `<svg viewBox="0 0 24 24" fill="none">
        <line x1="6" y1="3.5" x2="6" y2="20.5" stroke="#EAC784" stroke-width="1.8" stroke-linecap="round"/>
        <path d="M6.5 5h12l-3 3.8 3 3.7h-12V5z" fill="#DC2626" stroke="#FDE047" stroke-width="1.2" stroke-linejoin="round"/>
      </svg>`;
    default:
      return `<svg viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="7" fill="#C89D54" stroke="#F3E5AB" stroke-width="1.4"/></svg>`;
  }
}

/**
 * Custom Multi-Layered Pictorial Joseon SVG Artwork for all 18 Buildings, 8 Units & 11 Techs
 */
export function getEntitySvgIcon(id) {
  switch (id) {
    case 'command_center':
      // 조선 궁궐 근정전 (Two-Tier Royal Geunjeongjeon Palace Hall on White Granite Woldae)
      return `<svg viewBox="0 0 36 36" fill="none">
        <rect x="4" y="27" width="28" height="4.5" rx="0.8" fill="#CBD5E1" stroke="#F8FAFC" stroke-width="1.1"/>
        <rect x="14.5" y="27" width="7" height="4.5" fill="#94A3B8" stroke="#E2E8F0" stroke-width="0.9"/>
        <rect x="7.5" y="19.5" width="21" height="7.5" fill="#991B1B" stroke="#FDE68A" stroke-width="1.1"/>
        <line x1="12" y1="19.5" x2="12" y2="27" stroke="#EAC784" stroke-width="1.1"/>
        <line x1="18" y1="19.5" x2="18" y2="27" stroke="#EAC784" stroke-width="1.1"/>
        <line x1="24" y1="19.5" x2="24" y2="27" stroke="#EAC784" stroke-width="1.1"/>
        <path d="M4 19.8c4-1 7-2.6 14-2.6s10 1.6 14 2.6H4z" fill="#1E293B" stroke="#93C5FD" stroke-width="1.2"/>
        <rect x="10.5" y="13.2" width="15" height="4" fill="#15803D" stroke="#FDE68A" stroke-width="0.9"/>
        <path d="M6.5 13.5C11 11.8 14 8 18 6.2 22 8 25 11.8 29.5 13.5h-23z" fill="#0F172A" stroke="#EAC784" stroke-width="1.3"/>
      </svg>`;

    case 'tent':
      // 일반 움집 (Joseon Straw-Thatch Pit Dwelling)
      return `<svg viewBox="0 0 36 36" fill="none">
        <ellipse cx="18" cy="28.5" rx="13.5" ry="2.6" fill="#5C4028"/>
        <path d="M18 6.5L5.5 28h25L18 6.5z" fill="#B47B2B" stroke="#FDE68A" stroke-width="1.5" stroke-linejoin="round"/>
        <path d="M18 7.5L10.5 28M18 7.5L25.5 28M9.5 20.5h17" stroke="#784713" stroke-width="1.1"/>
        <path d="M14.5 28v-7.5a3.5 3.5 0 0 1 7 0V28h-7z" fill="#29180B" stroke="#EAC784" stroke-width="1.1"/>
      </svg>`;

    case 'cottage':
    case 'tech_cottage':
      // 평민 초가집 (Rounded Golden Thatch Roof & Ochre Mud Wall Cottage)
      return `<svg viewBox="0 0 36 36" fill="none">
        <rect x="7.5" y="18" width="21" height="11.5" rx="1" fill="#A16207" stroke="#FDE68A" stroke-width="1.2"/>
        <rect x="12" y="21" width="5.5" height="8.5" fill="#3B210E" stroke="#EAC784" stroke-width="1"/>
        <rect x="20" y="21" width="5" height="5" fill="#FEF3C7" stroke="#78350F" stroke-width="1"/>
        <path d="M4.5 19c2-7.5 7.5-11.5 13.5-11.5S29.5 11.5 31.5 19H4.5z" fill="#D99B26" stroke="#FEF08A" stroke-width="1.4"/>
        <path d="M9 14.5c5-1.4 13-1.4 18 0" stroke="#92400E" stroke-width="1.1" stroke-linecap="round"/>
      </svg>`;

    case 'stone_house':
    case 'tech_stone_house':
      // 한옥 기와집 (Noble Curved Charcoal Giwa Roof, White Walls & Granite Base)
      return `<svg viewBox="0 0 36 36" fill="none">
        <rect x="5.5" y="27.5" width="25" height="3" fill="#94A3B8" stroke="#E2E8F0" stroke-width="1"/>
        <rect x="7.5" y="17" width="21" height="10.5" fill="#F1F5F9" stroke="#8C6D3F" stroke-width="1.2"/>
        <line x1="14" y1="17" x2="14" y2="27.5" stroke="#5C3A21" stroke-width="1.4"/>
        <line x1="22" y1="17" x2="22" y2="27.5" stroke="#5C3A21" stroke-width="1.4"/>
        <rect x="15.5" y="19.5" width="5" height="5.5" fill="#FDE68A" stroke="#78350F" stroke-width="1"/>
        <path d="M3.5 17.5C8.5 15.5 13 8.5 18 7c5 1.5 9.5 8.5 14.5 10.5H3.5z" fill="#1E293B" stroke="#93C5FD" stroke-width="1.4"/>
        <path d="M9.5 10.5h17" stroke="#CBD5E1" stroke-width="1.4" stroke-linecap="round"/>
      </svg>`;

    case 'hunter_cottage':
      // 둔전 농막·어살 (Joseon Military Farm Hut, Golden Rice Sheaf & River Wave)
      return `<svg viewBox="0 0 36 36" fill="none">
        <path d="M4 28.5c3-1.8 6 1.8 9 0s6 1.8 9 0 6 1.8 10 0" stroke="#38BDF8" stroke-width="1.6" stroke-linecap="round"/>
        <polygon points="13,10 4.5,19 21.5,19" fill="#B47B2B" stroke="#FDE68A" stroke-width="1.3"/>
        <rect x="6.5" y="19" width="13" height="7.5" fill="#784713" stroke="#EAC784" stroke-width="1.1"/>
        <path d="M26.5 25.5V11M26.5 15c-2.8-.5-4.2-2.5-4-5 2.5.4 4 2.2 4 5zm0 2.5c2.8-.5 4.2-2.5 4-5-2.5.4-4 2.2-4 5z" stroke="#FDE047" stroke-width="1.7" stroke-linecap="round"/>
      </svg>`;

    case 'sawmill':
      // 거두리톱 제재소 (Korean Red Pine Log & Traditional Joseon Two-Man Frame Saw)
      return `<svg viewBox="0 0 36 36" fill="none">
        <rect x="5" y="20.5" width="24" height="7" rx="3.5" fill="#7C2D12" stroke="#FDBA74" stroke-width="1.3"/>
        <circle cx="27" cy="24" r="3" fill="#FDE68A" stroke="#7C2D12" stroke-width="1.1"/>
        <path d="M8 8v12M25 8v12M8 10.5h17" stroke="#EAC784" stroke-width="1.8" stroke-linecap="round"/>
        <path d="M8.5 16.5l2.5 2 2.5-2 2.5 2 2.5-2 2.5 2 3-2" stroke="#E2E8F0" stroke-width="1.6" stroke-linejoin="round"/>
      </svg>`;

    case 'quarry':
      // 거중기 채석장 (Jeong Yak-yong Style Timber Pulley Crane & Granite Block)
      return `<svg viewBox="0 0 36 36" fill="none">
        <path d="M7 29L11 8h14l4 21" stroke="#C89D54" stroke-width="2" stroke-linecap="round"/>
        <line x1="8.5" y1="11.5" x2="27.5" y2="11.5" stroke="#FDE68A" stroke-width="2.2"/>
        <circle cx="18" cy="11.5" r="2.6" fill="#475569" stroke="#FDE047" stroke-width="1.2"/>
        <line x1="18" y1="14" x2="18" y2="21.5" stroke="#E2E8F0" stroke-width="1.4"/>
        <rect x="12.5" y="21.5" width="11" height="7.5" rx="1" fill="#94A3B8" stroke="#F8FAFC" stroke-width="1.3"/>
      </svg>`;

    case 'oil_platform':
    case 'tech_oil_platform':
      // 염초청 가마솥 (Cast-Iron Saltpeter Cauldron over Brick Hearth Flame)
      return `<svg viewBox="0 0 36 36" fill="none">
        <rect x="7" y="23" width="22" height="7" rx="1" fill="#7C2D12" stroke="#FDBA74" stroke-width="1.2"/>
        <path d="M6 15.5h24c-1.2 6.2-5.5 9.2-12 9.2s-10.8-3-12-9.2z" fill="#1E293B" stroke="#CBD5E1" stroke-width="1.4"/>
        <ellipse cx="18" cy="15.5" rx="11.5" ry="2.4" fill="#334155" stroke="#EAC784" stroke-width="1.2"/>
        <path d="M14 11c0-2.5 2.5-3.5 2-6M21 11.5c0-2.2 2.2-3.2 1.8-5.5" stroke="#FDE68A" stroke-width="1.4" stroke-linecap="round"/>
        <path d="M18 24c2.4 1.8 2.6 3.8 1 5.5-1 .8-2 .8-3 0-1.2-1.7-.6-3.7 2-5.5z" fill="#F97316" stroke="#FEF08A" stroke-width="1"/>
      </svg>`;

    case 'tesla_tower':
      // 봉수대 봉화 (Joseon Stone Beacon Chimney, Signal Fire & Red Banner)
      return `<svg viewBox="0 0 36 36" fill="none">
        <polygon points="9,30 12.5,16 23.5,16 27,30" fill="#64748B" stroke="#E2E8F0" stroke-width="1.4"/>
        <rect x="11.5" y="14" width="13" height="2.6" rx="0.8" fill="#94A3B8" stroke="#F8FAFC" stroke-width="1"/>
        <path d="M15.5 30v-5a2.5 2.5 0 0 1 5 0v5h-5z" fill="#1E293B"/>
        <path d="M18 3.5c3.8 3.4 5 6.4 2.8 9.4-1.4 1.5-4.2 1.5-5.6 0-2.2-3-1-6 2.8-9.4z" fill="#F97316" stroke="#FEF08A" stroke-width="1.3"/>
        <line x1="26" y1="8" x2="26" y2="18" stroke="#EAC784" stroke-width="1.3"/>
        <polygon points="26.5,8.5 32.5,10.5 26.5,12.8" fill="#DC2626"/>
      </svg>`;

    case 'power_plant':
      // 물레방아 군수 보급청 (Joseon Tiled Supply Hall & Wooden Waterwheel)
      return `<svg viewBox="0 0 36 36" fill="none">
        <path d="M4 16L15 9l11 7H4z" fill="#1E293B" stroke="#93C5FD" stroke-width="1.3"/>
        <rect x="6.5" y="16" width="16" height="12" fill="#78350F" stroke="#EAC784" stroke-width="1.2"/>
        <circle cx="24.5" cy="22.5" r="7.2" fill="#3B2314" stroke="#FDE047" stroke-width="1.6"/>
        <line x1="24.5" y1="15.3" x2="24.5" y2="29.7" stroke="#EAC784" stroke-width="1.3"/>
        <line x1="17.3" y1="22.5" x2="31.7" y2="22.5" stroke="#EAC784" stroke-width="1.3"/>
        <line x1="19.5" y1="17.5" x2="29.5" y2="27.5" stroke="#EAC784" stroke-width="1.2"/>
        <line x1="29.5" y1="17.5" x2="19.5" y2="27.5" stroke="#EAC784" stroke-width="1.2"/>
      </svg>`;

    case 'warehouse':
    case 'tech_logistics':
      // 사창 군량고 (Raised-Pillar Giwa Royal Granary with Golden Rice Sacks)
      return `<svg viewBox="0 0 36 36" fill="none">
        <line x1="9" y1="26" x2="9" y2="30.5" stroke="#CBD5E1" stroke-width="2.4"/>
        <line x1="18" y1="26" x2="18" y2="30.5" stroke="#CBD5E1" stroke-width="2.4"/>
        <line x1="27" y1="26" x2="27" y2="30.5" stroke="#CBD5E1" stroke-width="2.4"/>
        <rect x="6.5" y="15" width="23" height="11" fill="#78350F" stroke="#FDE68A" stroke-width="1.3"/>
        <rect x="10" y="18.5" width="7" height="5" rx="1.2" fill="#EAB308"/>
        <rect x="19" y="18.5" width="7" height="5" rx="1.2" fill="#EAB308"/>
        <path d="M3.5 15.5L18 7l14.5 8.5H3.5z" fill="#1E293B" stroke="#EAC784" stroke-width="1.4"/>
      </svg>`;

    case 'wood_workshop':
      // 선공감·장인방 (Joseon Royal Engineering Scroll, Carpenter Square & Wheel)
      return `<svg viewBox="0 0 36 36" fill="none">
        <rect x="6" y="8" width="20" height="15" rx="2" fill="#F3E5AB" stroke="#8C6D3F" stroke-width="1.4"/>
        <line x1="6" y1="11" x2="6" y2="21" stroke="#C89D54" stroke-width="3"/>
        <path d="M10 19V12h9" stroke="#7C2D12" stroke-width="2" stroke-linecap="round"/>
        <circle cx="24.5" cy="23.5" r="6.5" fill="#422006" stroke="#FDE047" stroke-width="1.6"/>
        <circle cx="24.5" cy="23.5" r="2" fill="#FDE047"/>
        <path d="M24.5 17v13M18 23.5h13" stroke="#EAC784" stroke-width="1.2"/>
      </svg>`;

    case 'foundry':
    case 'tech_foundry':
      // 군기시 용광로 (Joseon Weapons Bureau Smelting Furnace & Bronze Cannon Barrel)
      return `<svg viewBox="0 0 36 36" fill="none">
        <path d="M7 13h15l2 16.5H5L7 13z" fill="#7C2D12" stroke="#FDBA74" stroke-width="1.4"/>
        <path d="M11 29.5v-6a3.5 3.5 0 0 1 7 0v6h-7z" fill="#F97316" stroke="#FEF08A" stroke-width="1.1"/>
        <path d="M14.5 5.5c2.5 2.5 2 4.5 0 6.5-1.5-2-2-4 0-6.5z" fill="#FB923C"/>
        <g transform="rotate(-28 24 21)">
          <rect x="17" y="18.5" width="15" height="4.6" rx="1.2" fill="#B45309" stroke="#FEF08A" stroke-width="1.3"/>
          <line x1="21" y1="18.5" x2="21" y2="23.1" stroke="#FEF08A" stroke-width="1.2"/>
          <line x1="26" y1="18.5" x2="26" y2="23.1" stroke="#FEF08A" stroke-width="1.2"/>
        </g>
      </svg>`;

    case 'soldiers_center':
      // 훈련도감 병영 (Joseon Fortified Military Gatehouse & Crimson Command Banner)
      return `<svg viewBox="0 0 36 36" fill="none">
        <rect x="6" y="18.5" width="24" height="11.5" fill="#475569" stroke="#CBD5E1" stroke-width="1.3"/>
        <path d="M14 30v-6.5a4 4 0 0 1 8 0V30h-8z" fill="#1E1B18" stroke="#EAC784" stroke-width="1.2"/>
        <path d="M4 18.5L18 9.5l14 9H4z" fill="#1E293B" stroke="#FDE68A" stroke-width="1.4"/>
        <rect x="14.5" y="14" width="7" height="5.5" rx="0.8" fill="#B91C1C" stroke="#FDE047" stroke-width="1.1"/>
        <path d="M18 15.2v3.2M16.4 16.8h3.2" stroke="#FEF08A" stroke-width="1.2" stroke-linecap="round"/>
      </svg>`;

    case 'wall_wood':
      // 야전 목책·녹각목 (Sharpened Timber Palisade & Abatis Spikes)
      return `<svg viewBox="0 0 36 36" fill="none">
        <polygon points="8.5,7 6,12 6,29 11,29 11,12" fill="#854D0E" stroke="#FDE68A" stroke-width="1.2"/>
        <polygon points="18,5.5 15.5,10.5 15.5,29 20.5,29 20.5,10.5" fill="#A16207" stroke="#FDE68A" stroke-width="1.2"/>
        <polygon points="27.5,7 25,12 25,29 30,29 30,12" fill="#854D0E" stroke="#FDE68A" stroke-width="1.2"/>
        <line x1="4.5" y1="16.5" x2="31.5" y2="16.5" stroke="#EAC784" stroke-width="1.8"/>
        <line x1="4.5" y1="24" x2="31.5" y2="24" stroke="#EAC784" stroke-width="1.8"/>
      </svg>`;

    case 'wall_stone':
    case 'tech_stone_wall':
      // 화강암 석성 여장 (Joseon Granite Fortress Wall with Merlons & Embrasures)
      return `<svg viewBox="0 0 36 36" fill="none">
        <path d="M5 9.5h6v4h3v-4h8v4h3v-4h6V29H5V9.5z" fill="#64748B" stroke="#E2E8F0" stroke-width="1.5"/>
        <line x1="5" y1="18.5" x2="31" y2="18.5" stroke="#334155" stroke-width="1.4"/>
        <line x1="5" y1="23.8" x2="31" y2="23.8" stroke="#334155" stroke-width="1.4"/>
        <rect x="8" y="11" width="1.6" height="2" fill="#0F172A"/>
        <rect x="17.2" y="11" width="1.6" height="2" fill="#0F172A"/>
        <rect x="26.4" y="11" width="1.6" height="2" fill="#0F172A"/>
      </svg>`;

    case 'ballista_tower':
    case 'tech_ballista':
      // 신기전 화차 포루 (Joseon Singijeon Hwacha Multi-Rocket Cart Firing Flame Arrows)
      return `<svg viewBox="0 0 36 36" fill="none">
        <g transform="rotate(-24 17 17)">
          <rect x="8" y="11" width="16" height="9.5" rx="1.2" fill="#78350F" stroke="#FDE68A" stroke-width="1.4"/>
          <line x1="24" y1="13.5" x2="31" y2="13.5" stroke="#F97316" stroke-width="2" stroke-linecap="round"/>
          <line x1="24" y1="17.5" x2="32" y2="17.5" stroke="#FDE047" stroke-width="2" stroke-linecap="round"/>
        </g>
        <circle cx="15" cy="25" r="5.8" fill="#3B210E" stroke="#EAC784" stroke-width="1.6"/>
        <circle cx="15" cy="25" r="1.8" fill="#FDE047"/>
        <line x1="5" y1="27" x2="11" y2="25" stroke="#C89D54" stroke-width="2" stroke-linecap="round"/>
      </svg>`;

    case 'flame_tower':
    case 'tech_flame_tower':
      // 맹화유 화통 포루 (Stone Bastion with Twin Bronze Fire-Barrels & Flame Plume)
      return `<svg viewBox="0 0 36 36" fill="none">
        <polygon points="8,30 10.5,20.5 25.5,20.5 28,30" fill="#475569" stroke="#CBD5E1" stroke-width="1.4"/>
        <rect x="13" y="16.5" width="4" height="5" rx="0.8" fill="#B45309" stroke="#FDE68A" stroke-width="1.1"/>
        <rect x="19" y="16.5" width="4" height="5" rx="0.8" fill="#B45309" stroke="#FDE68A" stroke-width="1.1"/>
        <path d="M18 4.5c5.2 4.4 7 8.4 3.8 12.2-1.8 1.6-5.8 1.6-7.6 0-3.2-3.8-1.4-7.8 3.8-12.2z" fill="#F97316" stroke="#FEF08A" stroke-width="1.3"/>
        <circle cx="18" cy="13" r="2.2" fill="#FEF08A"/>
      </svg>`;

    case 'raise_dondae':
      // 석축 지대 높이기 / 돈대 축조 (Raised Joseon Granite Bastion Platform + Golden Upward Elevation Arrow)
      return `<svg viewBox="0 0 36 36" fill="none">
        <polygon points="4,25 18,19 32,25 18,31" fill="#475569" stroke="#CBD5E1" stroke-width="1.2"/>
        <polygon points="6,18 18,12.5 30,18 18,23.5" fill="#94A3B8" stroke="#FDE68A" stroke-width="1.4"/>
        <polygon points="6,18 18,23.5 18,30.5 6,25" fill="#64748B" stroke="#CBD5E1" stroke-width="1.2"/>
        <polygon points="30,18 18,23.5 18,30.5 30,25" fill="#334155" stroke="#CBD5E1" stroke-width="1.2"/>
        <path d="M18 15V4.5M18 4.5L13.5 9M18 4.5L22.5 9" stroke="#4ADE80" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`;

    case 'build_ramp':
      // 박석 경사로 설치 (Stepped Joseon Granite Stone Staircase Ramp Climbing onto Plateau)
      return `<svg viewBox="0 0 36 36" fill="none">
        <rect x="23" y="10" width="8" height="19" fill="#64748B" stroke="#FDE68A" stroke-width="1.4"/>
        <polygon points="5,29 23,12 23,29" fill="#94A3B8" stroke="#E2E8F0" stroke-width="1.3"/>
        <line x1="9" y1="25.5" x2="14" y2="25.5" stroke="#1E293B" stroke-width="1.5"/>
        <line x1="13" y1="21.5" x2="18.5" y2="21.5" stroke="#1E293B" stroke-width="1.5"/>
        <line x1="17" y1="17.5" x2="22.5" y2="17.5" stroke="#1E293B" stroke-width="1.5"/>
        <path d="M7 19L19 8M19 8H13.5M19 8V13.5" stroke="#FDE047" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>`;

    case 'ranger':
      // 조선 각궁수 (Traditional Korean Recurve Horn Bow Gakgung & Feathered Arrow)
      return `<svg viewBox="0 0 36 36" fill="none">
        <path d="M12 6c-2 2.5 5.5 6.5 5.5 12S10 27.5 12 30" stroke="#D97706" stroke-width="2.4" stroke-linecap="round"/>
        <line x1="11.8" y1="6.5" x2="11.8" y2="29.5" stroke="#E2E8F0" stroke-width="1.1"/>
        <line x1="7" y1="18" x2="30" y2="18" stroke="#FDE68A" stroke-width="2"/>
        <polygon points="31.5,18 25.5,14.5 25.5,21.5" fill="#4ADE80"/>
        <path d="M7 18l-2.5-2.5M7 18l-2.5 2.5" stroke="#F87171" stroke-width="1.5" stroke-linecap="round"/>
      </svg>`;

    case 'soldier':
    case 'tech_assault_rifle':
      // 관군 장창·방패병 (Joseon Rattan Deungpae Shield & Red-Tasseled Long Spear)
      return `<svg viewBox="0 0 36 36" fill="none">
        <line x1="7" y1="29" x2="28.5" y2="7.5" stroke="#EAC784" stroke-width="2.2" stroke-linecap="round"/>
        <polygon points="30.5,5.5 25,8 28,11" fill="#E2E8F0"/>
        <circle cx="25.5" cy="10.5" r="2.2" fill="#DC2626"/>
        <circle cx="15.5" cy="20.5" r="8.2" fill="#78350F" stroke="#FDE68A" stroke-width="1.6"/>
        <circle cx="15.5" cy="20.5" r="4.6" stroke="#C89D54" stroke-width="1.1" stroke-dasharray="2 2"/>
        <circle cx="15.5" cy="20.5" r="2.2" fill="#FDE047"/>
      </svg>`;

    case 'sniper':
    case 'tech_sniper':
      // 승자총통 사수 (Joseon Bronze Seungja Chongtong Hand-Cannon & Muzzle Spark)
      return `<svg viewBox="0 0 36 36" fill="none">
        <g transform="rotate(-22 18 19)">
          <rect x="4.5" y="17.2" width="9" height="3.6" rx="1" fill="#78350F" stroke="#EAC784" stroke-width="1.1"/>
          <rect x="13" y="16.4" width="15" height="5.2" rx="1.2" fill="#B45309" stroke="#FEF08A" stroke-width="1.4"/>
          <line x1="17" y1="16.4" x2="17" y2="21.6" stroke="#FEF08A" stroke-width="1.3"/>
          <line x1="21.5" y1="16.4" x2="21.5" y2="21.6" stroke="#FEF08A" stroke-width="1.3"/>
          <line x1="25.5" y1="16.4" x2="25.5" y2="21.6" stroke="#FEF08A" stroke-width="1.3"/>
        </g>
        <circle cx="30" cy="13.5" r="3.2" fill="#F97316" stroke="#FEF08A" stroke-width="1.1"/>
      </svg>`;

    case 'pyro_mech':
    case 'tech_pyro_mech':
      // 신기전 중갑병 (Crimson-Studded Dujeonggap Brigandine Helm & Portable Fire-Tube)
      return `<svg viewBox="0 0 36 36" fill="none">
        <path d="M10 15a8 8 0 0 1 16 0l2 4H8l2-4z" fill="#7F1D1D" stroke="#FDE047" stroke-width="1.4"/>
        <line x1="18" y1="5" x2="18" y2="8" stroke="#FDE047" stroke-width="2" stroke-linecap="round"/>
        <rect x="9.5" y="19" width="17" height="10.5" rx="2" fill="#991B1B" stroke="#EAC784" stroke-width="1.4"/>
        <circle cx="13.5" cy="23" r="1" fill="#FDE047"/>
        <circle cx="18" cy="23" r="1" fill="#FDE047"/>
        <circle cx="22.5" cy="23" r="1" fill="#FDE047"/>
        <circle cx="26" cy="13" r="4" fill="#F97316" stroke="#FEF08A" stroke-width="1.2"/>
      </svg>`;

    case 'walker':
      // 왜군 야리 아시가루 (Conical Jingasa Helmet & Yari Spear)
      return `<svg viewBox="0 0 36 36" fill="none">
        <polygon points="18,8 5,18 31,18" fill="#3F3F46" stroke="#FCA5A5" stroke-width="1.4"/>
        <circle cx="18" cy="22.5" r="5.5" fill="#7F1D1D" stroke="#FCA5A5" stroke-width="1.2"/>
        <line x1="7" y1="30" x2="29" y2="6" stroke="#F87171" stroke-width="2" stroke-linecap="round"/>
      </svg>`;

    case 'runner':
      // 왜군 가타나 돌격병 (Curved Katana & Sashimono War Flag)
      return `<svg viewBox="0 0 36 36" fill="none">
        <rect x="8" y="7" width="7" height="15" fill="#991B1B" stroke="#FCA5A5" stroke-width="1.2"/>
        <line x1="8" y1="6" x2="8" y2="30" stroke="#CBD5E1" stroke-width="1.6"/>
        <path d="M28 7c-1 7-5.5 14.5-13.5 21" stroke="#F8FAFC" stroke-width="2.4" stroke-linecap="round"/>
        <line x1="13" y1="25" x2="17.5" y2="29" stroke="#FDE047" stroke-width="1.8"/>
      </svg>`;

    case 'spitter':
      // 왜군 텟포 조총병 (Tanegashima Matchlock Musket & Crimson Smoke)
      return `<svg viewBox="0 0 36 36" fill="none">
        <rect x="5" y="17" width="21" height="3.5" rx="1" fill="#7F1D1D" stroke="#FCA5A5" stroke-width="1.2"/>
        <path d="M6 20.5l-2 5.5h5l3-5.5" fill="#52525B"/>
        <circle cx="29.5" cy="18.5" r="3.5" fill="#EF4444" stroke="#FEF08A" stroke-width="1.2"/>
      </svg>`;

    case 'chubby':
      // 오오요로이 중갑 사무라이 (Horned Kabuto Helmet & Crimson Armored Mask)
      return `<svg viewBox="0 0 36 36" fill="none">
        <path d="M7 10c3 5 6 7 11 7s8-2 11-7" stroke="#FDE047" stroke-width="2.2" stroke-linecap="round"/>
        <path d="M9.5 19a8.5 8.5 0 0 1 17 0l3 8h-23l3-8z" fill="#7F1D1D" stroke="#FCA5A5" stroke-width="1.5"/>
        <circle cx="15" cy="21" r="1.6" fill="#FEF08A"/>
        <circle cx="21" cy="21" r="1.6" fill="#FEF08A"/>
      </svg>`;

    default:
      return `<svg viewBox="0 0 36 36" fill="none"><circle cx="18" cy="18" r="10" fill="#5C4424" stroke="#EAC784" stroke-width="1.8"/></svg>`;
  }
}

export class Tooltip {
  constructor(rootEl, config = null) {
    this.rootEl = rootEl;
    this.config = config;
    this.el = document.createElement('div');
    this.el.className = 'hud-tooltip';
    this.el.style.pointerEvents = 'none';
    this.el.style.zIndex = '950';
    this.rootEl.appendChild(this.el);
    this.visible = false;
  }

  setConfig(config) {
    this.config = config;
  }

  /**
   * Show upward-popping tooltip for a building definition.
   */
  showForBuilding(buildingId, bDef, state, anchorRect) {
    if (!bDef) return;
    this._lastStateRef = state;
    const fp = Array.isArray(bDef.footprint) ? `${bDef.footprint[0]}x${bDef.footprint[1]}` : '1x1';
    const buildTime = bDef.build_time_sec ? `${bDef.build_time_sec}초` : '즉시';
    const bName = getBuildingName(buildingId, bDef, this.config, state);
    const costsHtml = this._renderCosts(bDef.cost, state);
    const effectsHtml = this._renderNetEffects(bDef.net_effects, bDef, state);
    const reqHtml = this._renderRequirement(bDef.required_tech, null, state);
    const desc = getBuildingDescription(buildingId, this.config, state);

    this.el.innerHTML = `
      <div class="tt-header">
        <div class="tt-title-wrap">
          <span class="tt-icon">${getEntitySvgIcon(buildingId)}</span>
          <span class="tt-title">${bName}</span>
        </div>
        <div class="tt-meta-tags">
          <span class="tt-chip">${fp}</span>
          <span class="tt-chip">내구 ${bDef.hp}</span>
          <span class="tt-chip">⏱ ${buildTime}</span>
        </div>
      </div>
      ${costsHtml}
      ${effectsHtml}
      <div class="tt-desc-line">${desc}</div>
      ${reqHtml}
    `;
    this._positionUpward(anchorRect);
  }

  /**
   * Show upward-popping tooltip for a trainable Joseon military unit.
   */
  showForUnit(unitId, uDef, state, anchorRect) {
    if (!uDef) return;
    this._lastStateRef = state;
    const trainTime = uDef.train_time_sec ? `${uDef.train_time_sec}초` : '즉시';
    const uName = getUnitName(unitId, uDef, this.config, state);
    const costsHtml = this._renderCosts(uDef.cost, state);
    const hgRange = (Number(uDef.range) || 0) + (this.config?.world_config?.high_ground_range_bonus ?? 2.0);
    const upkeepParts = [];
    if (uDef.tick_upkeep?.gold) upkeepParts.push(`${getResourceLabel('gold', this.config, state)} -${uDef.tick_upkeep.gold}냥`);
    if (uDef.tick_upkeep?.oil) upkeepParts.push(`${getResourceLabel('oil', this.config, state)} -${uDef.tick_upkeep.oil}`);

    const statsHtml = `
      <div class="tt-section">
        <div class="tt-section-label">병종 제원 및 군수 유지비</div>
        <div class="tt-badge-list">
          <span class="tt-effect-pill">⚔ 공격 ${uDef.damage}${uDef.aoe_type === 'cone' ? ' (부채꼴 화공)' : ''}</span>
          <span class="tt-effect-pill">🛡 방호 ${uDef.armor ?? 0}</span>
          <span class="tt-effect-pill">🎯 사거리 ${uDef.range} (고지대 ${hgRange})</span>
          <span class="tt-effect-pill">👟 기동 ${uDef.speed_tiles_per_sec}</span>
          ${upkeepParts.length ? `<span class="tt-effect-pill val-neg">정산 유지: ${upkeepParts.join(', ')}</span>` : ''}
        </div>
      </div>
    `;
    const reqHtml = this._renderRequirement(uDef.required_tech, 'soldiers_center', state);

    this.el.innerHTML = `
      <div class="tt-header">
        <div class="tt-title-wrap">
          <span class="tt-icon">${getEntitySvgIcon(unitId)}</span>
          <span class="tt-title">${uName}</span>
        </div>
        <div class="tt-meta-tags">
          <span class="tt-chip">체력 ${uDef.hp}</span>
          <span class="tt-chip">⏱ ${trainTime}</span>
        </div>
      </div>
      ${costsHtml}
      ${statsHtml}
      <div class="tt-desc-line">${getUnitDescription(unitId, this.config, state)}</div>
      ${reqHtml}
    `;
    this._positionUpward(anchorRect);
  }

  /**
   * Show upward-popping tooltip for a Tech Tree node.
   */
  showForTech(techDef, nodeState, state, anchorRect) {
    if (!techDef) return;
    this._lastStateRef = state;
    const goldHave = getResourceAmount(state, 'gold');
    const affordable = goldHave >= (techDef.cost_gold || 0);
    const tName = getTechName(techDef.id, techDef, this.config, state);
    const tDesc = getTechDescription(techDef.id, techDef, this.config, state);

    const unlockNames = (techDef.unlocks || []).map((uid) => {
      if (this.config?.buildings?.[uid] || JOSEON_CAMPAIGN_DATA.buildings[uid]) {
        return getBuildingName(uid, this.config?.buildings?.[uid], this.config, state);
      }
      if (this.config?.units?.friendly?.[uid] || JOSEON_CAMPAIGN_DATA.units[uid]) {
        return getUnitName(uid, this.config?.units?.friendly?.[uid], this.config, state);
      }
      return uid;
    });

    const prereqNames = (techDef.prerequisites || []).map((pid) => {
      const found = (this.config?.tech_tree || []).find((t) => t.id === pid);
      const ok = isTechCompleted(state, pid);
      return `${ok ? '✓' : '🔒'} ${getTechName(pid, found, this.config, state)}`;
    });

    const bldName = getBuildingName(techDef.building, this.config?.buildings?.[techDef.building], this.config, state);
    const bldOk = hasActiveBuilding(state, techDef.building);

    const stateLabels = {
      completed: '<span class="tt-req-ok">✓ 병서 연구 완료</span>',
      researching: '<span style="color:#FDE047">⚙ 현재 병서 연구 진행 중</span>',
      available: '<span style="color:#38BDF8">▶ 즉시 연구 착수 가능 (클릭)</span>',
      locked: '<span class="tt-req-locked">🔒 선행 병서 또는 연구 관청 필요</span>'
    };

    this.el.innerHTML = `
      <div class="tt-header">
        <div class="tt-title-wrap">
          <span class="tt-icon">${getEntitySvgIcon(techDef.id)}</span>
          <span class="tt-title">${tName}</span>
        </div>
        <div class="tt-meta-tags">
          <span class="tt-chip">⏱ ${techDef.research_time_sec}초</span>
        </div>
      </div>
      <div class="tt-section">
        <div class="tt-section-label">연구 군자금 및 해금 병기·축성</div>
        <div class="tt-badge-list">
          <span class="tt-cost-pill ${affordable || nodeState === 'completed' ? 'cost-affordable' : 'cost-unaffordable'}">
            ${getResourceLabel('gold', this.config, state)} ${techDef.cost_gold}냥
          </span>
          <span class="tt-effect-pill val-pos">해금: ${unlockNames.join(', ') || '없음'}</span>
        </div>
      </div>
      <div class="tt-desc-line" style="margin-bottom:5px;">${tDesc}</div>
      <div class="tt-section">
        <div class="tt-section-label">소관 관청 및 선행 병서</div>
        <div class="tt-desc-line">
          관청: <strong class="${bldOk ? 'val-pos' : 'val-neg'}">${bldOk ? '✓' : '🔒'} ${bldName}</strong><br/>
          선행: ${prereqNames.length ? prereqNames.join(' / ') : '없음 (기본 병서)'}
        </div>
      </div>
      <div class="tt-req-line">${stateLabels[nodeState] || ''}</div>
    `;
    this._positionUpward(anchorRect);
  }

  hide() {
    if (!this.visible) return;
    this.visible = false;
    this.el.classList.remove('visible');
  }

  _renderCosts(costObj, state) {
    if (!costObj) return '';
    const pills = [];
    const order = ['gold', 'wood', 'stone', 'iron', 'oil', 'workers'];
    for (const key of order) {
      const val = Number(costObj[key]) || 0;
      if (val <= 0) continue;
      const have = key === 'workers' ? getPoolValue(state, key) : getResourceAmount(state, key);
      const ok = !state || have >= val;
      const unitSuffix = key === 'gold' ? '냥' : (key === 'workers' ? '명' : '');
      pills.push(
        `<span class="tt-cost-pill ${ok ? 'cost-affordable' : 'cost-unaffordable'}">${getResourceLabel(key, this.config, state)} ${val}${unitSuffix}</span>`
      );
    }
    if (!pills.length) return '';
    return `
      <div class="tt-section">
        <div class="tt-section-label">소요 물자 및 동원 장정</div>
        <div class="tt-badge-list">${pills.join('')}</div>
      </div>
    `;
  }

  _renderNetEffects(net, bDef, state) {
    const pills = [];
    if (net) {
      const map = [
        ['colonists', getResourceLabel('colonists', this.config, state)],
        ['workers', getResourceLabel('workers', this.config, state)],
        ['food', getResourceLabel('food', this.config, state)],
        ['energy', getResourceLabel('energy', this.config, state)],
        ['gold_tick', `정산 ${getResourceLabel('gold', this.config, state)}`]
      ];
      for (const [k, label] of map) {
        const v = Number(net[k]) || 0;
        if (v === 0) continue;
        const sign = v > 0 ? `+${v}` : `${v}`;
        let cls = v > 0 ? 'val-pos' : 'val-neg';
        if ((k === 'workers' || k === 'food' || k === 'energy') && v < 0) {
          const avail = getPoolValue(state || this._lastStateRef, k);
          if ((state || this._lastStateRef) && avail < Math.abs(v)) cls = 'val-neg';
        }
        pills.push(`<span class="tt-effect-pill ${cls}">${label} ${sign}</span>`);
      }
    }
    if (bDef?.combat) {
      const hgRange = (Number(bDef.combat.range) || 0) + (this.config?.world_config?.high_ground_range_bonus ?? 2.0);
      pills.push(`<span class="tt-effect-pill">⚔ 화력 ${bDef.combat.damage}</span>`);
      pills.push(`<span class="tt-effect-pill">🎯 사거리 ${bDef.combat.range} (고지대 ${hgRange})</span>`);
    }
    if (bDef?.energy_radius > 0) {
      pills.push(`<span class="tt-effect-pill" style="color:#38BDF8">🔥 봉화 보급반경 ${bDef.energy_radius}</span>`);
    }
    if (!pills.length) return '';
    return `
      <div class="tt-section">
        <div class="tt-section-label">보급·유지 및 산출 (장정 / 군량 / 보급력 / 군자금)</div>
        <div class="tt-badge-list">${pills.join('')}</div>
      </div>
    `;
  }

  _renderRequirement(reqTechId, reqBuildingId, state) {
    const parts = [];
    if (reqTechId) {
      const techDef = (this.config?.tech_tree || []).find((t) => t.id === reqTechId);
      const tName = getTechName(reqTechId, techDef, this.config, state);
      const ok = isTechCompleted(state, reqTechId);
      parts.push(
        `<span class="${ok ? 'tt-req-ok' : 'tt-req-locked'}">${ok ? '✓' : '🔒'} 선행 병서: ${tName}</span>`
      );
    }
    if (reqBuildingId) {
      const bName = getBuildingName(reqBuildingId, this.config?.buildings?.[reqBuildingId], this.config, state);
      const ok = hasActiveBuilding(state, reqBuildingId);
      parts.push(
        `<span class="${ok ? 'tt-req-ok' : 'tt-req-locked'}">${ok ? '✓' : '🔒'} 필요 시설: ${bName}</span>`
      );
    }
    if (!parts.length) {
      return `<div class="tt-req-line tt-req-ok">✓ 선행 병서 조건 없음 (즉시 축조 가능)</div>`;
    }
    return `<div class="tt-req-line">${parts.join(' &nbsp;|&nbsp; ')}</div>`;
  }

  /**
   * Anchor UPWARD via CSS `bottom` above the anchor element & HUD bar
   * so it NEVER overflows y = 1080 or x = 0..1920.
   */
  _positionUpward(anchorRect) {
    const winW = this.config?.window?.width || 1920;
    const winH = this.config?.window?.height || 1080;
    const hudTop = this.config?.window?.hud_bar?.y || 860;

    this.el.style.top = 'auto';
    this.el.classList.add('visible');
    this.visible = true;

    const rect = anchorRect || { left: 1120, right: 1178, top: hudTop, bottom: hudTop + 58, width: 58 };
    const ttWidth = this.el.offsetWidth || 312;
    const ttHeight = this.el.offsetHeight || 196;

    // Anchor upward above the target (and always at least above the HUD bar when triggered from HUD)
    const minBottomForHud = rect.top >= hudTop - 8 ? (winH - hudTop + 10) : 14;
    let bottomPx = Math.max(minBottomForHud, Math.round(winH - rect.top + 10));

    // Prevent clipping off the top edge (y < 12) when hovering upper Tech Modal nodes
    if (winH - bottomPx - ttHeight < 12) {
      bottomPx = Math.max(14, winH - 12 - ttHeight);
    }

    const centerX = rect.left + (rect.width || (rect.right - rect.left) || 58) * 0.5;
    let leftPx = Math.round(centerX - ttWidth * 0.5);
    leftPx = Math.max(12, Math.min(winW - ttWidth - 12, leftPx));

    this.el.style.left = `${leftPx}px`;
    this.el.style.bottom = `${bottomPx}px`;
  }
}
