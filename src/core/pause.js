// src/core/pause.js — Tactical Pause & Immediate Command Execution Controller

export class PauseController {
  constructor(state = null) {
    this.state = state;
    this.commandHistory = [];
  }

  _resolveState(maybeState) {
    if (maybeState && typeof maybeState === 'object' && maybeState.clock) {
      return maybeState;
    }
    return this.state;
  }

  togglePause(state = this.state) {
    const st = this._resolveState(state);
    if (!st || !st.clock) return false;
    st.clock.isPaused = !st.clock.isPaused;
    return st.clock.isPaused;
  }

  setPaused(stateOrVal, maybeVal) {
    let st = this.state;
    let val = false;
    if (typeof stateOrVal === 'boolean') {
      val = stateOrVal;
    } else {
      st = this._resolveState(stateOrVal);
      val = Boolean(maybeVal);
    }
    if (!st || !st.clock) return false;
    st.clock.isPaused = val;
    return st.clock.isPaused;
  }

  enqueueCommand(stateOrCmd, maybeCmd) {
    let st = this.state;
    let cmd = null;
    if (maybeCmd !== undefined) {
      st = this._resolveState(stateOrCmd);
      cmd = maybeCmd;
    } else {
      cmd = stateOrCmd;
    }
    if (!st || !cmd || !cmd.type) return false;

    this.commandHistory.push({
      type: cmd.type,
      paused: Boolean(st.clock && st.clock.isPaused),
      ingameTime: st.clock ? st.clock.ingameTimeElapsed : 0,
      payload: cmd,
    });

    // Execute immediately even while Tactical Pause is active (SPEC.md §1.5 & G-02)
    switch (cmd.type) {
      case 'place_building': {
        const typeId = cmd.typeId || cmd.buildingType || cmd.buildingId;
        const tx = Math.floor(Number(cmd.tx ?? cmd.x));
        const tz = Math.floor(Number(cmd.tz ?? cmd.z));
        if (typeId === 'raise_dondae') {
          return st.raiseDondae(tx, tz, cmd.w || 2, cmd.h || 2);
        }
        if (typeId === 'build_ramp') {
          return st.placePlayerRamp(tx, tz, cmd.slopeDir || null);
        }
        return st.placeBuilding(typeId, tx, tz, Boolean(cmd.instant));
      }

      case 'raise_dondae': {
        const tx = Math.floor(Number(cmd.tx ?? cmd.x));
        const tz = Math.floor(Number(cmd.tz ?? cmd.z));
        return st.raiseDondae(tx, tz, cmd.w || 2, cmd.h || 2);
      }

      case 'build_ramp': {
        const tx = Math.floor(Number(cmd.tx ?? cmd.x));
        const tz = Math.floor(Number(cmd.tz ?? cmd.z));
        return st.placePlayerRamp(tx, tz, cmd.slopeDir || null);
      }

      case 'move_units':
      case 'attack_move': {
        const ids = cmd.unitIds
          ? Array.from(cmd.unitIds)
          : Array.from(st.selectedUnitIds || []);
        const destX = Number(cmd.x ?? cmd.tx);
        const destZ = Number(cmd.z ?? cmd.tz);
        if (!Number.isFinite(destX) || !Number.isFinite(destZ) || ids.length === 0) {
          return false;
        }
        const isAttackMove = cmd.type === 'attack_move' || Boolean(cmd.attackMove);
        const count = ids.length;
        const cols = Math.ceil(Math.sqrt(count));
        const spacing = 1.05;
        const baseTx = Math.floor(destX);
        const baseTz = Math.floor(destZ);
        const baseTier =
          typeof st._tileElevationTier === 'function' && st.inBounds(baseTx, baseTz)
            ? st._tileElevationTier(st.getTerrain(baseTx, baseTz))
            : null;
        const assignedSlots = [];
        let moved = 0;

        ids.forEach((uid, idx) => {
          const u = st.findUnitById(uid);
          if (!u || u.side !== 'friendly' || u.hp <= 0) return;
          let ox = 0;
          let oz = 0;
          if (count > 1) {
            const col = idx % cols;
            const row = Math.floor(idx / cols);
            ox = (col - (cols - 1) * 0.5) * spacing;
            oz = (row - (Math.ceil(count / cols) - 1) * 0.5) * spacing;
          }
          let tx = Math.max(0.5, Math.min(st.gridWidth - 0.5, destX + ox));
          let tz = Math.max(0.5, Math.min(st.gridHeight - 0.5, destZ + oz));

          const isSlotFreeAndWalkable = (candX, candZ) => {
            const ctx = Math.floor(candX);
            const ctz = Math.floor(candZ);
            if (!st.isWalkableTile(ctx, ctz)) return false;
            if (baseTier !== null && typeof st._tileElevationTier === 'function') {
              const tCode = st.getTerrain(ctx, ctz);
              if (tCode !== 8 && tCode !== 10 && st._tileElevationTier(tCode) !== baseTier) {
                return false;
              }
            }
            for (let s = 0; s < assignedSlots.length; s++) {
              if (Math.hypot(assignedSlots[s].x - candX, assignedSlots[s].z - candZ) < 0.85) {
                return false;
              }
            }
            return true;
          };

          // Spiral search for a distinct walkable personal-space slot if formation offset hits a wall or cliff
          if (!isSlotFreeAndWalkable(tx, tz)) {
            let found = false;
            for (let ring = 1; ring <= 4 && !found; ring++) {
              const steps = ring * 8;
              for (let k = 0; k < steps; k++) {
                const ang = ((k / steps) * Math.PI * 2) + idx * 0.35;
                const candX = Math.max(0.5, Math.min(st.gridWidth - 0.5, destX + Math.cos(ang) * ring * 0.95));
                const candZ = Math.max(0.5, Math.min(st.gridHeight - 0.5, destZ + Math.sin(ang) * ring * 0.95));
                if (isSlotFreeAndWalkable(candX, candZ)) {
                  tx = candX;
                  tz = candZ;
                  found = true;
                  break;
                }
              }
            }
            if (!found) {
              tx = Math.max(0.5, Math.min(st.gridWidth - 0.5, destX));
              tz = Math.max(0.5, Math.min(st.gridHeight - 0.5, destZ));
            }
          }

          assignedSlots.push({ x: tx, z: tz });
          u.order = isAttackMove ? 'ATTACK_MOVE' : 'MOVE';
          u.state = 'MOVING';
          u.targetX = tx;
          u.targetZ = tz;
          u.targetId = null;
          u.waypoints = null;
          moved++;
        });

        if (moved > 0) {
          st.audioEvents.push({ type: 'order', x: destX, z: destZ });
        }
        return moved > 0;
      }

      case 'attack_target': {
        const ids = cmd.unitIds
          ? Array.from(cmd.unitIds)
          : Array.from(st.selectedUnitIds || []);
        const targetId = cmd.targetId;
        const target = st.findUnitById(targetId) || st.findBuildingById(targetId);
        if (!target || ids.length === 0) return false;
        let ordered = 0;
        for (const uid of ids) {
          const u = st.findUnitById(uid);
          if (!u || u.side !== 'friendly' || u.hp <= 0) continue;
          u.order = 'ATTACK';
          u.state = 'ATTACKING';
          u.targetId = targetId;
          u.targetX = target.cx ?? target.x;
          u.targetZ = target.cz ?? target.z;
          u.waypoints = null;
          ordered++;
        }
        if (ordered > 0) {
          st.audioEvents.push({ type: 'order', x: target.cx ?? target.x, z: target.cz ?? target.z });
        }
        return ordered > 0;
      }

      case 'start_research': {
        return st.startResearch(cmd.techId);
      }

      case 'train_unit': {
        return st.trainUnit(cmd.buildingId, cmd.unitId || cmd.unitType);
      }

      case 'demolish_building': {
        return st.demolishBuilding(cmd.buildingId ?? cmd.id);
      }

      case 'upgrade_building': {
        return st.upgradeBuilding(cmd.buildingId ?? cmd.id);
      }

      default:
        return false;
    }
  }
}
