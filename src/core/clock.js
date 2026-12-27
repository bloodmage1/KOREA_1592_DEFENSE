// src/core/clock.js — Deterministic 60Hz Fixed-Timestep Simulation Clock

export class GameClock {
  constructor(config = null) {
    const wc = (config && config.world_config) || {};
    const fps = wc.fps || 60;
    this.fps = fps;
    this.dt = 1 / fps;
    this.secondsPerHour = wc.seconds_per_ingame_hour || 2.0;
    this.hoursPerDay = wc.hours_per_day || 24;
    this.economyTickHours = wc.economy_tick_hours || 8;

    this.day = 1;
    this.hour = 0;
    this.totalHours = 0;
    this.ingameTimeElapsed = 0;
    this.isPaused = false;
    this.economyTickCount = 0;

    this._rawElapsed = 0;
    this._econAccumulator = 0;
    this._secondAccumulator = 0;
  }

  setDayHour(day, hour) {
    const safeDay = Math.max(1, Math.floor(Number(day) || 1));
    const safeHour = Math.max(0, Number(hour) || 0);
    this.day = safeDay;
    this.hour = safeHour % this.hoursPerDay;
    if (safeHour >= this.hoursPerDay) {
      const extraDays = Math.floor(safeHour / this.hoursPerDay);
      this.day += extraDays;
    }
    this.totalHours = (this.day - 1) * this.hoursPerDay + this.hour;
    this._rawElapsed = this.totalHours * this.secondsPerHour;
    this.ingameTimeElapsed = this._rawElapsed;

    const econIntervalSec = this.economyTickHours * this.secondsPerHour;
    this._econAccumulator = this._rawElapsed % econIntervalSec;
    this._secondAccumulator = this._rawElapsed % 1.0;
  }

  tick(dt = this.dt) {
    if (this.isPaused || dt <= 0) {
      return {
        simDt: 0,
        economyTicked: false,
        secondTicked: false,
      };
    }

    const simDt = dt;
    this._rawElapsed += simDt;

    // Snap floating-point drift on exact 60Hz ticks (e.g., 960 * (1/60) === 16.0)
    const snappedTicks = Math.round(this._rawElapsed * this.fps);
    if (Math.abs(this._rawElapsed - snappedTicks / this.fps) < 1e-6) {
      this.ingameTimeElapsed = snappedTicks / this.fps;
    } else {
      this.ingameTimeElapsed = this._rawElapsed;
    }

    this.totalHours = this.ingameTimeElapsed / this.secondsPerHour;
    this.day = Math.floor((this.totalHours + 1e-9) / this.hoursPerDay) + 1;
    this.hour = Math.max(0, this.totalHours - (this.day - 1) * this.hoursPerDay);
    if (this.hour >= this.hoursPerDay - 1e-7) {
      this.hour = 0;
    }

    let economyTicked = false;
    let secondTicked = false;

    const econIntervalSec = this.economyTickHours * this.secondsPerHour;
    this._econAccumulator += simDt;
    if (this._econAccumulator + 1e-6 >= econIntervalSec) {
      this._econAccumulator -= econIntervalSec;
      if (this._econAccumulator < 0) this._econAccumulator = 0;
      this.economyTickCount += 1;
      economyTicked = true;
    }

    this._secondAccumulator += simDt;
    if (this._secondAccumulator + 1e-6 >= 1.0) {
      this._secondAccumulator -= 1.0;
      if (this._secondAccumulator < 0) this._secondAccumulator = 0;
      secondTicked = true;
    }

    return {
      simDt,
      economyTicked,
      secondTicked,
    };
  }
}
