(function () {
  'use strict';

  const get = id => document.getElementById(id);
  const setText = (id, value) => { if (get(id).textContent !== String(value)) get(id).textContent = value; };
  const number = (value, places = 2) => Number(value).toFixed(places);
  const group = new Intl.NumberFormat('zh-CN');
  const { summary, example } = globalThis.UDP_LAB_DATA;

  function element(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (className) node.className = className;
    return node;
  }

  setText('hero-rate', number(example.goodput_mbps));
  get('hero-bar').style.width = (100 * example.goodput_mbps / example.rate_mbps) + '%';
  setText('md5', example.source_md5);
  const demo = [
    ['数据阶段耗时', number(example.data_seconds) + ' 秒'],
    ['数据分片重传', group.format(example.data_retransmissions) + ' 次'],
    ['距链路上限', number(example.gap_mbps) + ' Mbps'],
  ];
  get('example-metrics').replaceChildren(...demo.map(([label, value]) => {
    const node = element('div');
    node.append(element('dt', label), element('dd', value));
    return node;
  }));

  const settings = { delay: get('sim-delay'), loss: get('sim-loss'), sendWindow: get('sim-window'), receiveWindow: get('sim-receive') };
  const presetOptions = {
    loss: { delay: 20, loss: 5, sendWindow: 8, receiveWindow: 8, forceFirst: true,
      description: '固定丢弃首个 DATA，观察乱序缓存和超时重传。' },
    clean: { delay: 5, loss: 0, sendWindow: 8, receiveWindow: 16, forceFirst: false,
      description: '观察无丢包时窗口如何随累计 ACK 持续推进。' },
    queue: { delay: 20, loss: 0, sendWindow: 16, receiveWindow: 16, forceFirst: false,
      description: '16 包发送窗口遇到 8 包链路队列，观察突发分片溢出。' },
  };
  const phaseNames = { idle: '就绪', start: '建立会话', data: '发送数据', finish: '等待 FIN_ACK', complete: '传输完成', failed: '重试已耗尽' };
  const packetLayer = get('packets');
  const visible = new Map();
  const segmentNodes = Array.from({ length: 24 }, (_, index) => element('span', index, 'segment'));
  get('segments').append(...segmentNodes);
  let preset = 'loss';
  let model;
  let playing = false;
  let frame = 0;
  let stamp = null;
  let lastLog;
  let shownCue;
  let lessonStage = 0;
  let holdRemaining = 0;
  const guideHolds = get('guide-holds');
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const lessons = {
    ready: () => [0, '拓扑就绪', 'h2 发送文件，r1 模拟 10 Mbps 弱网链路，h1 按序接收。先播放或单步建立会话。'],
    start: () => [0, 'h2 发出 START', 'START 携带文件长度。h1 准备接收并用 START_ACK 通告初始窗口。'],
    handshake: ({ credit }) => [1, '握手完成，开始发送分片', `h1 通告初始窗口 ${credit} 包。h2 用 SEQ 编号，并在窗口允许时连续发出 DATA。`],
    ack: ({ base, credit }) => [1, 'ACK 推进发送窗口', `接收端下一个期望的 SEQ 是 ${base}，通告窗口为 ${credit} 包。发送端可以继续发送新分片。`],
    loss: ({ label, reason }) => [2, `${label} 丢失`, `此次丢包来自${reason}。接下来看后续分片能否提前到达，以及发送端何时重传。`],
    'control-loss': ({ label, reason, phase }) => [phase === 'start' ? 0 : 3, `${label} 丢失`, `此次丢包来自${reason}。控制报文会在确认超时后重试。`],
    buffer: ({ seq, next, credit }) => [2, `SEQ ${seq} 提前到达`, `h1 缓存这个分片，继续等待 SEQ ${next}。当前通告窗口缩到 ${credit} 包。`],
    retry: ({ seq }) => [2, `h2 重传 DATA ${seq}`, '等待 300 ms 仍未收到确认，h2 选择重传这个分片。'],
    recovery: ({ credit }) => [2, '缺口补齐，接收窗口恢复', `h1 将连续分片按序交付并释放缓存，通告窗口恢复到 ${credit} 包。`],
    finish: () => [3, 'h2 发出 FIN', '所有 DATA 已确认。h1 核对文件长度并回复 FIN_ACK，结束这次传输。'],
    complete: () => [3, '24 个分片已按序交付', '教学仿真到此结束。实测演示用 md5sum 和 cmp 核对了 10 MiB 收发文件。'],
    failed: ({ label }) => [3, '重试次数已用尽', `${label} 仍未得到确认，当前传输退出。`],
  };

  function renderLesson() {
    if (shownCue === model.cue) return;
    shownCue = model.cue;
    const [stage, title, detail] = lessons[shownCue.kind](shownCue);
    lessonStage = Math.max(lessonStage, stage);
    setText('lesson-title', title);
    setText('lesson-text', detail);
    [...get('lesson-steps').children].forEach((item, index) => {
      if (index === lessonStage) item.setAttribute('aria-current', 'step');
      else item.removeAttribute('aria-current');
    });
  }

  function cueHold() {
    if (!guideHolds.checked) return 0;
    if (model.cue.kind === 'start') return 850;
    return 1550;
  }

  function refreshButtons() {
    const ended = ['complete', 'failed'].includes(model.phase);
    const play = get('play');
    play.disabled = ended;
    play.replaceChildren(element('span', playing ? 'Ⅱ' : '▶'), document.createTextNode(playing ? ' 暂停' : ' 播放'));
    play.firstChild.setAttribute('aria-hidden', 'true');
    get('step').disabled = playing || ended;
    setText('phase', phaseNames[model.phase]);
    get('phase').dataset.phase = model.phase;
  }

  function renderPackets() {
    const show = model.visuals.filter(packet => packet.start <= model.time && packet.hide >= model.time);
    const active = new Set(show);
    for (const [packet, node] of visible) {
      if (!active.has(packet)) {
        node.remove();
        visible.delete(packet);
      }
    }
    for (const packet of show) {
      const progress = Math.min(1, (model.time - packet.start) / Math.max(.05, packet.end - packet.start));
      const isLost = Boolean(packet.cause) && (progress >= 1 || packet.start === packet.end);
      const kind = packet.kind;
      const forward = packet.direction === 'forward';
      let node = visible.get(packet);
      if (!node) {
        node = element('span', undefined, 'packet');
        packetLayer.append(node);
        visible.set(packet, node);
      }
      node.className = 'packet' + (isLost ? ' loss' : packet.retry ? ' retry' : forward ? '' : ' ack');
      node.textContent = isLost ? (kind === 'DATA' ? 'D' + packet.seq + ' 丢失' : kind + ' 丢失')
        : kind === 'DATA' ? 'D' + packet.seq : kind;
      const from = forward ? 19 : 81;
      const to = packet.cause ? 50 : forward ? 81 : 19;
      const position = isLost ? 50 : reduceMotion.matches ? to : from + (to - from) * progress;
      node.style.left = position + '%';
      node.style.top = (forward ? 65 - ((packet.seq ?? 0) % 3) * 9 : 84 + ((packet.seq ?? 0) % 3) * 8) + 'px';
      node.style.opacity = isLost ? String(.92 - .55 * (model.time - packet.end) / 24) : '1';
    }
  }

  function render() {
    setText('delivered', model.received + ' / ' + model.total);
    setText('drops', Object.values(model.losses).reduce((total, value) => total + value, 0));
    setText('retries', model.retries);
    setText('credit', model.rwnd + ' 包');
    setText('clock', Math.floor(model.time) + ' ms');
    renderLesson();
    if (get('phase').dataset.phase !== model.phase) refreshButtons();
    segmentNodes.forEach((node, index) => {
      const delivered = index < model.received;
      const buffered = model.buffer.has(index);
      const state = delivered ? '已交付' : buffered ? '乱序缓存' : '等待';
      const style = 'segment' + (delivered ? ' ready' : buffered ? ' buffered' : '');
      if (node.className !== style || !node.title) {
        node.className = style;
        node.title = 'SEQ ' + index + ' · ' + state;
        node.setAttribute('aria-label', node.title);
      }
    });
    if (lastLog !== model.log[0]) {
      lastLog = model.log[0];
      get('events').replaceChildren(...model.log.map(item => {
        const line = element('li');
        line.dataset.type = item.type;
        line.append(element('time', Math.floor(item.at) + ' ms'), element('span', item.text, 'event-text'));
        return line;
      }));
      get('events').scrollTop = 0;
    }
    renderPackets();
  }

  function stop() {
    playing = false;
    if (frame) cancelAnimationFrame(frame);
    frame = 0;
    stamp = null;
    if (model) refreshButtons();
  }

  function newTransfer() {
    stop();
    lessonStage = 0;
    holdRemaining = 0;
    const options = Object.fromEntries(Object.entries(settings).map(([name, field]) => [name, Number(field.value)]));
    model = new UDPTransfer({ ...options, forceFirst: preset === 'loss', seed: 7 });
    setText('delay-number', options.delay + ' ms');
    setText('loss-number', options.loss + '%');
    setText('preset-description', presetOptions[preset]?.description ?? '自定义双向链路参数。播放后可查看最新事件。');
    get('presets').querySelectorAll('button').forEach(button => button.setAttribute('aria-pressed', button.dataset.preset === preset));
    refreshButtons();
    render();
  }

  function tick(now) {
    if (!playing) return;
    if (stamp !== null) {
      const elapsed = Math.min(now - stamp, 70);
      if (holdRemaining > 0 && guideHolds.checked) {
        holdRemaining = Math.max(0, holdRemaining - elapsed);
      } else {
        const cue = model.cue;
        const speed = Number(get('speed').value);
        const next = model.events[0]?.at ?? model.time;
        const hasPacket = model.visuals.some(packet => packet.hide > model.time);
        // Cross long idle timer intervals faster while preserving every scheduled event.
        const rate = !hasPacket && next - model.time > 45 ? .24 : .05;
        model.advance(model.time + elapsed * rate * speed, guideHolds.checked);
        if (cue !== model.cue && model.active) holdRemaining = cueHold();
      }
    }
    stamp = now;
    if (!model.active) stop();
    render();
    if (playing) frame = requestAnimationFrame(tick);
  }

  get('play').addEventListener('click', () => {
    if (playing) {
      stop();
      return;
    }
    if (model.phase === 'idle') {
      model.start();
      holdRemaining = cueHold();
    }
    if (!model.active) return;
    playing = true;
    refreshButtons();
    render();
    frame = requestAnimationFrame(tick);
  });
  get('step').addEventListener('click', () => {
    holdRemaining = 0;
    if (model.phase === 'idle') model.start();
    else model.step();
    model.visuals = model.visuals.filter(packet => packet.hide >= model.time);
    render();
  });
  get('reset').addEventListener('click', newTransfer);
  guideHolds.addEventListener('change', () => { if (!guideHolds.checked) holdRemaining = 0; });
  get('presets').addEventListener('click', event => {
    const button = event.target.closest('button[data-preset]');
    if (!button) return;
    preset = button.dataset.preset;
    for (const [key, input] of Object.entries(settings)) input.value = presetOptions[preset][key];
    newTransfer();
  });
  for (const input of Object.values(settings)) {
    input.addEventListener('input', () => {
      preset = null;
      newTransfer();
    });
  }
  newTransfer();

  const lossSeries = [
    { loss: .1, color: '#6541d9', shape: 'circle' },
    { loss: 1, color: '#007761', shape: 'square' },
    { loss: 5, color: '#b63f57', shape: 'triangle' },
  ];
  const windows = [...new Set(summary.map(item => item.send_window))].sort((a, b) => a - b);
  const byCondition = new Map(summary.map(item => [key(item.delay_ms, item.loss_pct, item.send_window), item]));
  const recommendations = new Map(summary.filter(item => item.recommended).map(item => [key(item.delay_ms, item.loss_pct), item.send_window]));
  const chart = get('performance-chart');
  const ctx = chart.getContext('2d');
  const selectedLoss = new Set(lossSeries.map(series => series.loss));
  const windowSelect = get('inspect-window');
  let delay = 5;
  let focusWindow = 128;
  let plotBounds;
  windows.forEach(value => {
    const option = element('option', value);
    option.value = value;
    windowSelect.append(option);
  });
  windowSelect.value = focusWindow;

  function key(...values) {
    return values.join('/');
  }

  function lookup(latency, loss, window) {
    return byCondition.get(key(latency, loss, window));
  }

  for (const series of lossSeries) {
    const label = element('label');
    label.style.setProperty('--series', series.color);
    const checkbox = element('input');
    checkbox.type = 'checkbox';
    checkbox.checked = true;
    checkbox.addEventListener('change', () => {
      if (checkbox.checked) selectedLoss.add(series.loss);
      else selectedLoss.delete(series.loss);
      redraw();
    });
    label.append(checkbox, document.createTextNode(series.loss + '% 丢包'));
    get('chart-losses').append(label);
  }

  function makeShape(shape, x, y) {
    ctx.beginPath();
    if (shape === 'circle') ctx.arc(x, y, 4.1, 0, Math.PI * 2);
    if (shape === 'square') ctx.rect(x - 3.7, y - 3.7, 7.4, 7.4);
    if (shape === 'triangle') {
      ctx.moveTo(x, y - 4.7);
      ctx.lineTo(x + 4.7, y + 3.7);
      ctx.lineTo(x - 4.7, y + 3.7);
      ctx.closePath();
    }
    ctx.fill();
  }

  function draw() {
    if (!ctx) return;
    const width = chart.clientWidth;
    const height = chart.clientHeight;
    if (!width || !height) return;
    const scale = Math.min(devicePixelRatio || 1, 2);
    chart.width = Math.round(width * scale);
    chart.height = Math.round(height * scale);
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    const left = 37, right = width - 17, top = 30, bottom = height - 33;
    plotBounds = { left, right };
    const x = i => left + (right - left) * i / (windows.length - 1);
    const y = value => bottom - (bottom - top) * value / 10;
    const focused = x(windows.indexOf(focusWindow));
    ctx.fillStyle = '#eee8ff';
    ctx.fillRect(focused - 7, top, 14, bottom - top);
    ctx.font = '12px system-ui, sans-serif';
    ctx.textBaseline = 'middle';
    ctx.textAlign = 'right';
    for (let rate = 0; rate <= 10; rate += 2) {
      const py = y(rate);
      ctx.strokeStyle = rate === 10 ? '#a9a1b8' : '#e6e1ef';
      ctx.lineWidth = 1;
      ctx.setLineDash(rate === 10 ? [5, 5] : []);
      ctx.beginPath();
      ctx.moveTo(left, py);
      ctx.lineTo(right, py);
      ctx.stroke();
      ctx.fillStyle = '#625d75';
      ctx.fillText(String(rate), left - 7, py);
    }
    ctx.setLineDash([]);
    ctx.textAlign = 'left';
    ctx.fillText('Mbps', left, 11);
    ctx.textAlign = 'center';
    windows.forEach((size, index) => {
      ctx.fillStyle = size === focusWindow ? '#4c2ac3' : '#625d75';
      ctx.fillText(String(size), x(index), bottom + 15);
    });
    if (selectedLoss.size === 0) {
      ctx.fillStyle = '#625d75';
      ctx.fillText('请选择至少一条丢包曲线', (left + right) / 2, (top + bottom) / 2);
    }

    for (const series of lossSeries.filter(item => selectedLoss.has(item.loss))) {
      const points = windows.map(value => lookup(delay, series.loss, value));
      ctx.beginPath();
      points.forEach((point, i) => i ? ctx.lineTo(x(i), y(point.mean_goodput_mbps)) : ctx.moveTo(x(i), y(point.mean_goodput_mbps)));
      ctx.strokeStyle = series.color;
      ctx.lineWidth = 2.2;
      ctx.stroke();
      ctx.fillStyle = series.color;
      points.forEach((point, i) => {
        const px = x(i), py = y(point.mean_goodput_mbps);
        if (get('show-error').checked) {
          const lo = y(point.mean_goodput_mbps - point.stdev_mbps);
          const hi = y(point.mean_goodput_mbps + point.stdev_mbps);
          ctx.globalAlpha = .55;
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(px, lo); ctx.lineTo(px, hi);
          ctx.moveTo(px - 3, lo); ctx.lineTo(px + 3, lo);
          ctx.moveTo(px - 3, hi); ctx.lineTo(px + 3, hi);
          ctx.stroke();
          ctx.globalAlpha = 1;
        }
        makeShape(series.shape, px, py);
        if (point.recommended) {
          ctx.lineWidth = 1.7;
          ctx.beginPath();
          ctx.arc(px, py, 8.5, 0, Math.PI * 2);
          ctx.stroke();
        }
      });
    }
  }

  function redraw() {
    draw();
    setText('readout-title', delay + ' ms 单向延迟 · ' + focusWindow + ' 包窗口');
    get('readout').replaceChildren(...lossSeries.map(series => {
      const data = lookup(delay, series.loss, focusWindow);
      const row = element('div', undefined, 'series-row');
      row.style.setProperty('--series', series.color);
      const head = element('header');
      const name = element('span', undefined, 'series-name');
      name.append(element('i'), document.createTextNode(series.loss + '% 丢包'));
      head.append(name, element('strong', number(data.mean_goodput_mbps) + ' Mbps'));
      row.append(head,
        element('p', '标准差 ' + number(data.stdev_mbps) + ' Mbps · 推荐 ' + recommendations.get(key(delay, series.loss)) + ' 包'),
        element('p', '平均 ' + number(data.mean_retransmissions, 1) + ' 次重传，' + number(data.mean_queue_drops, 1) + ' 次队列丢包'));
      return row;
    }));
    const loss = .1;
    const a = lookup(delay, loss, 256);
    const b = lookup(delay, loss, 512);
    setText('chart-insight', delay + ' ms、0.1% 丢包时，窗口从 256 增至 512 包，有效吞吐量由 '
      + number(a.mean_goodput_mbps) + ' 降至 ' + number(b.mean_goodput_mbps) + ' Mbps。');
  }

  get('chart-delays').addEventListener('click', event => {
    const button = event.target.closest('button[data-delay]');
    if (!button) return;
    delay = Number(button.dataset.delay);
    focusWindow = recommendations.get(key(delay, .1));
    windowSelect.value = focusWindow;
    get('chart-delays').querySelectorAll('button').forEach(item => item.setAttribute('aria-pressed', item === button));
    redraw();
  });
  get('show-error').addEventListener('change', draw);
  windowSelect.addEventListener('change', () => {
    focusWindow = Number(windowSelect.value);
    redraw();
  });
  chart.addEventListener('click', event => {
    if (!plotBounds) return;
    const relative = (event.offsetX - plotBounds.left) / (plotBounds.right - plotBounds.left);
    const index = Math.max(0, Math.min(windows.length - 1, Math.round(relative * (windows.length - 1))));
    focusWindow = windows[index];
    windowSelect.value = focusWindow;
    redraw();
  });
  new ResizeObserver(draw).observe(chart.parentElement);
  redraw();

  const mechanics = {
    seq: ['按编号重组文件', '接收端暂存提前到达的分片，只有从当前期望的 SEQ 开始连续到达的片段才写入文件。', 'SEQ 1、2 先到 → 缓存 → SEQ 0 到达 → 按 0、1、2 写入'],
    ack: ['一次 ACK 提供两种确认', '单包确认让发送端停止该分片的重传计时。累计确认给出接收端下一个期望的 SEQ，用于推进发送窗口。', 'ACK(单包 SEQ = 2，下一期望 SEQ = 0)'],
    rto: ['超时后重传缺失分片', '每个等待确认的分片各自计时。300 ms 内未收到相应确认时，发送端重新发送该分片。', '等待 ACK 300 ms → 选择重传'],
    rwnd: ['按接收缓冲调整发送额度', '乱序缓存占用接收空间时，接收端在 ACK 中通告更小的窗口。缺口补齐、缓存释放后，可继续接收更多分片。', '可发上界 = 累计确认号 + min(发送窗口, 通告窗口)'],
  };
  function showMechanic(key) {
    const [title, detail, diagram] = mechanics[key];
    get('mechanic').replaceChildren(element('h3', title), element('p', detail), element('code', diagram));
  }
  get('mechanic-tabs').addEventListener('click', event => {
    const button = event.target.closest('button[data-key]');
    if (!button) return;
    get('mechanic-tabs').querySelectorAll('button').forEach(item => item.setAttribute('aria-pressed', item === button));
    showMechanic(button.dataset.key);
  });
  showMechanic('seq');
}());
