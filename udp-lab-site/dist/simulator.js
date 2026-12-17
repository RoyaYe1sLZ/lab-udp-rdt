(function () {
  'use strict';

  const TOTAL = 24;
  const RTO = 300;
  const ATTEMPTS = 30;
  const QUEUE = 8;
  const BYTES = { START: 49, START_ACK: 45, DATA: 1245, ACK: 61, FIN: 41, FIN_ACK: 41 };

  function seededRandom(seed) {
    let value = seed >>> 0;
    return () => {
      value = (Math.imul(value, 1664525) + 1013904223) >>> 0;
      return value / 4294967296;
    };
  }

  class Transfer {
    constructor(options) {
      this.options = options;
      this.time = 0;
      this.total = TOTAL;
      this.phase = 'idle';
      this.events = [];
      this.log = [];
      this.cue = { kind: 'ready' };
      this.seenCues = new Set();
      this.visuals = [];
      this.pending = new Map();
      this.buffer = new Set();
      this.sendBase = 0;
      this.next = 0;
      this.received = 0;
      this.credit = 0;
      this.ackVersion = 0;
      this.lastAck = 0;
      this.retries = 0;
      this.losses = { random: 0, queue: 0, forced: 0 };
      this.forcedDrop = options.forceFirst;
      this.receiverReady = false;
      this.directions = {
        forward: { queue: [], random: seededRandom(optionSeed(options)) },
        reverse: { queue: [], random: seededRandom(optionSeed(options) ^ 0x9e3779b9) },
      };
      this.logEvent('就绪。可以播放或单步执行。');
    }

    logEvent(text, type = '') {
      this.log.unshift({ at: this.time, text, type });
      if (this.log.length > 100) this.log.pop();
    }

    explain(kind, details = {}) {
      if (this.seenCues.has(kind)) return;
      this.seenCues.add(kind);
      this.cue = { kind, ...details };
    }

    schedule(at, action) {
      const event = { at, action };
      const index = this.events.findIndex(other => other.at > at);
      if (index === -1) this.events.push(event);
      else this.events.splice(index, 0, event);
    }

    start() {
      if (this.phase !== 'idle') return;
      this.phase = 'start';
      this.explain('start');
      this.control('START', 'start', 1);
    }

    step() {
      if (!this.active) return;
      const event = this.events.shift();
      if (!event) return;
      this.time = event.at;
      event.action();
    }

    advance(time, stopAtCue = false) {
      const cue = this.cue;
      while (this.active && this.events[0] && this.events[0].at <= time) {
        this.step();
        if (stopAtCue && this.cue !== cue) break;
      }
      if (this.active && (!stopAtCue || this.cue === cue)) this.time = time;
      this.visuals = this.visuals.filter(packet => packet.hide >= this.time);
    }

    get active() {
      return ['start', 'data', 'finish'].includes(this.phase);
    }

    get rwnd() {
      return Math.min(this.options.receiveWindow - this.buffer.size, TOTAL - this.received);
    }

    control(kind, phase, attempt) {
      if (this.phase !== phase) return;
      if (attempt > ATTEMPTS) {
        this.fail(kind);
        return;
      }
      this.logEvent(`${attempt > 1 ? '重发' : '发送'} ${kind}`, attempt > 1 ? 'retry' : '');
      this.send({ kind, retry: attempt > 1 });
      this.schedule(this.time + RTO, () => this.control(kind, phase, attempt + 1));
    }

    send(packet, direction = 'forward') {
      const channel = this.directions[direction];
      while (channel.queue.length && channel.queue[0] <= this.time) channel.queue.shift();
      const accepted = channel.queue.length < QUEUE;
      const lineEnd = Math.max(this.time, channel.queue.at(-1) ?? this.time) + BYTES[packet.kind] * 8 / 10000;
      let cause = '';
      if (!accepted) {
        cause = 'queue';
      } else {
        channel.queue.push(lineEnd);
        if (this.forcedDrop && packet.kind === 'DATA' && packet.seq === 0) {
          this.forcedDrop = false;
          cause = 'forced';
        } else if (channel.random() < this.options.loss / 100) {
          cause = 'random';
        }
      }

      const end = cause ? Math.max(this.time, accepted ? lineEnd : this.time) : lineEnd + this.options.delay;
      this.visuals.push({
        ...packet, direction, cause, start: this.time, end,
        hide: cause ? end + 24 : end,
      });
      if (cause) {
        this.schedule(end, () => {
          this.losses[cause] += 1;
          const label = packet.kind + (packet.seq === undefined ? '' : ' ' + packet.seq);
          const reasons = { queue: '队列满', forced: '场景设定', random: '随机丢包' };
          this.logEvent(`${label} 丢失（${reasons[cause]}）`, 'loss');
          this.explain(this.phase === 'data' ? 'loss' : 'control-loss', {
            label, reason: reasons[cause], phase: this.phase,
          });
        });
      } else {
        this.schedule(end, () => this.deliver(packet));
      }
    }

    deliver(packet) {
      switch (packet.kind) {
        case 'START':
          this.receiverReady = true;
          this.send({ kind: 'START_ACK', credit: this.rwnd }, 'reverse');
          break;
        case 'START_ACK':
          if (this.phase === 'start') {
            this.phase = 'data';
            this.credit = packet.credit;
            this.logEvent(`握手完成，初始接收窗口 ${this.credit} 包`);
            this.explain('handshake', { credit: this.credit });
            this.fillWindow();
          }
          break;
        case 'DATA':
          if (this.receiverReady && this.phase !== 'complete') this.receiveData(packet.seq);
          break;
        case 'ACK':
          if (this.phase === 'data') this.receiveAck(packet);
          break;
        case 'FIN':
          if (this.received === TOTAL) this.send({ kind: 'FIN_ACK' }, 'reverse');
          break;
        case 'FIN_ACK':
          if (this.phase === 'finish') {
            this.phase = 'complete';
            this.logEvent('FIN 已确认，24 个分片按序交付。', 'success');
            this.explain('complete');
          }
          break;
      }
    }

    fillWindow() {
      const limit = Math.min(TOTAL, this.sendBase + this.options.sendWindow, this.sendBase + this.credit);
      while (this.next < limit) this.sendData(this.next++, 1);
    }

    sendData(seq, attempt) {
      if (attempt > ATTEMPTS) {
        this.fail(`DATA ${seq}`);
        return;
      }
      if (attempt > 1) {
        this.retries += 1;
        this.logEvent(`DATA ${seq} 超时，选择重传`, 'retry');
        this.explain('retry', { seq });
      }
      this.pending.set(seq, attempt);
      this.send({ kind: 'DATA', seq, retry: attempt > 1 });
      this.schedule(this.time + RTO, () => {
        if (this.phase === 'data' && this.pending.get(seq) === attempt) this.sendData(seq, attempt + 1);
      });
    }

    receiveData(seq) {
      let confirmed = null;
      const before = this.rwnd;
      if (seq < this.received || this.buffer.has(seq)) {
        confirmed = seq;
        this.logEvent(`重复 DATA ${seq}，再次回复 ACK`);
      } else if (seq < this.received + this.options.receiveWindow) {
        confirmed = seq;
        this.buffer.add(seq);
        if (seq !== this.received) {
          this.logEvent(`DATA ${seq} 提前到达，暂存等待 SEQ ${this.received}`);
          this.explain('buffer', { seq, next: this.received, credit: this.rwnd });
        }
        while (this.buffer.delete(this.received)) this.received += 1;
        if (this.rwnd > before) {
          this.logEvent(`缺口补齐，接收窗口恢复到 ${this.rwnd} 包`, 'success');
          this.explain('recovery', { credit: this.rwnd });
        }
      }
      this.send({ kind: 'ACK', seq: confirmed ?? undefined,
        base: this.received, credit: this.rwnd, version: ++this.ackVersion }, 'reverse');
    }

    receiveAck(ack) {
      if (ack.version > this.lastAck && ack.base >= this.sendBase) {
        for (let seq = this.sendBase; seq < ack.base; seq++) this.pending.delete(seq);
        const moved = ack.base > this.sendBase;
        this.sendBase = ack.base;
        this.credit = ack.credit;
        this.lastAck = ack.version;
        if (moved) this.logEvent(`累计 ACK 推进到 ${ack.base}，通告窗口 ${ack.credit} 包`);
        if (moved && this.sendBase < TOTAL) this.explain('ack', { base: ack.base, credit: ack.credit });
      }
      if (ack.seq !== undefined) this.pending.delete(ack.seq);
      if (this.sendBase === TOTAL) {
        this.phase = 'finish';
        this.explain('finish');
        this.control('FIN', 'finish', 1);
      } else {
        this.fillWindow();
      }
    }

    fail(label) {
      this.phase = 'failed';
      this.logEvent(`${label} 达到重试上限`, 'loss');
      this.explain('failed', { label });
    }
  }

  function optionSeed(options) {
    return options.seed ?? 7;
  }

  globalThis.UDPTransfer = Transfer;
}());
