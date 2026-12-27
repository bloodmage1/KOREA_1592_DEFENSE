// ============================================================================
// src/ui/hud.js
// Joseon Dynasty Royal Lacquerware, Hammered Brass (두석), Hanji & Dancheong 5-Zone HUD
// - Dynamically binds 100% of coordinates from runtime `layout.json` (±0px drift — V-01, V-06, V-07, V-08).
// - Resolves Korean Imjin War (1592) names/descriptions from `state.config` with
//   built-in fallback to `data/joseon_campaign.json` even when passed raw `layout.json`.
// - STRICT pointer-events: none on #hud-root so 1920x860 3D viewport receives
//   100% of raycasting clicks, drags, and wheel zoom without obstruction!
// ============================================================================

import { Minimap } from './minimap.js';
import {
  Tooltip,
  isTechCompleted,
  getActiveResearchInfo,
  hasActiveBuilding,
  getBuildingsArray,
  getResourceAmount,
  getPoolValue,
  canAffordItem,
  getResourceLabel,
  getTabLabel,
  getBuildingName,
  getBuildingDescription,
  getUnitName,
  getUnitDescription,
  getTechName,
  getResourceSvgIcon,
  getEntitySvgIcon
} from './tooltip.js';
import { TechModal } from './techModal.js';

// Joseon Beacon & War-Drum Alert Emblem (봉수대 봉화·용고 경보 문양)
const JOSEON_WAR_ALERT_SVG = `
<svg viewBox="0 0 28 28" fill="none" xmlns="http://www.w3.org/2000/svg">
  <ellipse cx="14" cy="20.5" rx="8.5" ry="4.5" fill="#7F1D1D" stroke="#FDE047" stroke-width="1.4"/>
  <circle cx="14" cy="20.5" r="2.2" fill="#FDE047"/>
  <path d="M14 2.5c4.2 3.8 5.8 7.5 3.1 11.2-1.5 1.8-4.7 1.8-6.2 0C8.2 10 9.8 6.3 14 2.5z" fill="#F97316" stroke="#FEF08A" stroke-width="1.3"/>
  <path d="M14 6.5c1.8 2 2.4 3.8 1.2 5.6-.6.8-1.8.8-2.4 0-1.2-1.8-.6-3.6 1.2-5.6z" fill="#FEF08A"/>
</svg>
`;

// Traditional Joseon Brass Padlock (두석 자물쇠)
const LOCK_BADGE_SVG = `
<svg viewBox="0 0 16 16" fill="none">
  <rect x="2.5" y="7" width="11" height="6.8" rx="1.2" fill="#991B1B" stroke="#FDE68A" stroke-width="1.1"/>
  <path d="M5 7V5a3 3 0 0 1 6 0v2" stroke="#FDE68A" stroke-width="1.4" stroke-linecap="round"/>
  <line x1="6" y1="10.4" x2="10" y2="10.4" stroke="#FEF08A" stroke-width="1.2" stroke-linecap="round"/>
</svg>
`;

const PAUSE_ICON_SVG = `
<svg viewBox="0 0 36 36" fill="none">
  <circle cx="18" cy="18" r="14.2" stroke="rgba(234,199,132,0.52)" stroke-width="1.4"/>
  <circle cx="18" cy="18" r="11.2" stroke="rgba(200,157,84,0.35)" stroke-width="1" stroke-dasharray="2.5 2"/>
  <rect x="12.2" y="11" width="4.2" height="14" rx="1" fill="#FFF6D6"/>
  <rect x="19.6" y="11" width="4.2" height="14" rx="1" fill="#FFF6D6"/>
</svg>
`;

const PLAY_ICON_SVG = `
<svg viewBox="0 0 36 36" fill="none">
  <circle cx="18" cy="18" r="14.2" stroke="rgba(253,224,71,0.68)" stroke-width="1.5"/>
  <circle cx="18" cy="18" r="11.2" stroke="rgba(253,224,71,0.4)" stroke-width="1" stroke-dasharray="2.5 2"/>
  <polygon points="14.2,10.5 26.5,18 14.2,25.5" fill="#FDE047"/>
</svg>
`;

const CELL_SLOT_BADGES = ['1', '2', '3', '4', '5', '6', 'Z', 'X', 'C', 'V', 'B', 'N'];

const DIRECTION_KO_MAP = {
  NORTH: '북방(N)',
  EAST: '동방(E)',
  SOUTH: '남방(S)',
  WEST: '서방(W)'
};

function ensureStylesheetLoaded() {
  if (typeof document === 'undefined') return;
  if (document.getElementById('steampunk-hud-stylesheet')) return;
  const existing = Array.from(document.querySelectorAll('link[rel="stylesheet"]')).some((lnk) =>
    (lnk.getAttribute('href') || '').includes('styles.css')
  );
  if (existing) return;

  try {
    const link = document.createElement('link');
    link.id = 'steampunk-hud-stylesheet';
    link.rel = 'stylesheet';
    link.href = new URL('./styles.css', import.meta.url).href;
    document.head.appendChild(link);
  } catch (_) {
    const link = document.createElement('link');
    link.id = 'steampunk-hud-stylesheet';
    link.rel = 'stylesheet';
    link.href = './src/ui/styles.css';
    document.head.appendChild(link);
  }
}

function parseHudArgs(arg1, arg2, arg3) {
  let mountEl = null;
  let config = null;
  let callbacks = {};

  const isDomEl = (v) => v && typeof v === 'object' && (v.nodeType === 1 || typeof v.appendChild === 'function');

  if (typeof arg1 === 'string') {
    mountEl = typeof document !== 'undefined' ? document.querySelector(arg1) : null;
    config = arg2 || null;
    callbacks = arg3 || {};
  } else if (isDomEl(arg1)) {
    mountEl = arg1;
    config = arg2 || null;
    callbacks = arg3 || {};
  } else if (arg1 && typeof arg1 === 'object') {
    if (arg1.ui_layout || arg1.window || arg1.buildings) {
      config = arg1;
      callbacks = arg2 || {};
    } else {
      mountEl = arg1.mountEl || arg1.rootEl || arg1.container || null;
      if (typeof mountEl === 'string' && typeof document !== 'undefined') {
        mountEl = document.querySelector(mountEl);
      }
      config = arg1.config || arg1.layout || arg1.layoutConfig || null;
      callbacks = { ...(arg1.callbacks || {}), ...arg1 };
    }
  }

  return { mountEl, config, callbacks };
}

export class HUD {
  static async loadConfig(url = null) {
    const targetUrl = url || new URL('../../layout.json', import.meta.url).href;
    const res = await fetch(targetUrl);
    if (!res.ok) throw new Error(`Failed to load layout.json (${res.status})`);
    return res.json();
  }

  constructor(arg1, arg2, arg3) {
    ensureStylesheetLoaded();

    const { mountEl, config, callbacks } = parseHudArgs(arg1, arg2, arg3);
    this.callbacks = callbacks || {};
    this.config = config || (typeof window !== 'undefined' && window.__LAYOUT_CONFIG__ ? window.__LAYOUT_CONFIG__ : null);
    this._lastState = null;
    this._activeTabId = 'tab_colonists';
    this._selectedBuildType = null;
    this._destroyed = false;

    // Reuse existing #hud-root directly (never nest a duplicate #hud-root)
    this.rootEl = this._resolveRootElement(mountEl);
    this.rootEl.classList.add('hud-root');
    this.rootEl.style.pointerEvents = 'none';

    if (this.config) {
      this._initFromConfig(this.config);
    } else {
      HUD.loadConfig()
        .then((loaded) => {
          if (!this._destroyed && !this.config) {
            this.config = loaded;
            this._initFromConfig(loaded);
            if (this._lastState) this.update(this._lastState);
          }
        })
        .catch(() => { /* caller may call setConfig later */ });
    }
  }

  _resolveRootElement(mountEl) {
    if (mountEl && mountEl.id === 'hud-root') {
      mountEl.innerHTML = '';
      return mountEl;
    }
    const existingHudRoot = typeof document !== 'undefined' ? document.getElementById('hud-root') : null;
    if (existingHudRoot && (!mountEl || mountEl === document.body || mountEl.contains(existingHudRoot))) {
      existingHudRoot.innerHTML = '';
      return existingHudRoot;
    }
    const el = document.createElement('div');
    el.id = 'hud-root';
    el.className = 'hud-root';
    el.style.pointerEvents = 'none';
    const parent = mountEl || (typeof document !== 'undefined' ? document.body : null);
    if (parent) parent.appendChild(el);
    return el;
  }

  setConfig(config) {
    if (!config || this._initialized) return;
    this.config = config;
    this._initFromConfig(config);
    if (this._lastState) this.update(this._lastState);
  }

  _initFromConfig(config) {
    if (this._initialized) return;
    this._initialized = true;

    this._applyThemeVariables(config.ui_theme || {});

    // 1. Bottom HUD Backdrop strictly from config.window.hud_bar (0, 860, 1920x220)
    this._buildHudBackdrop(config);

    // 2. Wave Warning Banner strictly from config.ui_layout.wave_warning_banner (12, 768, 236x84)
    this._buildWaveWarningBanner(config);

    // 3. Upward-popping Joseon Ledger Tooltip (z-index: 950, pointer-events: none)
    this.tooltip = new Tooltip(this.rootEl, config);

    // 4. Zone 1: Minimap Panel (12, 866, 236x204)
    this.minimap = new Minimap(this.rootEl, config, this.callbacks);

    // 5. Zone 2: Clock & Tactical Pause Panel (258, 876, 192x194)
    this._buildClockPausePanel(config);

    // 6. Zone 3: Selection Info Panel (460, 876, 650x194)
    this._buildSelectionInfoPanel(config);

    // 7. Zone 4: Command Grid Panel (1120, 876, 412x194)
    this._buildCommandGridPanel(config);

    // 8. Zone 5: Resource Status Panel (1542, 876, 366x194)
    this._buildResourceStatusPanel(config);

    // 9. Tech Tree Modal (260, 70, 1400x720, z-index: 850)
    this.techModal = new TechModal(this.rootEl, config, this.tooltip, {
      ...this.callbacks,
      onToast: (msg, isErr) => this.showToast(msg, isErr),
      onToggleTechModal: (open) => {
        this._syncTabActiveStates();
        if (typeof this.callbacks.onToggleTechModal === 'function') {
          this.callbacks.onToggleTechModal(open);
        }
      }
    });

    // 10. Toast Container & Game Over Overlay
    this._buildToastContainer();
    this._buildGameOverOverlay();

    // 11. Keyboard shortcuts
    setTimeout(() => {
      if (!this._destroyed) this._bindKeyboardShortcuts();
    }, 0);

    // Initial render
    this._refreshCommandGrid(null, true);
    this._renderColonyOverview(null);
  }

  _applyThemeVariables(theme) {
    const s = this.rootEl.style;
    if (theme.background_panel) s.setProperty('--hud-bg-panel', theme.background_panel);
    if (theme.brass_border) s.setProperty('--hud-brass-border', theme.brass_border);
    if (theme.brass_highlight) s.setProperty('--hud-brass-highlight', theme.brass_highlight);
    if (theme.text_primary) s.setProperty('--hud-text-primary', theme.text_primary);
    if (theme.text_positive) s.setProperty('--hud-text-positive', theme.text_positive);
    if (theme.text_negative) s.setProperty('--hud-text-negative', theme.text_negative);
    if (theme.energy_decal_color) s.setProperty('--hud-energy-color', theme.energy_decal_color);
    if (theme.valid_placement_hex) s.setProperty('--hud-valid-color', theme.valid_placement_hex);
    if (theme.invalid_placement_hex) s.setProperty('--hud-invalid-color', theme.invalid_placement_hex);
  }

  _buildHudBackdrop(config) {
    const bar = config?.window?.hud_bar || { x: 0, y: 860, width: 1920, height: 220 };
    const ui = config?.ui_layout || {};

    this.backdropEl = document.createElement('div');
    this.backdropEl.className = 'hud-bar-backdrop';
    this.backdropEl.style.left = `${bar.x}px`;
    this.backdropEl.style.top = `${bar.y}px`;
    this.backdropEl.style.width = `${bar.width}px`;
    this.backdropEl.style.height = `${bar.height}px`;

    // Joseon brass-bound lacquer pillar dividers strictly between the 5 panels
    const dividers = [
      ((ui.minimap_panel?.x ?? 12) + (ui.minimap_panel?.width ?? 236) + (ui.clock_and_pause_panel?.x ?? 258)) * 0.5,
      ((ui.clock_and_pause_panel?.x ?? 258) + (ui.clock_and_pause_panel?.width ?? 192) + (ui.selection_info_panel?.x ?? 460)) * 0.5,
      ((ui.selection_info_panel?.x ?? 460) + (ui.selection_info_panel?.width ?? 650) + (ui.command_grid_panel?.x ?? 1120)) * 0.5,
      ((ui.command_grid_panel?.x ?? 1120) + (ui.command_grid_panel?.width ?? 412) + (ui.resource_status_panel?.x ?? 1542)) * 0.5
    ];

    for (const dx of dividers) {
      const pillar = document.createElement('div');
      pillar.className = 'hud-zone-pipe';
      pillar.style.left = `${Math.round(dx - 2)}px`;
      this.backdropEl.appendChild(pillar);
    }

    this.rootEl.appendChild(this.backdropEl);
  }

  // --------------------------------------------------------------------------
  // Zone 0: Joseon Beacon & War-Drum Wave Warning Banner (12, 768, 236x84) — V-07
  // --------------------------------------------------------------------------
  _buildWaveWarningBanner(config) {
    const rect = config?.ui_layout?.wave_warning_banner || { x: 12, y: 768, width: 236, height: 84 };
    this.waveBannerEl = document.createElement('div');
    this.waveBannerEl.className = 'wave-warning-banner';
    this.waveBannerEl.style.left = `${rect.x}px`;
    this.waveBannerEl.style.top = `${rect.y}px`;
    this.waveBannerEl.style.width = `${rect.width}px`;
    this.waveBannerEl.style.height = `${rect.height}px`;

    this.waveBannerEl.innerHTML = `
      <div class="wave-skull-emblem">${JOSEON_WAR_ALERT_SVG}</div>
      <div class="wave-warning-copy">
        <div class="wave-hours-headline">
          <span class="wave-beacon-tag">봉수 급보</span>
          <span class="wave-countdown-tag" data-role="wave-rem-tag">-12시간</span>
        </div>
        <div class="wave-hours-bold" data-role="wave-hours-headline">왜군 1차 대군 상륙 임박</div>
        <div class="wave-approach-line" data-role="wave-approach-line">방위: 북방(N) · 방어선 점검!</div>
      </div>
    `;

    this._waveHeadlineEl = this.waveBannerEl.querySelector('[data-role="wave-hours-headline"]');
    this._waveRemTagEl = this.waveBannerEl.querySelector('[data-role="wave-rem-tag"]');
    this._waveApproachEl = this.waveBannerEl.querySelector('[data-role="wave-approach-line"]');
    this._lastWaveBannerKey = '';

    this.waveBannerEl.addEventListener('click', (e) => {
      e.stopPropagation();
      if (!this._currentWarningEdge) return;
      const edgeCoord =
        this._lastState?.config?.terrain_generation?.wave_spawn_edges?.[this._currentWarningEdge] ||
        this.config?.terrain_generation?.wave_spawn_edges?.[this._currentWarningEdge];
      const cb = this.callbacks.onJumpCamera || this.callbacks.onMinimapClick;
      if (edgeCoord && typeof cb === 'function') {
        cb(edgeCoord.x, edgeCoord.z);
      }
    });

    this.rootEl.appendChild(this.waveBannerEl);
  }

  _updateWaveWarningBanner(state) {
    const warning =
      state?.activeWarning ??
      state?.waveState?.activeWarning ??
      state?.waveWarning ??
      state?.waves?.activeWarning ??
      null;

    if (!warning) {
      if (this._lastWaveBannerKey !== 'hidden') {
        this._lastWaveBannerKey = 'hidden';
        this._currentWarningEdge = null;
        this.waveBannerEl.classList.remove('visible');
      }
      return;
    }

    const waveIdx = warning.waveIndex ?? warning.wave_index ?? warning.index ?? warning.wave ?? 1;
    const rawEdges =
      warning.edges ??
      (warning.edge ? [warning.edge] : null) ??
      (warning.direction ? [warning.direction] : ['SOUTH']);
    const edges = Array.isArray(rawEdges) && rawEdges.length
      ? rawEdges.map((d) => String(d).toUpperCase())
      : ['SOUTH'];

    this._currentWarningEdge = edges[0];

    const spawnEdgesCfg =
      state?.config?.terrain_generation?.wave_spawn_edges ||
      this.config?.terrain_generation?.wave_spawn_edges ||
      {};
    const edgeDisplay = edges.length >= 4
      ? '4방위 포위 총공세 (증산 우회 포함)!'
      : `방위: ${edges.map((e) => spawnEdgesCfg[e]?.label || DIRECTION_KO_MAP[e] || e).join(' · ')}`;
    const totalWaves = (state?.config?.waves || this.config?.waves || []).length || 4;
    const remHours = warning.hoursRemaining ?? warning.hoursLeft ?? warning.remainingHours ?? 12;
    const remRounded = Math.max(1, Math.ceil(Number(remHours) || 12));
    const isFinal = Boolean(warning.isFinalWave || warning.is_final_wave || waveIdx >= totalWaves);

    const key = `vis|${waveIdx}|${totalWaves}|${edgeDisplay}|${remRounded}|${isFinal}`;
    if (this._lastWaveBannerKey === key) return;
    this._lastWaveBannerKey = key;

    this._waveHeadlineEl.textContent =
      totalWaves > 4
        ? `왜군 ${waveIdx}/${totalWaves}차 상륙 임박`
        : `왜군 ${waveIdx}차 대군 상륙 임박`;
    this._waveRemTagEl.textContent = `-${remRounded}시간`;
    this._waveApproachEl.textContent = isFinal
      ? `${edgeDisplay} 성곽 결사 사수!`
      : `${edgeDisplay} · 성곽 점검`;

    this.waveBannerEl.classList.add('visible');
  }

  // --------------------------------------------------------------------------
  // Zone 2: Clock & Tactical Pause Panel (258, 876, 192x194)
  // --------------------------------------------------------------------------
  _buildClockPausePanel(config) {
    const c = config?.ui_layout?.clock_and_pause_panel || {
      x: 258,
      y: 876,
      width: 192,
      height: 194,
      day_label_pos: { x: 274, y: 945 },
      hour_label_pos: { x: 396, y: 945 },
      pause_toggle_button: { x: 319, y: 962, width: 70, height: 70, hotkey: 'Space' }
    };

    this.clockPanelEl = document.createElement('div');
    this.clockPanelEl.className = 'hud-panel clock-pause-panel';
    this.clockPanelEl.style.left = `${c.x}px`;
    this.clockPanelEl.style.top = `${c.y}px`;
    this.clockPanelEl.style.width = `${c.width}px`;
    this.clockPanelEl.style.height = `${c.height}px`;

    const btnCfg = c.pause_toggle_button || { x: 319, y: 962, width: 70, height: 70, hotkey: 'Space' };
    const btnLeft = Math.max(4, btnCfg.x - c.x);
    const btnTop = Math.max(4, btnCfg.y - c.y);

    // Position DAY and HOUR plaques inside 192px width with zero overlap on 70x70 pause medallion
    const dayRelX = Math.max(6, Math.min(c.width - 62, (c.day_label_pos?.x ?? 274) - c.x - 8));
    const dayRelY = Math.max(48, Math.min(c.height - 52, (c.day_label_pos?.y ?? 945) - c.y - 18));
    const hourRelX = Math.max(6, Math.min(c.width - 62, (c.hour_label_pos?.x ?? 396) - c.x - 10));
    const hourRelY = Math.max(48, Math.min(c.height - 52, (c.hour_label_pos?.y ?? 945) - c.y - 18));

    this.clockPanelEl.innerHTML = `
      <div class="clock-top-strip">
        <div class="clock-status-row">
          <span class="clock-status-pill" data-role="status-pill">
            <span class="clock-status-dot"></span>
            <span data-role="status-text">군령 진행</span>
          </span>
          <span class="clock-tick-caption" data-role="tick-label">군수 8시</span>
        </div>
        <div class="economy-tick-track" title="8시간 주기 군자금·군수 물자 정산">
          <div class="economy-tick-fill" data-role="tick-fill"></div>
        </div>
      </div>

      <div class="clock-readout-box" style="left:${dayRelX}px; top:${dayRelY}px;">
        <span class="clock-readout-caption">일차</span>
        <span class="clock-readout-value" data-role="day-val">제 1일</span>
      </div>

      <div class="clock-readout-box" style="left:${hourRelX}px; top:${hourRelY}px;">
        <span class="clock-readout-caption">시각</span>
        <span class="clock-readout-value" data-role="hour-val">00:00</span>
      </div>

      <button type="button" tabindex="-1" class="pause-gear-btn" data-role="pause-btn"
        style="left:${btnLeft}px; top:${btnTop}px; width:${btnCfg.width}px; height:${btnCfg.height}px;"
        title="전술 일시정지 및 명령 하달 (${btnCfg.hotkey || 'Space'})">
        ${PAUSE_ICON_SVG}
      </button>

      <div class="clock-bottom-hint">
        <span class="clock-hotkey-chip">${(btnCfg.hotkey || 'SPACE').toUpperCase()}</span>전술 일시정지 · 하령
      </div>
    `;

    this._clockStatusPill = this.clockPanelEl.querySelector('[data-role="status-pill"]');
    this._clockStatusText = this.clockPanelEl.querySelector('[data-role="status-text"]');
    this._clockTickFill = this.clockPanelEl.querySelector('[data-role="tick-fill"]');
    this._clockDayVal = this.clockPanelEl.querySelector('[data-role="day-val"]');
    this._clockHourVal = this.clockPanelEl.querySelector('[data-role="hour-val"]');
    this._pauseBtn = this.clockPanelEl.querySelector('[data-role="pause-btn"]');

    this._pauseBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      this._pauseBtn.blur();
      this._triggerPauseToggle();
    });

    this.rootEl.appendChild(this.clockPanelEl);
  }

  _triggerPauseToggle() {
    const cb =
      this.callbacks.onTogglePause ||
      this.callbacks.onPauseToggle ||
      this.callbacks.togglePause;
    if (typeof cb === 'function') {
      cb();
    }
  }

  _updateClockPausePanel(state) {
    const day = Math.max(1, Math.floor(Number(state?.day ?? state?.time?.day ?? state?.clock?.day ?? 1)));
    const rawHour = Number(state?.hour ?? state?.time?.hour ?? state?.clock?.hour ?? 0) || 0;
    const hourInt = ((Math.floor(rawHour) % 24) + 24) % 24;
    const hourStr = `${String(hourInt).padStart(2, '0')}:00`;
    const paused = Boolean(
      state?.paused ??
      state?.isPaused ??
      state?.clock?.isPaused ??
      state?.clock?.paused ??
      state?.time?.paused ??
      false
    );

    const tickHours = this.config?.world_config?.economy_tick_hours || 8;
    const secPerHour = this.config?.world_config?.seconds_per_ingame_hour || 2.0;
    let tickProg = state?.economyTickProgress ?? state?.time?.tickProgress ?? state?.economy?.tickProgress;
    if (typeof tickProg !== 'number' || !Number.isFinite(tickProg)) {
      if (typeof state?.clock?._econAccumulator === 'number') {
        tickProg = state.clock._econAccumulator / (tickHours * secPerHour);
      } else {
        tickProg = (rawHour % tickHours) / tickHours;
      }
    }
    tickProg = Math.max(0, Math.min(1, tickProg));
    const tickPct = `${Math.round(tickProg * 100)}%`;

    const dayStr = `제 ${day}일`;
    if (this._lastDayStr !== dayStr) {
      this._lastDayStr = dayStr;
      this._clockDayVal.textContent = dayStr;
    }
    if (this._lastHourStr !== hourStr) {
      this._lastHourStr = hourStr;
      this._clockHourVal.textContent = hourStr;
    }
    if (this._lastTickPct !== tickPct) {
      this._lastTickPct = tickPct;
      this._clockTickFill.style.width = tickPct;
    }
    if (this._lastPausedState !== paused) {
      this._lastPausedState = paused;
      this._clockStatusPill.classList.toggle('is-paused', paused);
      this._pauseBtn.classList.toggle('is-paused', paused);
      this._clockStatusText.textContent = paused ? '군령 정지' : '군령 진행';
      this._pauseBtn.innerHTML = paused ? PLAY_ICON_SVG : PAUSE_ICON_SVG;
    }
  }

  // --------------------------------------------------------------------------
  // Zone 3: Selection Info Panel (460, 876, 650x194)
  // --------------------------------------------------------------------------
  _buildSelectionInfoPanel(config) {
    const s = config?.ui_layout?.selection_info_panel || {
      x: 460,
      y: 876,
      width: 650,
      height: 194,
      portrait_rect: { x: 476, y: 896, width: 110, height: 110 },
      title_pos: { x: 602, y: 904 },
      hp_bar_rect: { x: 602, y: 928, width: 220, height: 18 },
      description_rect: { x: 602, y: 954, width: 240, height: 96 },
      stats_badges_rect: { x: 854, y: 904, width: 240, height: 146 }
    };

    this.selectionPanelEl = document.createElement('div');
    this.selectionPanelEl.className = 'hud-panel selection-info-panel';
    this.selectionPanelEl.style.left = `${s.x}px`;
    this.selectionPanelEl.style.top = `${s.y}px`;
    this.selectionPanelEl.style.width = `${s.width}px`;
    this.selectionPanelEl.style.height = `${s.height}px`;

    const pRect = s.portrait_rect || { x: 476, y: 896, width: 110, height: 110 };
    const tPos = s.title_pos || { x: 602, y: 904 };
    const hpRect = s.hp_bar_rect || { x: 602, y: 928, width: 220, height: 18 };
    const dRect = s.description_rect || { x: 602, y: 954, width: 240, height: 96 };
    const stRect = s.stats_badges_rect || { x: 854, y: 904, width: 240, height: 146 };

    const pLeft = pRect.x - s.x;
    const pTop = pRect.y - s.y;
    const tLeft = tPos.x - s.x;
    const tTop = Math.max(16, tPos.y - s.y - 2);
    const hpLeft = hpRect.x - s.x;
    const hpTop = hpRect.y - s.y;
    const dLeft = dRect.x - s.x;
    const dTop = dRect.y - s.y;
    const stLeft = stRect.x - s.x;
    const stTop = stRect.y - s.y;

    this.selectionPanelEl.innerHTML = `
      <div class="selection-portrait-box" data-role="sel-portrait"
        style="left:${pLeft}px; top:${pTop}px; width:${pRect.width}px; height:${pRect.height}px;">
      </div>
      <div class="selection-portrait-tag" data-role="sel-portrait-tag"
        style="left:${pLeft}px; width:${pRect.width}px; top:${pTop + pRect.height + 6}px;">
        방어군 총지휘 본영
      </div>

      <div class="selection-title-row" style="left:${tLeft}px; top:${tTop}px; width:${dRect.width}px;">
        <span class="selection-title-text" data-role="sel-title">조선 궁궐 정전</span>
        <span class="selection-state-badge" data-role="sel-badge">보급 정상</span>
      </div>

      <div class="selection-hp-bar"
        style="left:${hpLeft}px; top:${hpTop}px; width:${hpRect.width}px; height:${hpRect.height}px;">
        <div class="selection-hp-fill" data-role="sel-hp-fill"></div>
        <div class="selection-hp-label" data-role="sel-hp-label">5000 / 5000</div>
      </div>

      <div class="selection-desc-area" data-role="sel-desc-area"
        style="left:${dLeft}px; top:${dTop}px; width:${dRect.width}px; height:${dRect.height}px;">
      </div>

      <div class="selection-stats-grid" data-role="sel-stats-grid"
        style="left:${stLeft}px; top:${stTop}px; width:${stRect.width}px; height:${stRect.height}px;">
      </div>
    `;

    this._selPortrait = this.selectionPanelEl.querySelector('[data-role="sel-portrait"]');
    this._selPortraitTag = this.selectionPanelEl.querySelector('[data-role="sel-portrait-tag"]');
    this._selTitle = this.selectionPanelEl.querySelector('[data-role="sel-title"]');
    this._selBadge = this.selectionPanelEl.querySelector('[data-role="sel-badge"]');
    this._selHpFill = this.selectionPanelEl.querySelector('[data-role="sel-hp-fill"]');
    this._selHpLabel = this.selectionPanelEl.querySelector('[data-role="sel-hp-label"]');
    this._selDescArea = this.selectionPanelEl.querySelector('[data-role="sel-desc-area"]');
    this._selStatsGrid = this.selectionPanelEl.querySelector('[data-role="sel-stats-grid"]');

    this._selDescArea.addEventListener('click', (e) => {
      const btn = e.target.closest('button[data-action]');
      if (!btn) return;
      e.stopPropagation();
      const action = btn.dataset.action;
      const entityId = btn.dataset.entityId;
      if (action === 'upgrade') {
        const cb = this.callbacks.onUpgradeBuilding || this.callbacks.onUpgrade;
        if (typeof cb === 'function') {
          const ok = cb(this._activeSelectedEntity?.id ?? entityId, this._activeSelectedEntity);
          if (ok === false) this.showToast('증축 병서 연구 또는 소요 물자가 부족합니다.', true);
          else this.showToast('시설 증축을 명하였습니다.', false);
        }
      } else if (action === 'demolish') {
        const cb =
          this.callbacks.onDemolishBuilding ||
          this.callbacks.onDemolish ||
          this.callbacks.onSellBuilding;
        if (typeof cb === 'function') {
          cb(this._activeSelectedEntity?.id ?? entityId, this._activeSelectedEntity);
          this.showToast('시설 철거 명령이 하달되었습니다.', false);
        }
      } else if (action === 'cancel-queue') {
        const idx = Number(btn.dataset.queueIndex) || 0;
        const cb = this.callbacks.onCancelQueue || this.callbacks.onCancelTrain;
        if (typeof cb === 'function') {
          cb(this._activeSelectedEntity?.id ?? entityId, idx);
        }
      }
    });

    this._statCards = [];
    for (let i = 0; i < 4; i++) {
      const card = document.createElement('div');
      card.className = 'stat-medallion-card';
      card.innerHTML = `
        <div class="stat-medallion-icon" data-role="icon"></div>
        <div class="stat-medallion-meta">
          <div class="stat-medallion-label" data-role="label">-</div>
          <div class="stat-medallion-value" data-role="value">0</div>
        </div>
      `;
      this._selStatsGrid.appendChild(card);
      this._statCards.push({
        iconEl: card.querySelector('[data-role="icon"]'),
        labelEl: card.querySelector('[data-role="label"]'),
        valueEl: card.querySelector('[data-role="value"]'),
        lastIconKey: ''
      });
    }

    this.rootEl.appendChild(this.selectionPanelEl);
  }

  _normalizeSelection(state) {
    if (!state) return { kind: 'none', entities: [] };

    if (state.selectedBuilding) {
      return { kind: 'building', entity: state.selectedBuilding };
    }
    if (state.selectedBuildingId !== null && state.selectedBuildingId !== undefined) {
      const foundBld = typeof state.findBuildingById === 'function'
        ? state.findBuildingById(state.selectedBuildingId)
        : getBuildingsArray(state).find((b) => b && b.id === state.selectedBuildingId);
      if (foundBld && !foundBld._removed) {
        return { kind: 'building', entity: foundBld };
      }
    }
    if (Array.isArray(state.selectedUnits) && state.selectedUnits.length > 0) {
      return state.selectedUnits.length === 1
        ? { kind: 'unit', entity: state.selectedUnits[0] }
        : { kind: 'multi_units', entities: state.selectedUnits };
    }
    if (state.selectedUnitIds && (state.selectedUnitIds.size > 0 || state.selectedUnitIds.length > 0)) {
      const idSet = state.selectedUnitIds instanceof Set
        ? state.selectedUnitIds
        : new Set(state.selectedUnitIds);
      const picked = [];
      for (const u of state.friendlyUnits || []) {
        if (u && u.hp > 0 && idSet.has(u.id)) picked.push(u);
      }
      if (picked.length === 0) {
        for (const u of state.infectedUnits || []) {
          if (u && u.hp > 0 && idSet.has(u.id)) picked.push(u);
        }
      }
      if (picked.length === 1) return { kind: 'unit', entity: picked[0] };
      if (picked.length > 1) return { kind: 'multi_units', entities: picked };
    }

    const raw = state.selection ?? state.selectedEntities ?? state.selectedEntity ?? null;
    if (!raw) return { kind: 'none', entities: [] };

    if (Array.isArray(raw)) {
      const alive = raw.filter(Boolean);
      if (alive.length === 0) return { kind: 'none', entities: [] };
      if (alive.length === 1) return this._classifySingleEntity(alive[0]);
      return { kind: 'multi_units', entities: alive };
    }

    if (raw.type === 'building' && raw.entity) {
      return { kind: 'building', entity: raw.entity };
    }
    if ((raw.type === 'unit' || raw.type === 'units') && Array.isArray(raw.entities || raw.units)) {
      const list = (raw.entities || raw.units).filter(Boolean);
      if (list.length === 0) return { kind: 'none', entities: [] };
      if (list.length === 1) return { kind: 'unit', entity: list[0] };
      return { kind: 'multi_units', entities: list };
    }
    if (raw.entity) {
      return this._classifySingleEntity(raw.entity);
    }
    if (Array.isArray(raw.units) && raw.units.length > 0) {
      return raw.units.length === 1
        ? { kind: 'unit', entity: raw.units[0] }
        : { kind: 'multi_units', entities: raw.units };
    }
    if (raw.building) {
      return { kind: 'building', entity: raw.building };
    }

    return this._classifySingleEntity(raw);
  }

  _classifySingleEntity(ent) {
    if (!ent || typeof ent !== 'object') return { kind: 'none', entities: [] };
    const typeId = ent.type ?? ent.typeId ?? ent.buildingType ?? ent.unitType ?? ent.unitId ?? ent.kind ?? ent.id;
    if (this.config?.buildings?.[typeId] || ent.isBuilding || ent.footprint) {
      return { kind: 'building', entity: ent };
    }
    if (
      this.config?.units?.friendly?.[typeId] ||
      this.config?.units?.infected?.[typeId] ||
      ent.isUnit ||
      ent.speed_tiles_per_sec !== undefined
    ) {
      return { kind: 'unit', entity: ent };
    }
    return { kind: 'none', entities: [] };
  }

  _updateSelectionInfoPanel(state) {
    const sel = this._normalizeSelection(state);

    if (sel.kind === 'building') {
      this._activeSelectedEntity = sel.entity;
      this._renderBuildingSelection(sel.entity, state);
    } else if (sel.kind === 'unit') {
      this._activeSelectedEntity = sel.entity;
      this._renderSingleUnitSelection(sel.entity, state);
    } else if (sel.kind === 'multi_units') {
      this._activeSelectedEntity = null;
      this._renderMultiUnitSelection(sel.entities, state);
    } else {
      this._activeSelectedEntity = null;
      this._renderColonyOverview(state);
    }
  }

  _setHpBar(curHp, maxHp, prefix = '내구') {
    const max = Math.max(1, Math.round(Number(maxHp) || 1));
    const cur = Math.max(0, Math.min(max, Math.round(Number(curHp ?? max))));
    const ratio = cur / max;
    this._selHpFill.style.width = `${Math.round(ratio * 100)}%`;
    this._selHpFill.className = `selection-hp-fill${ratio <= 0.3 ? ' hp-low' : (ratio <= 0.65 ? ' hp-mid' : '')}`;
    this._selHpLabel.textContent = `${prefix} ${cur} / ${max}`;
  }

  _setStatMedallions(items) {
    for (let i = 0; i < 4; i++) {
      const slot = this._statCards[i];
      const item = items[i] || { icon: 'gold', label: '-', value: '0', cls: 'val-neutral' };
      if (slot.lastIconKey !== item.icon) {
        slot.lastIconKey = item.icon;
        slot.iconEl.innerHTML = getResourceSvgIcon(item.icon);
      }
      slot.labelEl.textContent = item.label;
      slot.valueEl.textContent = item.value;
      slot.valueEl.className = `stat-medallion-value ${item.cls || 'val-neutral'}`;
    }
  }

  _renderBuildingSelection(b, state) {
    const bType = b.type ?? b.typeId ?? b.buildingType ?? b.kind ?? b.id;
    const bDef = this.config?.buildings?.[bType] || {};
    const name = getBuildingName(bType, bDef, this.config, state);
    const maxHp = b.maxHp ?? bDef.hp ?? 100;
    const curHp = b.hp ?? maxHp;
    const fp = bDef.footprint ? `${bDef.footprint[0]}x${bDef.footprint[1]}` : '2x2';
    const isHighGround = (Number(b.y ?? b.elevation ?? 0) >= 2.0) || b.isHighGround;

    const portraitKey = `bld|${bType}`;
    if (this._lastPortraitKey !== portraitKey) {
      this._lastPortraitKey = portraitKey;
      this._selPortrait.innerHTML = getEntitySvgIcon(bType);
    }
    this._selPortraitTag.textContent = isHighGround ? `[${fp}] ⛰ 고지대 +2` : `규격 [${fp}] · 시야 ${bDef.vision_range ?? 6}`;
    this._selTitle.textContent = name;

    const stUpper = String(b.state ?? b.status ?? '').toUpperCase();
    const isRuin = stUpper === 'INFECTED_RUIN' || b.isInfected || b.infected;
    const isConstructing =
      stUpper === 'UNDER_CONSTRUCTION' ||
      stUpper === 'CONSTRUCTING' ||
      stUpper === 'BUILDING' ||
      b.isConstructing ||
      b.underConstruction;

    if (isRuin) {
      this._selBadge.textContent = '🔥 왜군 방화 폐허';
      this._selBadge.className = 'selection-state-badge badge-danger';
    } else if (isConstructing) {
      const rawProg = Number(b.buildProgress ?? b.progress ?? 0);
      const ratio = b.buildTime > 0 ? rawProg / b.buildTime : rawProg;
      const prog = Math.round(Math.min(1, Math.max(0, ratio)) * 100);
      this._selBadge.textContent = `🔨 축조 중 ${prog}%`;
      this._selBadge.className = 'selection-state-badge badge-info';
    } else if (b.isPowered === false) {
      this._selBadge.textContent = '⚠ 보급 단절 (-50%)';
      this._selBadge.className = 'selection-state-badge badge-warn';
    } else {
      this._selBadge.textContent = '🔥 보급망 정상';
      this._selBadge.className = 'selection-state-badge';
    }

    this._setHpBar(curHp, maxHp, '내구');

    const queue = b.productionQueue ?? b.trainQueue ?? b.queue ?? [];
    const upgradeTargetId = !isRuin && !isConstructing ? bDef.upgrades_to : null;
    const upgradeDef = upgradeTargetId ? this.config?.buildings?.[upgradeTargetId] : null;
    const upgradeName = upgradeTargetId ? getBuildingName(upgradeTargetId, upgradeDef, this.config, state) : '';
    const upgradeUnlocked = upgradeDef ? isTechCompleted(state, upgradeDef.required_tech) : false;
    const upgradeAffordable = upgradeDef ? canAffordItem(state, upgradeDef.cost, null) : false;
    const canDemolish = bType !== 'command_center' && !isRuin;

    const queueSig = Array.isArray(queue)
      ? queue.map((q) => `${typeof q === 'string' ? q : (q.unitId || q.type)}:${Math.round((q.progress || 0) * 20)}`).join(',')
      : '';
    const descText = getBuildingDescription(bType, this.config, state);
    const descKey = `bldDesc|${bType}|${b.id ?? ''}|${isRuin}|${isConstructing}|${upgradeUnlocked}|${upgradeAffordable}|${queueSig}|${descText}`;

    if (this._lastDescKey !== descKey) {
      this._lastDescKey = descKey;
      let queueHtml = '';
      if (Array.isArray(queue) && (bType === 'soldiers_center' || queue.length > 0)) {
        const maxSlots = bDef.max_queue || 5;
        const slots = [];
        for (let i = 0; i < maxSlots; i++) {
          const item = queue[i];
          if (item) {
            const uId = typeof item === 'string' ? item : (item.unitId ?? item.type ?? item.id);
            const rawQProg = typeof item === 'object' ? Number(item.progress ?? 0) : 0;
            const qRatio = typeof item === 'object' && item.duration > 0 ? rawQProg / item.duration : rawQProg;
            const prog = Math.round(Math.min(1, Math.max(0, qRatio)) * 100);
            slots.push(`
              <button type="button" class="selection-queue-slot ${i === 0 ? 'active-slot' : ''}"
                data-action="cancel-queue" data-queue-index="${i}" data-entity-id="${b.id ?? ''}"
                title="훈련 대기열 ${i + 1} (눌러서 취소)">
                ${getEntitySvgIcon(uId)}
                ${i === 0 ? `<span class="selection-queue-progress" style="width:${prog}%"></span>` : ''}
              </button>
            `);
          } else {
            slots.push(`<div class="selection-queue-slot"></div>`);
          }
        }
        queueHtml = `<div class="selection-queue-row">${slots.join('')}</div>`;
      }

      const actions = [];
      if (upgradeDef) {
        const disabledAttr = !upgradeUnlocked ? 'disabled' : '';
        const upLabel = upgradeUnlocked
          ? `▲ ${upgradeName} (${upgradeDef.cost?.gold ?? 0}냥)`
          : `🔒 ${upgradeName}`;
        actions.push(
          `<button type="button" class="steampunk-action-btn btn-upgrade" data-action="upgrade" data-entity-id="${b.id ?? ''}" ${disabledAttr}>${upLabel}</button>`
        );
      }
      if (canDemolish) {
        actions.push(
          `<button type="button" class="steampunk-action-btn btn-demolish" data-action="demolish" data-entity-id="${b.id ?? ''}">✕ 철거</button>`
        );
      }

      const clampClass = (queueHtml && actions.length)
        ? 'clamp-1'
        : ((queueHtml || actions.length) ? 'clamp-2' : 'clamp-3');

      this._selDescArea.innerHTML = `
        <div class="selection-desc-text ${clampClass}">${descText}</div>
        ${queueHtml}
        ${actions.length ? `<div class="selection-actions-row">${actions.join('')}</div>` : ''}
      `;
    }

    if (bDef.combat) {
      const bonus = isHighGround ? (this.config?.world_config?.high_ground_range_bonus ?? 2.0) : 0;
      const effRange = (Number(bDef.combat.range) || 0) + bonus;
      this._setStatMedallions([
        { icon: 'damage', label: '화력 (공격력)', value: `${bDef.combat.damage}`, cls: 'val-pos' },
        { icon: 'range', label: '유효 사거리', value: `${effRange}${bonus ? ' (+2)' : ''}`, cls: 'val-pos' },
        { icon: 'energy', label: '보급력 유지', value: `${bDef.net_effects?.energy ?? 0}`, cls: (bDef.net_effects?.energy ?? 0) < 0 ? 'val-neg' : 'val-neutral' },
        { icon: 'gold', label: '정산 군자금', value: `${bDef.net_effects?.gold_tick ?? 0}냥`, cls: (bDef.net_effects?.gold_tick ?? 0) < 0 ? 'val-neg' : 'val-pos' }
      ]);
    } else {
      const net = bDef.net_effects || {};
      const fmtSigned = (n) => (n > 0 ? `+${n}` : `${n || 0}`);
      const clsSigned = (n) => (n > 0 ? 'val-pos' : (n < 0 ? 'val-neg' : 'val-neutral'));
      this._setStatMedallions([
        { icon: 'workers', label: getResourceLabel('workers', this.config, state), value: fmtSigned(net.workers || 0), cls: clsSigned(net.workers || 0) },
        { icon: 'food', label: getResourceLabel('food', this.config, state), value: fmtSigned(net.food || 0), cls: clsSigned(net.food || 0) },
        { icon: 'energy', label: getResourceLabel('energy', this.config, state), value: fmtSigned(net.energy || 0), cls: clsSigned(net.energy || 0) },
        { icon: 'gold', label: '정산 군자금(8시)', value: `${fmtSigned(net.gold_tick || 0)}냥`, cls: clsSigned(net.gold_tick || 0) }
      ]);
    }
  }

  _renderSingleUnitSelection(u, state) {
    const uType = u.type ?? u.unitId ?? u.unitType ?? u.kind ?? u.id;
    const uDef =
      this.config?.units?.friendly?.[uType] ||
      this.config?.units?.infected?.[uType] ||
      {};
    const isEnemy = Boolean(this.config?.units?.infected?.[uType] || u.isInfected || u.team === 'infected');
    const name = getUnitName(uType, uDef, this.config, state);
    const maxHp = u.maxHp ?? uDef.hp ?? 100;
    const curHp = u.hp ?? maxHp;
    const isHighGround = (Number(u.y ?? u.elevation ?? 0) >= 2.0) || u.isHighGround;
    const hgBonus = !isEnemy && isHighGround ? (this.config?.world_config?.high_ground_range_bonus ?? 2.0) : 0;

    const portraitKey = `unit|${uType}`;
    if (this._lastPortraitKey !== portraitKey) {
      this._lastPortraitKey = portraitKey;
      this._selPortrait.innerHTML = getEntitySvgIcon(uType);
    }
    this._selPortraitTag.textContent = isHighGround ? '⛰ 고지대 사거리 +2' : (isEnemy ? '⚔ 왜군 침략군' : '조선 방어 정예병');
    this._selTitle.textContent = name;
    this._selBadge.textContent = isEnemy ? '왜군 적병' : (isHighGround ? '고지대 엄폐' : '항전 대기');
    this._selBadge.className = `selection-state-badge ${isEnemy ? 'badge-danger' : (isHighGround ? 'badge-info' : '')}`;

    this._setHpBar(curHp, maxHp, '체력');

    const descText = getUnitDescription(uType, this.config, state);
    const descKey = `unitDesc|${uType}|${isHighGround}|${descText}`;
    if (this._lastDescKey !== descKey) {
      this._lastDescKey = descKey;
      const noise = uDef.noise_per_shot ?? 0;
      this._selDescArea.innerHTML = `
        <div class="selection-desc-text clamp-2">${descText}</div>
        <div class="selection-desc-text" style="color:var(--hud-brass-bright);font-weight:700;">
          공격 간격 ${uDef.cooldown_sec ?? 1.0}초 · 발포 성음 ${noise}
        </div>
      `;
    }

    const baseRange = Number(uDef.range ?? u.range ?? 1);
    this._setStatMedallions([
      { icon: 'damage', label: '공격력', value: `${u.damage ?? uDef.damage ?? 0}`, cls: 'val-pos' },
      { icon: 'armor', label: '방호력 (갑주)', value: `${u.armor ?? uDef.armor ?? 0}`, cls: 'val-neutral' },
      { icon: 'range', label: '유효 사거리', value: `${baseRange + hgBonus}${hgBonus ? ' (+2)' : ''}`, cls: hgBonus ? 'val-pos' : 'val-neutral' },
      { icon: 'speed', label: '기동력', value: `${uDef.speed_tiles_per_sec ?? u.speed ?? 0}`, cls: 'val-neutral' }
    ]);
  }

  _renderMultiUnitSelection(units) {
    const count = units.length;
    const lead = units[0];
    const leadType = lead.type ?? lead.unitId ?? lead.unitType ?? 'ranger';

    const portraitKey = `multi|${leadType}|${count}`;
    if (this._lastPortraitKey !== portraitKey) {
      this._lastPortraitKey = portraitKey;
      this._selPortrait.innerHTML = `
        ${getEntitySvgIcon(leadType)}
        <span class="selection-portrait-count">x${count}</span>
      `;
    }
    this._selPortraitTag.textContent = `선택 병력 ${count}기`;
    this._selTitle.textContent = `조선 방어군 편대 (${count}기)`;
    this._selBadge.textContent = '다중 진영 선택';
    this._selBadge.className = 'selection-state-badge badge-info';

    let sumHp = 0;
    let sumMaxHp = 0;
    let totalDps = 0;
    let sumArmor = 0;
    let maxRange = 0;
    let minSpeed = Infinity;

    for (const u of units) {
      const ut = u.type ?? u.unitId ?? u.unitType ?? 'ranger';
      const ud = this.config?.units?.friendly?.[ut] || this.config?.units?.infected?.[ut] || {};
      const mHp = Number(u.maxHp ?? ud.hp ?? 100);
      const cHp = Math.max(0, Number(u.hp ?? mHp));
      sumHp += cHp;
      sumMaxHp += mHp;

      const dmg = Number(u.damage ?? ud.damage ?? 10);
      const cd = Math.max(0.2, Number(ud.cooldown_sec ?? 1));
      totalDps += dmg / cd;
      sumArmor += Number(u.armor ?? ud.armor ?? 0);
      maxRange = Math.max(maxRange, Number(ud.range ?? 1));
      minSpeed = Math.min(minSpeed, Number(ud.speed_tiles_per_sec ?? 2));
    }

    this._setHpBar(sumHp, sumMaxHp, '합산 체력');

    const maxCards = count > 12 ? 11 : Math.min(12, count);
    const sigParts = [];
    for (let i = 0; i < maxCards; i++) {
      const u = units[i];
      const ut = u.type ?? u.unitId ?? u.unitType ?? 'ranger';
      const ud = this.config?.units?.friendly?.[ut] || {};
      const pct = Math.round((Math.max(0, u.hp ?? ud.hp ?? 100) / Math.max(1, u.maxHp ?? ud.hp ?? 100)) * 10) * 10;
      sigParts.push(`${ut}:${pct}`);
    }
    const descKey = `multiGrid|${count}|${sigParts.join(',')}`;
    if (this._lastDescKey !== descKey) {
      this._lastDescKey = descKey;
      const cards = [];
      for (let i = 0; i < maxCards; i++) {
        const u = units[i];
        const ut = u.type ?? u.unitId ?? u.unitType ?? 'ranger';
        const ud = this.config?.units?.friendly?.[ut] || {};
        const ratio = Math.max(0, Math.min(1, (u.hp ?? ud.hp ?? 100) / Math.max(1, u.maxHp ?? ud.hp ?? 100)));
        const color = ratio <= 0.3 ? '#EF4444' : (ratio <= 0.65 ? '#EAB308' : '#4ADE80');
        cards.push(`
          <div class="multi-unit-card">
            ${getEntitySvgIcon(ut)}
            <div class="multi-unit-mini-hp">
              <div class="multi-unit-mini-hp-fill" style="width:${Math.round(ratio * 100)}%;background:${color}"></div>
            </div>
          </div>
        `);
      }
      if (count > 12) {
        cards.push(`<div class="multi-unit-card multi-unit-overflow-badge">+${count - 11}</div>`);
      }
      this._selDescArea.innerHTML = `<div class="multi-unit-grid">${cards.join('')}</div>`;
    }

    this._setStatMedallions([
      { icon: 'damage', label: '합산 화력 (DPS)', value: `${Math.round(totalDps)}/초`, cls: 'val-pos' },
      { icon: 'armor', label: '평균 방호력', value: `${(sumArmor / count).toFixed(1)}`, cls: 'val-neutral' },
      { icon: 'range', label: '최대 사거리', value: `${maxRange}`, cls: 'val-neutral' },
      { icon: 'speed', label: '편대 기동력', value: `${Number.isFinite(minSpeed) ? minSpeed.toFixed(1) : '0'}`, cls: 'val-neutral' }
    ]);
  }

  _renderColonyOverview(state) {
    const ccDef = this.config?.buildings?.command_center || { hp: 5000 };
    const buildings = getBuildingsArray(state);
    const ccEntity = buildings.find((b) => (b?.type ?? b?.typeId ?? b?.buildingType) === 'command_center');

    const maxHp = ccEntity?.maxHp ?? ccDef.hp ?? 5000;
    const curHp = ccEntity?.hp ?? maxHp;

    if (this._lastPortraitKey !== 'overview_cc') {
      this._lastPortraitKey = 'overview_cc';
      this._selPortrait.innerHTML = getEntitySvgIcon('command_center');
    }
    this._selPortraitTag.textContent = '방어군 총지휘 본영';
    const battleTitle = state?.battleName || state?.config?.battle_name || '';
    this._selTitle.textContent = battleTitle ? `${battleTitle} · 본영 현황` : '조선 방어군 본영 현황';
    this._selBadge.textContent = '🔥 봉화 보급 정상';
    this._selBadge.className = 'selection-state-badge';

    this._setHpBar(curHp, maxHp, '본영 내구');

    const activeRes = getActiveResearchInfo(state);
    let resText = '진행 중인 병서 연구 없음 — [T] 병서연구에서 착수하십시오.';
    if (activeRes) {
      const tDef = (this.config?.tech_tree || []).find((t) => t.id === activeRes.techId);
      const tName = getTechName(activeRes.techId, tDef, this.config, state);
      resText = `병서 연구 중: ${tName} (${Math.round(activeRes.progressRatio * 100)}%)`;
    }

    const descKey = `overview|${resText}`;
    if (this._lastDescKey !== descKey) {
      this._lastDescKey = descKey;
      this._selDescArea.innerHTML = `
        <div class="selection-desc-text clamp-2">전장에서 성곽·관청·병력을 선택하여 제원을 살피고 방어 군령을 하달하십시오.</div>
        <div class="selection-desc-text" style="color:#7DD3FC;font-weight:700;">${resText}</div>
      `;
    }

    this._setStatMedallions([
      { icon: 'colonists', label: `총 ${getResourceLabel('colonists', this.config, state)}`, value: `${getPoolValue(state, 'colonists')}명`, cls: 'val-neutral' },
      { icon: 'workers', label: `가용 ${getResourceLabel('workers', this.config, state)}`, value: `${getPoolValue(state, 'workers')}명`, cls: 'val-pos' },
      { icon: 'food', label: `비축 ${getResourceLabel('food', this.config, state)}`, value: `${getPoolValue(state, 'food')}석`, cls: 'val-pos' },
      { icon: 'energy', label: `여유 ${getResourceLabel('energy', this.config, state)}`, value: `${getPoolValue(state, 'energy')}`, cls: 'val-pos' }
    ]);
  }

  // --------------------------------------------------------------------------
  // Zone 4: Command Grid Panel (1120, 876, 412x194)
  // --------------------------------------------------------------------------
  _buildCommandGridPanel(config) {
    const cg = config?.ui_layout?.command_grid_panel || {
      x: 1120,
      y: 876,
      width: 412,
      height: 194,
      columns: 6,
      rows: 2,
      cell_size: 58,
      cell_gap: 8,
      category_tabs: []
    };

    this.commandPanelEl = document.createElement('div');
    this.commandPanelEl.className = 'hud-panel command-grid-panel';
    this.commandPanelEl.style.left = `${cg.x}px`;
    this.commandPanelEl.style.top = `${cg.y}px`;
    this.commandPanelEl.style.width = `${cg.width}px`;
    this.commandPanelEl.style.height = `${cg.height}px`;

    // 5 Category Tabs Bar (민가/군량 [Q], 채집/보급 [E], 장인/군기 [R], 병영/축성 [F], 병서연구 [T])
    this.tabsBarEl = document.createElement('div');
    this.tabsBarEl.className = 'command-tabs-bar';
    this._tabButtons = new Map();
    this._tabRawLabels = new Map();

    const tabs = cg.category_tabs || [];
    for (const tab of tabs) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.tabIndex = -1;
      btn.className = 'command-tab-btn';
      btn.dataset.tabId = tab.id;
      const localizedTab = getTabLabel(tab.id, tab.label, config, null);
      this._tabRawLabels.set(tab.id, tab.label);
      btn.innerHTML = `<span class="tab-hotkey-pill">${tab.hotkey}</span><span class="tab-label-text" data-role="tab-label">${localizedTab}</span>`;
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        btn.blur();
        this._onCategoryTabClick(tab.id);
      });
      this.tabsBarEl.appendChild(btn);
      this._tabButtons.set(tab.id, btn);
    }

    // 6x2 Grid of 58x58 cells (8px gap)
    const cols = cg.columns || 6;
    const rows = cg.rows || 2;
    const cellSize = cg.cell_size || 58;
    const cellGap = cg.cell_gap || 8;

    this.cellsGridEl = document.createElement('div');
    this.cellsGridEl.className = 'command-cells-grid';
    this.cellsGridEl.style.gridTemplateColumns = `repeat(${cols}, ${cellSize}px)`;
    this.cellsGridEl.style.gridTemplateRows = `repeat(${rows}, ${cellSize}px)`;
    this.cellsGridEl.style.gap = `${cellGap}px`;

    this._gridCells = [];
    const totalCells = cols * rows;
    for (let i = 0; i < totalCells; i++) {
      const cell = document.createElement('button');
      cell.type = 'button';
      cell.tabIndex = -1;
      cell.className = 'command-cell cell-empty';
      cell.style.width = `${cellSize}px`;
      cell.style.height = `${cellSize}px`;

      cell.addEventListener('mouseenter', () => this._onCellHover(i, cell));
      cell.addEventListener('mouseleave', () => {
        if (this.tooltip) this.tooltip.hide();
      });
      cell.addEventListener('click', (e) => {
        e.stopPropagation();
        cell.blur();
        this._onCellClick(i);
      });

      this.cellsGridEl.appendChild(cell);
      this._gridCells.push({ el: cell, item: null, lastRenderSig: '' });
    }

    this.commandPanelEl.appendChild(this.tabsBarEl);
    this.commandPanelEl.appendChild(this.cellsGridEl);
    this.rootEl.appendChild(this.commandPanelEl);

    this._syncTabActiveStates();
  }

  _onCategoryTabClick(tabId) {
    if (tabId === 'tab_tech_modal') {
      if (this.techModal) this.techModal.toggle();
      this._syncTabActiveStates();
      return;
    }
    if (this.techModal && this.techModal.isOpen) {
      this.techModal.close();
    }
    this.setActiveCategory(tabId);
  }

  setActiveCategory(tabId) {
    if (!tabId || tabId === 'tab_tech_modal') return;
    this._lastTabChangeTime = performance.now();
    this._activeTabId = tabId;
    this._syncTabActiveStates();
    this._refreshCommandGrid(this._lastState, true);
  }

  selectTab(tabId) {
    this._onCategoryTabClick(tabId);
  }

  setSelectedBuildType(typeId) {
    this._selectedBuildType = typeId || null;
    this._refreshCommandGrid(this._lastState, false);
  }

  _syncTabActiveStates() {
    if (!this._tabButtons) return;
    for (const [id, btn] of this._tabButtons.entries()) {
      if (id === 'tab_tech_modal') {
        const open = Boolean(this.techModal?.isOpen);
        btn.classList.toggle('tab-tech-open', open);
        btn.classList.toggle('active', open);
      } else {
        btn.classList.toggle('active', id === this._activeTabId && !this.techModal?.isOpen);
      }
    }
  }

  _syncLocalizedTabsAndPoolLabels(state) {
    if (state?.config && state.config !== this._lastLocalizedStateConfigRef) {
      this._lastLocalizedStateConfigRef = state.config;
      if (this._tabButtons) {
        for (const [tabId, btn] of this._tabButtons.entries()) {
          const lblEl = btn.querySelector('[data-role="tab-label"]');
          if (lblEl) {
            lblEl.textContent = getTabLabel(tabId, this._tabRawLabels.get(tabId) || '', this.config, state);
          }
        }
      }
      if (this._poolRows) {
        for (const [key, dom] of this._poolRows.entries()) {
          if (dom.nameEl) {
            dom.nameEl.textContent = getResourceLabel(key, this.config, state);
          }
        }
      }
    }
  }

  _getItemsForCategory(tabId) {
    const slots = new Array(this._gridCells.length).fill(null);
    const buildingsObj = this.config?.buildings || {};
    let idx = 0;

    for (const [bId, bDef] of Object.entries(buildingsObj)) {
      if (!bDef || bDef.buildable === false) continue;
      if (bDef.category !== tabId) continue;
      if (idx < slots.length) {
        slots[idx++] = { kind: 'building', id: bId, def: bDef };
      }
    }

    // In tab_military, expose player terraforming tools (석축 지대 높이기 & 박석 경사로) + 4 trainable Joseon units
    if (tabId === 'tab_military') {
      const dondaeDef = {
        name: '석축 지대 높이기 (돈대)',
        category: 'tab_military',
        buildable: true,
        footprint: [2, 2],
        hp: 0,
        build_time_sec: 0,
        cost: { gold: 25, wood: 0, stone: 2, iron: 0, oil: 0 },
        net_effects: { colonists: 0, workers: 0, food: 0, energy: 0, gold_tick: 0 },
        required_tech: null,
      };
      const rampDef = {
        name: '박석 경사로 설치',
        category: 'tab_military',
        buildable: true,
        footprint: [2, 2],
        hp: 0,
        build_time_sec: 0,
        cost: { gold: 60, wood: 0, stone: 4, iron: 0, oil: 0 },
        net_effects: { colonists: 0, workers: 0, food: 0, energy: 0, gold_tick: 0 },
        required_tech: null,
      };
      if (idx <= 5) {
        slots[5] = { kind: 'building', id: 'raise_dondae', def: dondaeDef };
      }

      const friendlyUnits = this.config?.units?.friendly || {};
      let uSlot = 6;
      for (const [uId, uDef] of Object.entries(friendlyUnits)) {
        if (uSlot < slots.length) {
          slots[uSlot++] = { kind: 'unit', id: uId, def: uDef };
        }
      }
      if (uSlot < slots.length) {
        slots[uSlot] = { kind: 'building', id: 'build_ramp', def: rampDef };
      }
    }

    return slots;
  }

  _refreshCommandGrid(state, force = false) {
    if (!this._gridCells) return;

    const sel = this._normalizeSelection(state);
    const selBldId = sel.kind === 'building'
      ? (sel.entity?.id ?? `${sel.entity?.x}_${sel.entity?.z}`)
      : null;
    const selBldType = sel.kind === 'building'
      ? (sel.entity?.type ?? sel.entity?.typeId ?? sel.entity?.buildingType)
      : null;

    if (selBldType === 'soldiers_center' && selBldId !== this._lastAutoFocusedBarracksId) {
      this._lastAutoFocusedBarracksId = selBldId;
      if (this._activeTabId !== 'tab_military') {
        this._activeTabId = 'tab_military';
        this._syncTabActiveStates();
      }
    } else if (selBldType !== 'soldiers_center') {
      this._lastAutoFocusedBarracksId = null;
    }

    const items = this._getItemsForCategory(this._activeTabId);
    if (state && 'selectedBuildType' in state && !state.selectedBuildType) {
      this._selectedBuildType = null;
    }
    const activePlacement =
      state?.selectedBuildType ??
      state?.buildPreview?.typeId ??
      state?.activePlacementType ??
      state?.placement?.buildingType ??
      state?.ghostBuildingType ??
      this._selectedBuildType ??
      null;

    const hasBarracks = hasActiveBuilding(state, 'soldiers_center');

    for (let i = 0; i < this._gridCells.length; i++) {
      const slot = this._gridCells[i];
      const item = items[i];
      slot.item = item;

      if (!item) {
        if (force || slot.lastRenderSig !== 'empty') {
          slot.lastRenderSig = 'empty';
          slot.el.className = 'command-cell cell-empty';
          delete slot.el.dataset.id;
          delete slot.el.dataset.buildingId;
          delete slot.el.dataset.unitId;
          delete slot.el.dataset.actionId;
          slot.el.innerHTML = '';
        }
        continue;
      }

      const techOk = isTechCompleted(state, item.def.required_tech);
      const facilityOk = item.kind === 'unit' ? hasBarracks : true;
      const locked = !techOk || !facilityOk;
      const affordable = canAffordItem(state, item.def.cost, item.kind === 'building' ? item.def.net_effects : null);
      const isSelected = item.kind === 'building' && activePlacement === item.id;
      const goldCost = item.def.cost?.gold ?? 0;
      const hotkeyBadge = CELL_SLOT_BADGES[i] || '';

      const sig = `${item.kind}|${item.id}|${locked}|${affordable}|${isSelected}|${goldCost}|${hotkeyBadge}`;
      if (!force && slot.lastRenderSig === sig) continue;
      slot.lastRenderSig = sig;

      slot.el.dataset.id = item.id;
      slot.el.dataset.actionId = item.id;
      if (item.kind === 'building') {
        slot.el.dataset.buildingId = item.id;
        delete slot.el.dataset.unitId;
      } else {
        slot.el.dataset.unitId = item.id;
        delete slot.el.dataset.buildingId;
      }

      const classes = ['command-cell', 'cell-item'];
      if (item.kind === 'unit') classes.push('cell-unit');
      if (locked) classes.push('cell-locked');
      else if (!affordable) classes.push('cell-unaffordable');
      if (isSelected) classes.push('cell-selected');
      slot.el.className = classes.join(' ');

      // Crisp pictorial Joseon SVG artwork + hotkey badge + compact cost pill (NEVER plain text-only labels)
      slot.el.innerHTML = `
        <span class="cell-hotkey-badge ${item.kind === 'unit' ? 'is-unit-hotkey' : ''}">${hotkeyBadge}</span>
        <div class="cell-svg-wrap">${getEntitySvgIcon(item.id)}</div>
        <div class="cell-cost-tag">${goldCost}냥</div>
        ${locked ? `<span class="cell-lock-badge">${LOCK_BADGE_SVG}</span>` : ''}
      `;
    }
  }

  _onCellHover(index, cellEl) {
    const slot = this._gridCells[index];
    if (!slot?.item || !this.tooltip) return;
    this.tooltip._lastStateRef = this._lastState;
    const rect = cellEl.getBoundingClientRect();
    if (slot.item.kind === 'building') {
      this.tooltip.showForBuilding(slot.item.id, slot.item.def, this._lastState, rect);
    } else {
      this.tooltip.showForUnit(slot.item.id, slot.item.def, this._lastState, rect);
    }
  }

  _onCellClick(index) {
    const slot = this._gridCells[index];
    if (!slot?.item) return;
    const { kind, id, def } = slot.item;
    const state = this._lastState;

    if (def.required_tech && !isTechCompleted(state, def.required_tech)) {
      const tDef = (this.config?.tech_tree || []).find((t) => t.id === def.required_tech);
      const tName = getTechName(def.required_tech, tDef, this.config, state);
      this.showToast(`선행 병서 연구가 필요합니다: ${tName}`, true);
      return;
    }

    if (kind === 'building') {
      const bName = getBuildingName(id, def, this.config, state);
      if (state && !canAffordItem(state, def.cost, def.net_effects)) {
        this.showToast(`${bName}: 축조 물자 또는 장정·군량·보급력이 부족합니다.`, true);
        return;
      }
      this._selectedBuildType = id;
      this._refreshCommandGrid(state, false);
      const cb =
        this.callbacks.onSelectBuilding ||
        this.callbacks.onStartPlacement ||
        this.callbacks.onBuildSelect ||
        this.callbacks.onPlaceBuilding;
      if (typeof cb === 'function') {
        const res = cb(id);
        if (res === false) {
          this.showToast(`${bName} 축조 터 잡기를 시작할 수 없습니다.`, true);
        } else {
          this.showToast(`축조 터 지정: ${bName} (우클릭/ESC 취소)`, false);
        }
      }
    } else if (kind === 'unit') {
      const uName = getUnitName(id, def, this.config, state);
      const barracksName = getBuildingName('soldiers_center', this.config?.buildings?.soldiers_center, this.config, state);
      if (state && !hasActiveBuilding(state, 'soldiers_center')) {
        this.showToast(`${barracksName}을(를) 먼저 건립해야 병력을 훈련할 수 있습니다.`, true);
        return;
      }
      if (state && !canAffordItem(state, def.cost, null)) {
        this.showToast(`${uName}: 군수 물자 또는 가용 장정이 부족합니다.`, true);
        return;
      }
      const sel = this._normalizeSelection(state);
      let targetBarracksId =
        sel.kind === 'building' && (sel.entity?.type === 'soldiers_center' || sel.entity?.typeId === 'soldiers_center')
          ? sel.entity.id
          : null;
      if (targetBarracksId === null || targetBarracksId === undefined) {
        const firstBarracks = getBuildingsArray(state).find(
          (b) => b && !b._removed && (b.typeId === 'soldiers_center' || b.type === 'soldiers_center') && b.state === 'ACTIVE'
        );
        if (firstBarracks) targetBarracksId = firstBarracks.id;
      }
      const cb =
        this.callbacks.onTrainUnit ||
        this.callbacks.onQueueUnit ||
        this.callbacks.onProduceUnit;
      if (typeof cb === 'function') {
        const res = targetBarracksId !== null && targetBarracksId !== undefined
          ? cb(targetBarracksId, id)
          : cb(id);
        if (res !== false) {
          this.showToast(`병력 훈련 하령: ${uName}`, false);
        }
      }
    }
  }

  // --------------------------------------------------------------------------
  // Zone 5: Resource Status Panel (1542, 876, 366x194) — 0px Clipping!
  // --------------------------------------------------------------------------
  _buildResourceStatusPanel(config) {
    const rs = config?.ui_layout?.resource_status_panel || {
      x: 1542,
      y: 876,
      width: 366,
      height: 194,
      pool_column: { x: 1554, items: ['colonists', 'workers', 'food', 'energy'] },
      stockpile_column: { x: 1680, bar_width: 150, show_income_delta: true, items: ['gold', 'wood', 'stone', 'iron', 'oil'] }
    };

    this.resourcePanelEl = document.createElement('div');
    this.resourcePanelEl.className = 'hud-panel resource-status-panel';
    this.resourcePanelEl.style.left = `${rs.x}px`;
    this.resourcePanelEl.style.top = `${rs.y}px`;
    this.resourcePanelEl.style.width = `${rs.width}px`;
    this.resourcePanelEl.style.height = `${rs.height}px`;

    const poolRelX = Math.max(8, (rs.pool_column?.x ?? 1554) - rs.x);
    const stockRelX = Math.max(126, (rs.stockpile_column?.x ?? 1680) - rs.x);
    const poolWidth = Math.max(96, stockRelX - poolRelX - 10);
    const barWidth = rs.stockpile_column?.bar_width || 150;
    const stockWidth = Math.max(180, rs.width - stockRelX - 6);

    const divider = document.createElement('div');
    divider.className = 'resource-col-divider';
    divider.style.left = `${stockRelX - 5}px`;
    this.resourcePanelEl.appendChild(divider);

    // Left Pool Column: 백성, 장정, 군량, 보급력 (x: 1554)
    const poolCol = document.createElement('div');
    poolCol.className = 'resource-pool-col';
    poolCol.style.left = `${poolRelX}px`;
    poolCol.style.width = `${poolWidth}px`;

    this._poolRows = new Map();
    for (const key of rs.pool_column?.items || ['colonists', 'workers', 'food', 'energy']) {
      const label = getResourceLabel(key, config, null);
      const row = document.createElement('div');
      row.className = 'pool-item-row';
      row.title = label;
      row.innerHTML = `
        <div class="pool-item-left">
          <span class="pool-item-icon">${getResourceSvgIcon(key)}</span>
          <span class="pool-item-name" data-role="pool-name">${label}</span>
        </div>
        <span class="pool-item-val" data-role="val">0</span>
      `;
      poolCol.appendChild(row);
      this._poolRows.set(key, {
        nameEl: row.querySelector('[data-role="pool-name"]'),
        valEl: row.querySelector('[data-role="val"]'),
        lastText: ''
      });
    }

    // Right Stockpile Column: 군자금, 목재, 석재, 철, 화약 (x: 1680, 150px bar + +8h delta)
    const stockCol = document.createElement('div');
    stockCol.className = 'resource-stockpile-col';
    stockCol.style.left = `${stockRelX}px`;
    stockCol.style.width = `${stockWidth}px`;

    this._stockRows = new Map();
    const showDelta = rs.stockpile_column?.show_income_delta !== false;

    for (const key of rs.stockpile_column?.items || ['gold', 'wood', 'stone', 'iron', 'oil']) {
      const label = getResourceLabel(key, config, null);
      const row = document.createElement('div');
      row.className = 'stockpile-item-row';
      row.title = `${label} 비축량 / 저장 상한 (8시간 정산 증감)`;
      row.innerHTML = `
        <span class="stockpile-icon">${getResourceSvgIcon(key)}</span>
        <div class="stockpile-bar-track" style="width:${barWidth}px; flex:0 0 ${barWidth}px;">
          <div class="stockpile-bar-fill fill-${key}" data-role="fill"></div>
          <div class="stockpile-bar-text">
            <span data-role="cur">0</span>
            <span class="stockpile-bar-cap" data-role="cap">/ 0</span>
          </div>
        </div>
        ${showDelta ? '<span class="stockpile-delta val-neutral" data-role="delta">+0</span>' : ''}
      `;
      stockCol.appendChild(row);
      this._stockRows.set(key, {
        fillEl: row.querySelector('[data-role="fill"]'),
        curEl: row.querySelector('[data-role="cur"]'),
        capEl: row.querySelector('[data-role="cap"]'),
        deltaEl: row.querySelector('[data-role="delta"]'),
        lastSig: ''
      });
    }

    this.resourcePanelEl.appendChild(poolCol);
    this.resourcePanelEl.appendChild(stockCol);
    this.rootEl.appendChild(this.resourcePanelEl);
  }

  _getStorageCap(state, key) {
    const baseCaps = this.config?.world_config?.base_storage_caps || {
      gold: 2000,
      wood: 50,
      stone: 50,
      iron: 50,
      oil: 50
    };
    const fromState =
      state?.maxStorage?.[key] ??
      state?.max_storage?.[key] ??
      state?.storageCaps?.[key] ??
      state?.economy?.maxStorage?.[key] ??
      state?.economy?.max_storage?.[key];
    if (typeof fromState === 'number' && fromState > 0) return Math.floor(fromState);
    return baseCaps[key] || 100;
  }

  _getIncomeDelta(state, key) {
    const raw =
      state?.incomePerTick?.[key] ??
      state?.income?.[key] ??
      state?.incomeDelta?.[key] ??
      state?.tickIncome?.[key] ??
      state?.netIncome?.[key] ??
      state?.economy?.incomePerTick?.[key] ??
      state?.economy?.income?.[key] ??
      state?.economy?.tickDelta?.[key] ??
      state?.rates?.[key];
    if (typeof raw === 'number' && Number.isFinite(raw)) return Math.round(raw);
    return 0;
  }

  _updateResourceStatusPanel(state) {
    for (const [key, dom] of this._poolRows.entries()) {
      const val = getPoolValue(state, key);
      const txt = `${val}`;
      if (dom.lastText !== txt) {
        dom.lastText = txt;
        dom.valEl.textContent = txt;
        if (key === 'colonists') {
          dom.valEl.className = 'pool-item-val';
        } else {
          dom.valEl.className = `pool-item-val ${val < 0 ? 'val-neg' : (val === 0 ? 'val-neutral' : 'val-pos')}`;
        }
      }
    }

    for (const [key, dom] of this._stockRows.entries()) {
      const cur = getResourceAmount(state, key);
      const cap = Math.max(1, this._getStorageCap(state, key));
      const delta = this._getIncomeDelta(state, key);
      const pct = Math.max(0, Math.min(100, Math.round((cur / cap) * 100)));

      const sig = `${cur}|${cap}|${delta}`;
      if (dom.lastSig === sig) continue;
      dom.lastSig = sig;

      dom.fillEl.style.width = `${pct}%`;
      dom.curEl.textContent = `${cur}`;
      dom.capEl.textContent = `/ ${cap}`;

      if (dom.deltaEl) {
        const dStr = delta >= 0 ? `+${delta}` : `${delta}`;
        dom.deltaEl.textContent = dStr;
        dom.deltaEl.className = `stockpile-delta ${delta > 0 ? 'val-pos' : (delta < 0 ? 'val-neg' : 'val-neutral')}`;
      }
    }
  }

  // --------------------------------------------------------------------------
  // Toast Notification (`showToast(msg, isError)`) — Top-Center, Auto-Fades 2.2s
  // --------------------------------------------------------------------------
  _buildToastContainer() {
    this.toastContainerEl = document.createElement('div');
    this.toastContainerEl.className = 'hud-toast-container';
    this.toastContainerEl.style.pointerEvents = 'none';
    this.rootEl.appendChild(this.toastContainerEl);
  }

  showToast(msg, isError = false) {
    if (!msg || !this.toastContainerEl) return;

    while (this.toastContainerEl.children.length >= 3) {
      this.toastContainerEl.removeChild(this.toastContainerEl.firstChild);
    }

    const toast = document.createElement('div');
    toast.className = `hud-toast${isError ? ' toast-error' : ''}`;
    toast.style.pointerEvents = 'none';
    toast.textContent = String(msg);
    this.toastContainerEl.appendChild(toast);

    requestAnimationFrame(() => {
      toast.classList.add('toast-visible');
    });

    setTimeout(() => {
      toast.classList.remove('toast-visible');
      setTimeout(() => {
        if (toast.parentNode) toast.parentNode.removeChild(toast);
      }, 240);
    }, 2200);
  }

  // --------------------------------------------------------------------------
  // Game Over Overlay (VICTORY / DEFEAT) — pointer-events: none unless visible
  // --------------------------------------------------------------------------
  _buildGameOverOverlay() {
    this.gameOverEl = document.createElement('div');
    this.gameOverEl.className = 'game-over-overlay';
    this.gameOverEl.innerHTML = `
      <div class="game-over-plaque" data-role="go-plaque">
        <div class="game-over-title" data-role="go-title">대첩 — 성곽 사수 성공</div>
        <div class="game-over-desc" data-role="go-desc">모든 왜군 상륙 대군을 격멸하고 조선 방어선을 수호하였습니다!</div>
        <button type="button" class="steampunk-action-btn" data-role="go-restart"
          style="height:36px;padding:0 20px;font-size:13px;margin:0 auto;">
          ↻ 전투 재개
        </button>
      </div>
    `;
    this._goPlaque = this.gameOverEl.querySelector('[data-role="go-plaque"]');
    this._goTitle = this.gameOverEl.querySelector('[data-role="go-title"]');
    this._goDesc = this.gameOverEl.querySelector('[data-role="go-desc"]');
    this._goRestartBtn = this.gameOverEl.querySelector('[data-role="go-restart"]');

    this._goRestartBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      if (typeof this.callbacks.onRestart === 'function') {
        this.callbacks.onRestart();
      } else {
        window.location.reload();
      }
    });

    this.rootEl.appendChild(this.gameOverEl);
  }

  _updateGameOverOverlay(state) {
    const rawStatus = String(
      state?.gameStatus ?? state?.status ?? state?.outcome ?? state?.result ?? ''
    ).toUpperCase();
    const isVictory = rawStatus === 'VICTORY' || state?.victory === true;
    const isDefeat = rawStatus === 'DEFEAT' || state?.defeat === true;

    const statusKey = isVictory ? 'VICTORY' : (isDefeat ? 'DEFEAT' : 'PLAYING');
    if (this._lastGameOverStatus === statusKey) return;
    this._lastGameOverStatus = statusKey;

    if (statusKey === 'PLAYING') {
      this.gameOverEl.classList.remove('visible');
      return;
    }

    const totalWaves = (state?.config?.waves || this.config?.waves || []).length || 4;
    this._goPlaque.classList.toggle('is-defeat', isDefeat);
    this._goTitle.textContent = isVictory ? '대첩 — 조선 성곽 사수 성공' : '함락 — 본영 정전 실함';
    this._goDesc.textContent = isVictory
      ? `최종 ${totalWaves}차 왜군 총공세와 잔당을 모두 격멸하고 강토를 수호하였습니다!`
      : '조선 방어군 총지휘 본영이 왜군의 공세에 함락되었습니다.';
    this.gameOverEl.classList.add('visible');
  }

  // --------------------------------------------------------------------------
  // Keyboard Shortcuts (Q/E/R/F/T/Escape + non-duplicating Space fallback)
  // --------------------------------------------------------------------------
  _bindKeyboardShortcuts() {
    if (typeof window === 'undefined') return;

    const tabHotkeys = new Map();
    for (const tab of this.config?.ui_layout?.command_grid_panel?.category_tabs || []) {
      if (tab.hotkey) tabHotkeys.set(tab.hotkey.toUpperCase(), tab.id);
    }

    let pausedBeforeKey = null;

    this._onKeyDownCapture = (e) => {
      if (e.code === 'Space') {
        pausedBeforeKey = Boolean(
          this._lastState?.paused ??
          this._lastState?.isPaused ??
          this._lastState?.clock?.isPaused ??
          this._lastState?.time?.paused ??
          false
        );
      }
    };

    this._onKeyDownBubble = (e) => {
      if (this._destroyed) return;
      const tag = e.target?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      if (e.ctrlKey || e.metaKey || e.altKey) return;

      if (e.key === 'Escape') {
        if (performance.now() - (this._lastModalToggleTime || 0) < 40) return;
        if (this.techModal?.isOpen) {
          this.closeTechModal();
          return;
        }
        if (this._selectedBuildType) {
          this._selectedBuildType = null;
          this._refreshCommandGrid(this._lastState, false);
        }
        return;
      }

      const keyUpper = (e.key || '').toUpperCase();
      if (tabHotkeys.has(keyUpper)) {
        const targetTab = tabHotkeys.get(keyUpper);
        if (targetTab === 'tab_tech_modal' && performance.now() - (this._lastModalToggleTime || 0) < 40) {
          return;
        }
        if (targetTab !== 'tab_tech_modal' && performance.now() - (this._lastTabChangeTime || 0) < 40) {
          return;
        }
        this._onCategoryTabClick(targetTab);
        return;
      }

      if (e.code === 'Space' && !e.repeat && !e.defaultPrevented) {
        const pausedNow = Boolean(
          this._lastState?.paused ??
          this._lastState?.isPaused ??
          this._lastState?.clock?.isPaused ??
          this._lastState?.time?.paused ??
          false
        );
        if (pausedBeforeKey !== null && pausedNow === pausedBeforeKey && this.callbacks.enableHudSpaceHotkey) {
          e.preventDefault();
          this._triggerPauseToggle();
        }
      }
    };

    window.addEventListener('keydown', this._onKeyDownCapture, true);
    window.addEventListener('keydown', this._onKeyDownBubble, false);
  }

  // --------------------------------------------------------------------------
  // Public Lifecycle & Frame Update API
  // --------------------------------------------------------------------------
  openTechModal() {
    this._lastModalToggleTime = performance.now();
    if (this.techModal) {
      this.techModal.open();
      this._syncTabActiveStates();
    }
  }

  closeTechModal() {
    this._lastModalToggleTime = performance.now();
    if (this.techModal) {
      this.techModal.close();
      this._syncTabActiveStates();
    }
  }

  toggleTechModal(forceState) {
    this._lastModalToggleTime = performance.now();
    if (!this.techModal) return false;
    const state = this.techModal.toggle(forceState);
    this._syncTabActiveStates();
    return state;
  }

  setTechModalOpen(isOpen) {
    return this.toggleTechModal(Boolean(isOpen));
  }

  isTechModalOpen() {
    return Boolean(this.techModal?.isOpen);
  }

  showBuildingTooltip(buildingId) {
    const bDef = this.config?.buildings?.[buildingId];
    if (!bDef || !this.tooltip) return;
    const cellEl = this.commandPanelEl?.querySelector(`[data-building-id="${buildingId}"]`);
    const rect = cellEl
      ? cellEl.getBoundingClientRect()
      : { left: 1252, right: 1310, top: 912, bottom: 970, width: 58 };
    this.tooltip._lastStateRef = this._lastState;
    this.tooltip.showForBuilding(buildingId, bDef, this._lastState, rect);
  }

  hideTooltip() {
    if (this.tooltip) this.tooltip.hide();
  }

  update(state, extra = null) {
    this._lastState = state;
    if (!this._initialized) return;

    let cameraBoundsOverride = null;
    if (extra && typeof extra === 'object') {
      if (Array.isArray(extra.corners) || Array.isArray(extra)) {
        cameraBoundsOverride = extra;
      } else if (extra.cameraBounds) {
        cameraBoundsOverride = extra.cameraBounds;
      }
      if (extra.activePlacementType !== undefined) {
        this._selectedBuildType = extra.activePlacementType;
      }
    }

    this._syncLocalizedTabsAndPoolLabels(state);
    this._updateWaveWarningBanner(state);
    this.minimap.update(state, cameraBoundsOverride);
    this._updateClockPausePanel(state);
    this._updateSelectionInfoPanel(state);
    this._refreshCommandGrid(state, false);
    this._updateResourceStatusPanel(state);
    this.techModal.update(state);
    this._updateGameOverOverlay(state);
  }

  render(state, extra = null) {
    this.update(state, extra);
  }

  destroy() {
    this._destroyed = true;
    if (typeof window !== 'undefined') {
      if (this._onKeyDownCapture) window.removeEventListener('keydown', this._onKeyDownCapture, true);
      if (this._onKeyDownBubble) window.removeEventListener('keydown', this._onKeyDownBubble, false);
    }
    if (this.minimap) this.minimap.destroy();
    if (this.techModal) this.techModal.destroy();
    if (this.tooltip?.el?.parentNode) this.tooltip.el.parentNode.removeChild(this.tooltip.el);
    this.rootEl.innerHTML = '';
  }

  dispose() {
    this.destroy();
  }
}

export const HUDManager = HUD;
export const HudController = HUD;

export function createHUD(mountEl, config, callbacks) {
  return new HUD(mountEl, config, callbacks);
}

export default HUD;
