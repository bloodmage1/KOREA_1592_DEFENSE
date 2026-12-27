// ============================================================================
// src/ui/techModal.js
// Joseon Dynasty Royal Military Manual Tech Tree Modal (1400x720 at x:260, y:70, z-index:850) — V-08
// - Titled: "조선 군기·축성 병서 연구도 (1592)"
// - Dynamic 6x4 Grid Binding from layout.json (`ui_layout.tech_tree_modal` & `tech_tree`)
// - Obstacle-Free Orthogonal SVG Connectors (strictly outer right port -> outer left port)
// - Strict 4-State Classification: completed | researching | available | locked
// ============================================================================

import {
  JOSEON_CAMPAIGN_DATA,
  isTechCompleted,
  getActiveResearchInfo,
  hasActiveBuilding,
  getResourceAmount,
  getResourceLabel,
  getBuildingName,
  getUnitName,
  getTechName,
  getEntitySvgIcon
} from './tooltip.js';

export class TechModal {
  constructor(rootEl, config, tooltip, callbacks = {}) {
    this.rootEl = rootEl;
    this.config = config;
    this.tooltip = tooltip;
    this.callbacks = callbacks;
    this.isOpen = false;
    this._lastState = null;

    const modalLayout = config?.ui_layout?.tech_tree_modal || {
      x: 260,
      y: 70,
      width: 1400,
      height: 720,
      nodes: []
    };

    this.modalW = modalLayout.width || 1400;
    this.modalH = modalLayout.height || 720;

    // Map tech definitions from config.tech_tree
    this.techList = Array.isArray(config?.tech_tree) ? config.tech_tree : [];
    this.techMap = new Map();
    for (const t of this.techList) {
      this.techMap.set(t.id, t);
    }

    // Map grid positions (col 0..5, row 0..3) from ui_layout.tech_tree_modal.nodes
    this.nodePositions = new Map();
    this.occupiedCells = new Set();
    for (const n of modalLayout.nodes || []) {
      this.nodePositions.set(n.id, { col: n.col, row: n.row });
      this.occupiedCells.add(`${n.col},${n.row}`);
    }

    // Build Modal DOM at exact layout.json coordinates (260, 70, 1400x720)
    this.el = document.createElement('div');
    this.el.className = 'tech-modal';
    this.el.style.left = `${modalLayout.x}px`;
    this.el.style.top = `${modalLayout.y}px`;
    this.el.style.width = `${this.modalW}px`;
    this.el.style.height = `${this.modalH}px`;

    this._buildDomStructure();
    this.rootEl.appendChild(this.el);

    this._computeGridMetrics();
    this._createNodeCards();
    this._buildOrthogonalConnectors();
  }

  _buildDomStructure() {
    this.el.innerHTML = `
      <div class="tech-modal-header">
        <div class="tech-modal-title-group">
          <div class="tech-modal-emblem">${getEntitySvgIcon('wood_workshop')}</div>
          <div>
            <div class="tech-modal-title">조선 군기·축성 병서 연구도 (1592)</div>
            <div class="tech-modal-subtitle">동시 병서 연구 최대 1종 · 소관 관청(선공감·군기시) 함락 시 진행 중인 연구가 즉시 중단됩니다</div>
          </div>
        </div>
        <div class="tech-modal-status-bar">
          <span class="tech-facility-pill" data-role="pill-workshop">🔒 선공감·장인방: 미건립</span>
          <span class="tech-facility-pill" data-role="pill-foundry">🔒 군기시(화포국): 미건립</span>
          <span class="tech-gold-readout" data-role="gold-readout">군자금 0냥</span>
          <button type="button" class="tech-close-btn" data-role="close-btn">✕ 닫기 [ESC]</button>
        </div>
      </div>
      <div class="tech-graph-stage" data-role="graph-stage">
        <svg class="tech-connectors-svg" data-role="connectors-svg" xmlns="http://www.w3.org/2000/svg"></svg>
        <div class="tech-nodes-layer" data-role="nodes-layer"></div>
      </div>
      <div class="tech-modal-footer">
        <div class="tech-legend-items">
          <span class="tech-legend-item"><span class="legend-swatch swatch-completed"></span>✓ 연구 완료 (비색)</span>
          <span class="tech-legend-item"><span class="legend-swatch swatch-researching"></span>⚙ 연구 진행 중 (금빛)</span>
          <span class="tech-legend-item"><span class="legend-swatch swatch-available"></span>▶ 연구 가능 (청람)</span>
          <span class="tech-legend-item"><span class="legend-swatch swatch-locked"></span>🔒 미해금 (묵회색)</span>
        </div>
        <div class="tech-footer-summary" data-role="active-research-summary">
          진행 중인 병서 연구 없음 — 청람색 [▶ 연구 가능] 병서 패를 눌러 연구에 착수하십시오
        </div>
      </div>
    `;

    this.pillWorkshop = this.el.querySelector('[data-role="pill-workshop"]');
    this.pillFoundry = this.el.querySelector('[data-role="pill-foundry"]');
    this.goldReadout = this.el.querySelector('[data-role="gold-readout"]');
    this.closeBtn = this.el.querySelector('[data-role="close-btn"]');
    this.svgEl = this.el.querySelector('[data-role="connectors-svg"]');
    this.nodesLayer = this.el.querySelector('[data-role="nodes-layer"]');
    this.activeSummaryEl = this.el.querySelector('[data-role="active-research-summary"]');

    this.closeBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      this.close();
    });
  }

  _computeGridMetrics() {
    // Stage inner area: width = 1400 - 6 = 1394, height = 720 - 6 - 64 - 46 = 604
    this.stageW = this.modalW - 6;
    this.stageH = this.modalH - 6 - 64 - 46;

    this.cols = 6;
    this.rows = 4;
    this.cardW = 184;
    this.cardH = 114;
    this.colGap = 44; // 6*184 + 5*44 = 1324 -> left/right pad 35px each
    this.rowGap = 28; // 4*114 + 3*28 = 540  -> top pad 42px (top highway), bottom pad 22px
    this.padX = Math.floor((this.stageW - (this.cols * this.cardW + (this.cols - 1) * this.colGap)) * 0.5);
    this.padTop = 42;

    this.svgEl.setAttribute('viewBox', `0 0 ${this.stageW} ${this.stageH}`);
  }

  _cardRect(col, row) {
    const left = this.padX + col * (this.cardW + this.colGap);
    const top = this.padTop + row * (this.cardH + this.rowGap);
    return {
      left,
      top,
      right: left + this.cardW,
      bottom: top + this.cardH,
      centerX: left + this.cardW * 0.5,
      centerY: top + this.cardH * 0.5
    };
  }

  _midColX(colLeft) {
    const r = this._cardRect(colLeft, 0);
    return r.right + this.colGap * 0.5;
  }

  _midRowY(rowTop) {
    const r = this._cardRect(0, rowTop);
    return r.bottom + this.rowGap * 0.5;
  }

  _isRowClearBetween(row, colStartExclusive, colEndExclusive) {
    for (let c = colStartExclusive + 1; c < colEndExclusive; c++) {
      if (this.occupiedCells.has(`${c},${row}`)) return false;
    }
    return true;
  }

  _resolveUnlockLabel(tech, state) {
    return (tech.unlocks || [])
      .map((id) => {
        if (this.config?.buildings?.[id] || JOSEON_CAMPAIGN_DATA.buildings[id]) {
          return getBuildingName(id, this.config?.buildings?.[id], this.config, state);
        }
        if (this.config?.units?.friendly?.[id] || JOSEON_CAMPAIGN_DATA.units[id]) {
          return getUnitName(id, this.config?.units?.friendly?.[id], this.config, state);
        }
        return id;
      })
      .join(', ');
  }

  _createNodeCards() {
    this.nodeDomMap = new Map();

    for (const tech of this.techList) {
      const pos = this.nodePositions.get(tech.id) || { col: 0, row: 0 };
      const rect = this._cardRect(pos.col, pos.row);

      const card = document.createElement('div');
      card.className = 'tech-node state-locked';
      card.dataset.techId = tech.id;
      card.style.left = `${rect.left}px`;
      card.style.top = `${rect.top}px`;
      card.style.width = `${this.cardW}px`;
      card.style.height = `${this.cardH}px`;

      const techTitle = getTechName(tech.id, tech, this.config, null);
      const facilityName = getBuildingName(tech.building, this.config?.buildings?.[tech.building], this.config, null);
      const unlockNames = this._resolveUnlockLabel(tech, null);

      card.innerHTML = `
        <div class="tech-node-top">
          <div class="tech-node-icon">${getEntitySvgIcon(tech.id)}</div>
          <div class="tech-node-titles">
            <div class="tech-node-name" data-role="tech-name">${techTitle}</div>
            <div class="tech-node-facility" data-role="tech-facility">${facilityName}</div>
          </div>
        </div>
        <div class="tech-node-mid">
          <span class="tech-node-cost" data-role="cost">${tech.cost_gold}냥 · ${tech.research_time_sec}초</span>
          <span class="tech-node-unlocks" data-role="unlocks" title="해금: ${unlockNames}">${unlockNames}</span>
        </div>
        <div class="tech-node-footer">
          <div class="tech-node-progress-fill" data-role="progress-fill" style="width:0%"></div>
          <span class="tech-node-status-text" data-role="status-text">🔒 미해금</span>
        </div>
      `;

      card.addEventListener('mouseenter', () => {
        if (this.tooltip) {
          const st = this.classifyNodeState(tech, this._lastState);
          this.tooltip.showForTech(tech, st, this._lastState, card.getBoundingClientRect());
        }
      });

      card.addEventListener('mouseleave', () => {
        if (this.tooltip) this.tooltip.hide();
      });

      card.addEventListener('click', (e) => {
        e.stopPropagation();
        this._handleNodeClick(tech);
      });

      this.nodesLayer.appendChild(card);
      this.nodeDomMap.set(tech.id, {
        card,
        nameEl: card.querySelector('[data-role="tech-name"]'),
        facilityEl: card.querySelector('[data-role="tech-facility"]'),
        unlocksEl: card.querySelector('[data-role="unlocks"]'),
        costEl: card.querySelector('[data-role="cost"]'),
        progressEl: card.querySelector('[data-role="progress-fill"]'),
        statusTextEl: card.querySelector('[data-role="status-text"]'),
        lastStateKey: '',
        lastNameSig: `${techTitle}|${facilityName}|${unlockNames}`
      });
    }
  }

  /**
   * Build obstacle-free orthogonal SVG connectors strictly from right outer ports
   * to left outer ports via inter-column (44px) and inter-row (28px / 42px top) corridors.
   */
  _buildOrthogonalConnectors() {
    this.edgeDomList = [];

    const outgoingBySrc = new Map();
    const incomingByDst = new Map();
    const allEdges = [];

    for (const dstTech of this.techList) {
      const dstPos = this.nodePositions.get(dstTech.id);
      if (!dstPos) continue;
      for (const srcId of dstTech.prerequisites || []) {
        const srcPos = this.nodePositions.get(srcId);
        if (!srcPos) continue;
        const edge = { srcId, dstId: dstTech.id, srcPos, dstPos };
        allEdges.push(edge);

        if (!outgoingBySrc.has(srcId)) outgoingBySrc.set(srcId, []);
        outgoingBySrc.get(srcId).push(edge);

        if (!incomingByDst.has(dstTech.id)) incomingByDst.set(dstTech.id, []);
        incomingByDst.get(dstTech.id).push(edge);
      }
    }

    // Sort ports vertically so lines never braid unnecessarily
    for (const list of outgoingBySrc.values()) {
      list.sort((a, b) => (a.dstPos.row - b.dstPos.row) || (a.dstPos.col - b.dstPos.col));
    }
    for (const list of incomingByDst.values()) {
      list.sort((a, b) => (a.srcPos.row - b.srcPos.row) || (a.srcPos.col - b.srcPos.col));
    }

    const ns = 'http://www.w3.org/2000/svg';
    let corridorUsage = 0;

    for (const edge of allEdges) {
      const { srcId, dstId, srcPos, dstPos } = edge;
      const srcRect = this._cardRect(srcPos.col, srcPos.row);
      const dstRect = this._cardRect(dstPos.col, dstPos.row);

      const outList = outgoingBySrc.get(srcId) || [edge];
      const inList = incomingByDst.get(dstId) || [edge];
      const outIdx = outList.indexOf(edge);
      const inIdx = inList.indexOf(edge);

      const outOffset = (outIdx - (outList.length - 1) * 0.5) * 16;
      const inOffset = (inIdx - (inList.length - 1) * 0.5) * 18;

      const xOut = srcRect.right;
      const yOut = Math.round(srcRect.centerY + outOffset);
      const xIn = dstRect.left;
      const yIn = Math.round(dstRect.centerY + inOffset);

      const pts = this._computeOrthogonalWaypoints(srcPos, dstPos, xOut, yOut, xIn, yIn, outIdx, inIdx, corridorUsage++);
      const d = this._pointsToRoundedPath(pts, 6);

      const g = document.createElementNS(ns, 'g');

      const path = document.createElementNS(ns, 'path');
      path.setAttribute('d', d);
      path.setAttribute('fill', 'none');
      path.setAttribute('stroke', '#52525B');
      path.setAttribute('stroke-width', '2.4');
      path.setAttribute('stroke-linecap', 'round');
      path.setAttribute('stroke-linejoin', 'round');

      // Right output brass knot dot
      const startDot = document.createElementNS(ns, 'circle');
      startDot.setAttribute('cx', String(xOut));
      startDot.setAttribute('cy', String(yOut));
      startDot.setAttribute('r', '3.5');
      startDot.setAttribute('fill', '#71717A');

      // Left input arrowhead pointing right into card left port
      const arrow = document.createElementNS(ns, 'polygon');
      arrow.setAttribute(
        'points',
        `${xIn},${yIn} ${xIn - 7},${yIn - 4.2} ${xIn - 7},${yIn + 4.2}`
      );
      arrow.setAttribute('fill', '#71717A');

      g.appendChild(path);
      g.appendChild(startDot);
      g.appendChild(arrow);
      this.svgEl.appendChild(g);

      this.edgeDomList.push({ srcId, dstId, path, startDot, arrow, lastStyle: '' });
    }
  }

  _computeOrthogonalWaypoints(srcPos, dstPos, xOut, yOut, xIn, yIn, outIdx, inIdx, idxSeed) {
    const c1 = srcPos.col;
    const r1 = srcPos.row;
    const c2 = dstPos.col;
    const r2 = dstPos.row;

    // 1. Adjacent column
    if (c2 === c1 + 1) {
      if (yOut === yIn) {
        return [{ x: xOut, y: yOut }, { x: xIn, y: yIn }];
      }
      const laneShift = (outIdx - inIdx) * 5;
      const xMid = Math.round(this._midColX(c1) + laneShift);
      return [
        { x: xOut, y: yOut },
        { x: xMid, y: yOut },
        { x: xMid, y: yIn },
        { x: xIn, y: yIn }
      ];
    }

    // 2. Multi-column span where destination row is completely free of intermediate cards
    if (r1 === r2 && this._isRowClearBetween(r1, c1, c2)) {
      if (yOut === yIn) {
        return [{ x: xOut, y: yOut }, { x: xIn, y: yIn }];
      }
      const xTurn = Math.round(this._midColX(c1) + 4);
      return [
        { x: xOut, y: yOut },
        { x: xTurn, y: yOut },
        { x: xTurn, y: yIn },
        { x: xIn, y: yIn }
      ];
    }

    if (r1 !== r2 && this._isRowClearBetween(r2, c1, c2)) {
      const xTurn = Math.round(this._midColX(c1) - 6);
      return [
        { x: xOut, y: yOut },
        { x: xTurn, y: yOut },
        { x: xTurn, y: yIn },
        { x: xIn, y: yIn }
      ];
    }

    if (r1 !== r2 && this._isRowClearBetween(r1, c1, c2)) {
      const xTurn = Math.round(this._midColX(c2 - 1) - 6);
      return [
        { x: xOut, y: yOut },
        { x: xTurn, y: yOut },
        { x: xTurn, y: yIn },
        { x: xIn, y: yIn }
      ];
    }

    // 3. Obstacle present on row (e.g. tech_cottage (0,0) -> tech_stone_house (3,0) around (1,0)):
    // Route via dedicated top highway above row 0 or inter-row corridor!
    const xExit = Math.round(this._midColX(c1) - 10);
    const xEntry = Math.round(this._midColX(c2 - 1) - 12);
    let yHighway;
    if (r1 === 0 && r2 === 0) {
      yHighway = Math.round(this._cardRect(0, 0).top - 20);
    } else {
      const minR = Math.min(r1, r2);
      yHighway = Math.round(this._midRowY(Math.min(this.rows - 2, minR)) + ((idxSeed % 3) - 1) * 4);
    }

    return [
      { x: xOut, y: yOut },
      { x: xExit, y: yOut },
      { x: xExit, y: yHighway },
      { x: xEntry, y: yHighway },
      { x: xEntry, y: yIn },
      { x: xIn, y: yIn }
    ];
  }

  _pointsToRoundedPath(pts, radius = 6) {
    if (!pts.length) return '';
    if (pts.length === 2) {
      return `M ${pts[0].x} ${pts[0].y} L ${pts[1].x} ${pts[1].y}`;
    }
    let d = `M ${pts[0].x} ${pts[0].y}`;
    for (let i = 1; i < pts.length - 1; i++) {
      const prev = pts[i - 1];
      const curr = pts[i];
      const next = pts[i + 1];

      const dx1 = curr.x - prev.x;
      const dy1 = curr.y - prev.y;
      const len1 = Math.hypot(dx1, dy1);

      const dx2 = next.x - curr.x;
      const dy2 = next.y - curr.y;
      const len2 = Math.hypot(dx2, dy2);

      const r = Math.min(radius, len1 * 0.45, len2 * 0.45);
      if (r < 1) {
        d += ` L ${curr.x} ${curr.y}`;
        continue;
      }
      const p1x = curr.x - (dx1 / len1) * r;
      const p1y = curr.y - (dy1 / len1) * r;
      const p2x = curr.x + (dx2 / len2) * r;
      const p2y = curr.y + (dy2 / len2) * r;
      d += ` L ${p1x.toFixed(1)} ${p1y.toFixed(1)} Q ${curr.x} ${curr.y} ${p2x.toFixed(1)} ${p2y.toFixed(1)}`;
    }
    const last = pts[pts.length - 1];
    d += ` L ${last.x} ${last.y}`;
    return d;
  }

  /**
   * CRITICAL 4-STATE CLASSIFICATION:
   * 1) 'completed'   — tech is in completedTechs (Jade / Emerald Green)
   * 2) 'researching' — tech is currently activeResearch (Bright Gold / Amber + progress bar)
   * 3) 'available'   — uncompleted, non-active, all prerequisites completed AND required building is active (Royal Cyan)
   * 4) 'locked'      — prerequisites unmet or required building inactive/unbuilt (Muted Slate Grey)
   */
  classifyNodeState(techDef, state) {
    if (isTechCompleted(state, techDef.id)) {
      return 'completed';
    }
    const active = getActiveResearchInfo(state, this.techMap);
    if (active && active.techId === techDef.id) {
      return 'researching';
    }
    const prereqsMet = (techDef.prerequisites || []).every((pid) => isTechCompleted(state, pid));
    const buildingActive = hasActiveBuilding(state, techDef.building);
    if (prereqsMet && buildingActive) {
      return 'available';
    }
    return 'locked';
  }

  _handleNodeClick(tech) {
    const state = this._lastState;
    const nodeState = this.classifyNodeState(tech, state);
    const toast = this.callbacks.onToast;
    const tName = getTechName(tech.id, tech, this.config, state);

    if (nodeState === 'completed') {
      if (toast) toast(`이미 편찬·연구 완료된 병서입니다: ${tName}`, false);
      return;
    }
    if (nodeState === 'researching') {
      if (toast) toast(`${tName} 병서 연구가 현재 진행 중입니다.`, false);
      return;
    }
    if (nodeState === 'locked') {
      const bldActive = hasActiveBuilding(state, tech.building);
      const bldName = getBuildingName(tech.building, this.config?.buildings?.[tech.building], this.config, state);
      if (!bldActive) {
        if (toast) toast(`소관 연구 관청(${bldName})이 먼저 건립·가동되어야 합니다.`, true);
      } else {
        if (toast) toast(`선행 병서 연구를 먼저 완료해야 합니다.`, true);
      }
      return;
    }

    // nodeState === 'available'
    const active = getActiveResearchInfo(state, this.techMap);
    if (active && active.techId && active.techId !== tech.id) {
      if (toast) toast(`이미 다른 병서 연구가 진행 중입니다. (동시 최대 1종)`, true);
      return;
    }

    const gold = getResourceAmount(state, 'gold');
    if (state && gold < (tech.cost_gold || 0)) {
      if (toast) toast(`연구 군자금이 부족합니다. (필요 군자금: ${tech.cost_gold}냥)`, true);
      return;
    }

    const cb =
      this.callbacks.onStartResearch ||
      this.callbacks.onResearchTech ||
      this.callbacks.onResearch ||
      this.callbacks.startResearch;

    if (typeof cb === 'function') {
      const res = cb(tech.id);
      if (res === false) {
        if (toast) toast(`${tName} 연구에 착수할 수 없습니다.`, true);
      } else if (toast) {
        toast(`📜 병서 연구 착수: ${tName}`, false);
      }
    }
  }

  open() {
    if (this.isOpen) return;
    this.isOpen = true;
    this.el.classList.add('open');
    if (typeof this.callbacks.onToggleTechModal === 'function') {
      this.callbacks.onToggleTechModal(true);
    }
    if (this._lastState) this.update(this._lastState);
  }

  close() {
    if (!this.isOpen) return;
    this.isOpen = false;
    this.el.classList.remove('open');
    if (this.tooltip) this.tooltip.hide();
    if (typeof this.callbacks.onToggleTechModal === 'function') {
      this.callbacks.onToggleTechModal(false);
    }
  }

  toggle(forceState) {
    const next = typeof forceState === 'boolean' ? forceState : !this.isOpen;
    if (next) this.open();
    else this.close();
    return this.isOpen;
  }

  update(state) {
    this._lastState = state;
    if (!this.isOpen && this._hasRenderedInitial) return;
    this._hasRenderedInitial = true;

    const gold = getResourceAmount(state, 'gold');
    const goldLabel = getResourceLabel('gold', this.config, state);
    this.goldReadout.textContent = `${goldLabel} ${gold}냥`;

    const workshopName = getBuildingName('wood_workshop', this.config?.buildings?.wood_workshop, this.config, state);
    const foundryName = getBuildingName('foundry', this.config?.buildings?.foundry, this.config, state);
    const hasWorkshop = hasActiveBuilding(state, 'wood_workshop');
    const hasFoundry = hasActiveBuilding(state, 'foundry');
    this.pillWorkshop.textContent = hasWorkshop ? `✓ ${workshopName}: 가동 중` : `🔒 ${workshopName}: 미건립`;
    this.pillWorkshop.classList.toggle('facility-online', hasWorkshop);
    this.pillFoundry.textContent = hasFoundry ? `✓ ${foundryName}: 가동 중` : `🔒 ${foundryName}: 미건립`;
    this.pillFoundry.classList.toggle('facility-online', hasFoundry);

    const active = getActiveResearchInfo(state, this.techMap);
    if (active && this.techMap.has(active.techId)) {
      const aTech = this.techMap.get(active.techId);
      const aName = getTechName(aTech.id, aTech, this.config, state);
      const pct = Math.round(active.progressRatio * 100);
      this.activeSummaryEl.textContent = `⚙ 현재 연구 중: ${aName} (${pct}% · 잔여 ${Math.ceil(active.remainingSec)}초)`;
      this.activeSummaryEl.style.color = '#FDE047';
    } else {
      this.activeSummaryEl.textContent = '진행 중인 병서 연구 없음 — 청람색 [▶ 연구 가능] 병서 패를 눌러 연구에 착수하십시오';
      this.activeSummaryEl.style.color = 'var(--hud-text-muted)';
    }

    // Update 11 Tech Cards
    const nodeStateCache = new Map();
    for (const tech of this.techList) {
      const dom = this.nodeDomMap.get(tech.id);
      if (!dom) continue;

      const techTitle = getTechName(tech.id, tech, this.config, state);
      const facilityName = getBuildingName(tech.building, this.config?.buildings?.[tech.building], this.config, state);
      const unlockNames = this._resolveUnlockLabel(tech, state);
      const nameSig = `${techTitle}|${facilityName}|${unlockNames}`;
      if (dom.lastNameSig !== nameSig) {
        dom.lastNameSig = nameSig;
        dom.nameEl.textContent = techTitle;
        dom.facilityEl.textContent = facilityName;
        dom.unlocksEl.textContent = unlockNames;
        dom.unlocksEl.title = `해금: ${unlockNames}`;
      }

      const st = this.classifyNodeState(tech, state);
      nodeStateCache.set(tech.id, st);

      const pct = st === 'researching' && active ? Math.round(active.progressRatio * 100) : 0;
      const affordable = gold >= (tech.cost_gold || 0);
      const stateKey = `${st}|${pct}|${affordable}`;
      if (dom.lastStateKey === stateKey) continue;
      dom.lastStateKey = stateKey;

      dom.card.className = `tech-node state-${st}`;
      dom.costEl.classList.toggle('unaffordable', st !== 'completed' && st !== 'researching' && !affordable);

      if (st === 'completed') {
        dom.progressEl.style.width = '0%';
        dom.statusTextEl.textContent = '✓ 연구 완료';
      } else if (st === 'researching') {
        dom.progressEl.style.width = `${pct}%`;
        dom.statusTextEl.textContent = `⚙ 연구 중 (${pct}%)`;
      } else if (st === 'available') {
        dom.progressEl.style.width = '0%';
        dom.statusTextEl.textContent = '▶ 연구 가능';
      } else {
        dom.progressEl.style.width = '0%';
        dom.statusTextEl.textContent = '🔒 미해금';
      }
    }

    // Update Connector Colors based on prerequisite & destination state
    for (const edge of this.edgeDomList) {
      const srcCompleted = nodeStateCache.get(edge.srcId) === 'completed';
      const dstState = nodeStateCache.get(edge.dstId);

      let stroke = '#4B5563';
      let width = '2.2';
      if (srcCompleted && dstState === 'completed') {
        stroke = '#34D399';
        width = '2.8';
      } else if (srcCompleted && dstState === 'researching') {
        stroke = '#FBBF24';
        width = '2.8';
      } else if (srcCompleted && dstState === 'available') {
        stroke = '#38BDF8';
        width = '2.6';
      } else if (srcCompleted) {
        stroke = '#8C6D3F';
        width = '2.4';
      }

      if (edge.lastStyle !== stroke) {
        edge.lastStyle = stroke;
        edge.path.setAttribute('stroke', stroke);
        edge.path.setAttribute('stroke-width', width);
        edge.startDot.setAttribute('fill', stroke);
        edge.arrow.setAttribute('fill', stroke);
      }
    }
  }

  destroy() {
    if (this.el.parentNode) {
      this.el.parentNode.removeChild(this.el);
    }
  }
}
