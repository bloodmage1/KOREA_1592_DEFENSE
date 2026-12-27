// src/core/audio.js — Procedural Web Audio API 1592 Imjin War (임진왜란) Joseon SFX Synthesizer

export class SoundEngine {
  constructor() {
    this.ctx = null;
    this.muted = false;
    this.masterGain = null;
    this._noiseBuffer = null;
    this._lastPlayedAt = new Map();
    this._minIntervalMs = {
      bow: 55,
      ranger: 55,
      rifle: 45,
      pike_thrust: 45,
      soldier: 45,
      sniper: 80,
      arquebus: 70,
      acid: 70,
      spitter: 70,
      ballista: 75,
      hwacha: 75,
      ballista_tower: 75,
      flame: 90,
      flame_tower: 90,
      pyro_mech: 90,
      wave_warning: 600,
      warning: 600,
      war_drum: 600,
      infection: 120,
      death: 60,
      build: 60,
      order: 60,
      ui_click: 30,
    };
  }

  _ensureContext() {
    if (this.muted) return false;
    if (!this.ctx) {
      const AudioCtx =
        typeof window !== 'undefined' && (window.AudioContext || window.webkitAudioContext);
      if (!AudioCtx) return false;
      try {
        this.ctx = new AudioCtx();
        this.masterGain = this.ctx.createGain();
        this.masterGain.gain.value = 0.24;
        this.masterGain.connect(this.ctx.destination);
        this._buildNoiseBuffer();
      } catch (_err) {
        return false;
      }
    }
    if (this.ctx.state === 'suspended') {
      this.ctx.resume().catch(() => {});
    }
    return this.ctx.state === 'running';
  }

  _buildNoiseBuffer() {
    if (!this.ctx) return;
    const sampleRate = this.ctx.sampleRate;
    const length = Math.floor(sampleRate * 1.0);
    const buffer = this.ctx.createBuffer(1, length, sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < length; i++) {
      data[i] = Math.random() * 2 - 1;
    }
    this._noiseBuffer = buffer;
  }

  unlock() {
    this._ensureContext();
  }

  setMuted(val) {
    this.muted = Boolean(val);
    if (this.masterGain && this.ctx) {
      this.masterGain.gain.setValueAtTime(this.muted ? 0 : 0.24, this.ctx.currentTime);
    }
  }

  drainStateEvents(state) {
    if (!state || !Array.isArray(state.audioEvents) || state.audioEvents.length === 0) return;
    const events = state.audioEvents.splice(0, state.audioEvents.length);
    for (const ev of events) {
      const name = typeof ev === 'string' ? ev : ev && ev.type;
      if (name) this.play(name);
    }
  }

  play(type) {
    if (this.muted) return;
    const nowMs = typeof performance !== 'undefined' ? performance.now() : Date.now();
    const minGap = this._minIntervalMs[type] ?? 50;
    const prev = this._lastPlayedAt.get(type) || 0;
    if (nowMs - prev < minGap) return;
    this._lastPlayedAt.set(type, nowMs);

    if (!this._ensureContext()) return;
    const t = this.ctx.currentTime;

    switch (type) {
      // Joseon Gakgung (각궁): taut horn-bow string snap + feathered bamboo arrow whoosh
      case 'bow':
      case 'ranger':
      case 'gakgung':
        this._tone(t, 'triangle', 540, 155, 0.095, 0.24);
        this._tone(t, 'sine', 1280, 360, 0.038, 0.14);
        this._filteredNoise(t + 0.008, 'bandpass', 1550, 0.09, 0.16, 2750, 2.4);
        break;

      // Government Pike & Rattan Shield (장창·등패병): sharp forged-iron spear thrust ring + wooden shield thud
      case 'rifle':
      case 'pike_thrust':
      case 'soldier':
      case 'pike':
        // Wooden deungpae (등패) shield brace thud
        this._tone(t, 'triangle', 180, 62, 0.088, 0.30);
        // Forged-iron jangchang (장창) spearhead metallic thrust ring & air cut
        this._tone(t + 0.005, 'triangle', 1520, 960, 0.075, 0.17);
        this._tone(t + 0.008, 'sine', 2380, 1720, 0.055, 0.10);
        this._filteredNoise(t, 'bandpass', 1400, 0.068, 0.21, 2450, 2.2);
        break;

      // Bronze Seungja Chongtong (승자총통): razor-sharp black-powder ignition crack + heavy smoky bronze boom
      case 'sniper':
      case 'chongtong':
        this._filteredNoise(t, 'highpass', 1480, 0.045, 0.46);
        this._tone(t, 'sawtooth', 980, 74, 0.16, 0.38);
        this._tone(t + 0.012, 'sine', 122, 38, 0.24, 0.42);
        this._filteredNoise(t + 0.015, 'lowpass', 480, 0.22, 0.32, 135, 1.4);
        break;

      // Tanegashima Matchlock Arquebus (조총 / 화승총): sharp matchlock crack + smoky musket boom
      case 'arquebus':
      case 'acid':
      case 'spitter':
        this._filteredNoise(t, 'highpass', 1780, 0.04, 0.36);
        this._tone(t, 'sawtooth', 1120, 96, 0.12, 0.28);
        this._tone(t + 0.01, 'sine', 142, 46, 0.17, 0.28);
        this._filteredNoise(t + 0.012, 'bandpass', 740, 0.16, 0.25, 230, 1.5);
        break;

      // Singijeon Hwacha Emplacement (신기전 화차 포루): rapid 3-rocket black-powder fuse hiss-whoosh salvo
      case 'ballista':
      case 'hwacha':
      case 'ballista_tower':
        for (let r = 0; r < 3; r++) {
          const rt = t + r * 0.042;
          const gainScale = 1 - r * 0.14;
          this._tone(rt, 'triangle', 330 + r * 35, 115, 0.065, 0.20 * gainScale);
          this._filteredNoise(rt, 'bandpass', 920 + r * 140, 0.15, 0.26 * gainScale, 2950, 3.2);
          this._tone(rt + 0.012, 'sine', 760 + r * 90, 1480 + r * 110, 0.12, 0.08 * gainScale);
        }
        break;

      // Maenghwayu Naphtha Flame Tube (맹화유 화통): pressurized bronze nozzle thump + roaring naphtha flame jet
      case 'flame':
      case 'flame_tower':
      case 'pyro_mech':
        this._tone(t, 'sine', 118, 46, 0.14, 0.22);
        this._filteredNoise(t, 'lowpass', 430, 0.28, 0.30, 980, 1.2);
        this._filteredNoise(t + 0.015, 'bandpass', 660, 0.25, 0.24, 1380, 1.8);
        break;

      // Joseon Fortress Wave Warning: deep leather war-drum (대북) double-thump + resonant brass gong (징)
      case 'wave_warning':
      case 'warning':
      case 'war_drum': {
        // Double thump on Daebuk (대북) leather barrel war-drum
        for (let d = 0; d < 2; d++) {
          const dt = t + d * 0.23;
          const accent = d === 0 ? 0.9 : 1.0;
          this._tone(dt, 'sine', 108, 42, 0.32, 0.46 * accent);
          this._tone(dt, 'triangle', 205, 64, 0.09, 0.26 * accent);
          this._filteredNoise(dt, 'lowpass', 340, 0.065, 0.20 * accent, 120, 1.1);
        }
        // Resonant Korean brass Jing (징) strike following drumbeat
        const gt = t + 0.46;
        this._tone(gt, 'sine', 196, 191, 0.92, 0.28);
        this._tone(gt, 'triangle', 295, 288, 0.78, 0.17);
        this._tone(gt + 0.006, 'sine', 478, 468, 0.62, 0.11);
        this._tone(gt + 0.01, 'sine', 626, 612, 0.48, 0.07);
        this._filteredNoise(gt, 'bandpass', 1180, 0.42, 0.12, 640, 3.8);
        break;
      }

      // Building razed / Wae pillage arson crash
      case 'infection':
        this._tone(t, 'sawtooth', 195, 72, 0.38, 0.32);
        this._tone(t + 0.03, 'triangle', 248, 86, 0.36, 0.28);
        this._filteredNoise(t, 'lowpass', 620, 0.34, 0.30, 220, 1.3);
        break;

      case 'death':
        this._tone(t, 'triangle', 155, 46, 0.16, 0.22);
        this._filteredNoise(t, 'lowpass', 420, 0.09, 0.12);
        break;

      // Joseon timber joinery mallet tap + granite masonry chisel clink
      case 'build':
        this._tone(t, 'triangle', 280, 130, 0.075, 0.24);
        this._tone(t + 0.045, 'sine', 1180, 1120, 0.11, 0.20);
        this._filteredNoise(t + 0.02, 'highpass', 2200, 0.08, 0.14);
        break;

      // Command baton / military horn cue
      case 'order':
        this._tone(t, 'triangle', 580, 660, 0.055, 0.18);
        this._tone(t + 0.055, 'triangle', 780, 860, 0.07, 0.18);
        break;

      case 'ui_click':
      default:
        this._tone(t, 'sine', 1040, 720, 0.035, 0.16);
        break;
    }
  }

  _tone(startTime, waveType, freqStart, freqEnd, duration, gainPeak) {
    if (!this.ctx || !this.masterGain) return;
    const osc = this.ctx.createOscillator();
    const gain = this.ctx.createGain();
    osc.type = waveType;
    osc.frequency.setValueAtTime(Math.max(20, freqStart), startTime);
    osc.frequency.exponentialRampToValueAtTime(Math.max(20, freqEnd), startTime + duration);

    gain.gain.setValueAtTime(0.0001, startTime);
    gain.gain.linearRampToValueAtTime(gainPeak, startTime + Math.min(0.01, duration * 0.25));
    gain.gain.exponentialRampToValueAtTime(0.0001, startTime + duration);

    osc.connect(gain);
    gain.connect(this.masterGain);
    osc.start(startTime);
    osc.stop(startTime + duration + 0.01);
  }

  _filteredNoise(
    startTime,
    filterType,
    freqStart,
    duration,
    gainPeak,
    freqEnd = null,
    filterQ = 1.0
  ) {
    if (!this.ctx || !this.masterGain || !this._noiseBuffer) return;
    const src = this.ctx.createBufferSource();
    src.buffer = this._noiseBuffer;

    const filter = this.ctx.createBiquadFilter();
    filter.type = filterType;
    filter.Q.setValueAtTime(Math.max(0.1, filterQ), startTime);
    filter.frequency.setValueAtTime(freqStart, startTime);
    if (freqEnd) {
      filter.frequency.exponentialRampToValueAtTime(Math.max(40, freqEnd), startTime + duration);
    }

    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(0.0001, startTime);
    gain.gain.linearRampToValueAtTime(gainPeak, startTime + Math.min(0.015, duration * 0.2));
    gain.gain.exponentialRampToValueAtTime(0.0001, startTime + duration);

    src.connect(filter);
    filter.connect(gain);
    gain.connect(this.masterGain);
    src.start(startTime);
    src.stop(startTime + duration + 0.01);
  }
}
