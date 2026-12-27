import {$, clock, fmt, icon} from './ui.js';

export function playerMarkup(meta) {
  return `<section class="playback" aria-label="Recording playback">
    <div class="media" id="player">
      <img id="replay-image" alt="Recorded camera frame" hidden>
      <div class="cover">${meta.local ? 'Loading recording…' : 'Images unavailable on this Pi. See Publish for storage details.'}</div>
      <span class="frame-time"></span>
      ${meta.local ? `<button id="board-toggle" class="switch" title="Toggle between the camera and the board at capture lock">${icon('grid')} Aligned board</button>` : ''}
    </div>
    <div class="player-bar">
      <button id="play" aria-label="Play recording" class="primary icon-btn">${icon('motion')}</button>
      <output id="current"></output>
      <input type="range" id="seek" min="0" max="${meta.frames - 1}" value="0" aria-label="Frame">
      <button class="icon-btn" id="prev" aria-label="Previous frame">${icon('prev')}</button>
      <button class="icon-btn" id="next" aria-label="Next frame">${icon('next')}</button>
    </div>
    <div class="row details"><small id="frame-index"></small><small>${meta.frames} frames · ${fmt(meta.times.at(-1), 1)} s</small></div>
  </section>`;
}

export function player(meta) {
  const img = $('#replay-image'), cover = $('#player .cover'), slider = $('#seek'), play = $('#play');
  const time = $('.frame-time'), title = $('#current'), number = $('#frame-index');
  const prev = $('#prev'), next = $('#next'), toggle = $('#board-toggle');
  const listeners = [];
  let index = 0, requested = 0, timer, playing = false, began;
  let board = false, visiblePath = '', url = '', fetching = false, destroyed = false;
  const path = () => '/experiments/' + meta.id + (board ? '/board/' : '/frame/') + requested;

  function pause() {
    clearTimeout(timer);
    if (playing) requested = index;
    playing = false;
    play.innerHTML = icon('motion');
    play.setAttribute('aria-label', 'Play recording');
  }

  // Commit pixels, frame number, labels and readings together. On a slow
  // connection playback slows down instead of skipping or mislabeling frames.
  function present(available) {
    index = requested;
    slider.value = index;
    img.hidden = !available;
    cover.hidden = available;
    time.hidden = !available;
    time.textContent = clock(meta.times[index]);
    prev.disabled = index === 0;
    next.disabled = index === meta.frames - 1;
    title.textContent = time.textContent + ' / ' + clock(meta.times.at(-1));
    number.textContent = 'Frame ' + (index + 1) + ' · ' + fmt(meta.times[index], 3) + ' s';
    for (const fn of listeners) fn(index);
    if (playing) {
      if (index === meta.frames - 1) return pause();
      timer = setTimeout(() => seek(index + 1),
        Math.max(0, began + meta.times[index + 1] * 1000 - performance.now()));
    }
  }

  async function seek(i) {
    if (destroyed) return;
    requested = Math.max(0, Math.min(meta.frames - 1, i));
    const target = path();
    if (!meta.local || target === visiblePath) return present(!!meta.local);
    if (!playing) {
      slider.value = requested;
      img.hidden = time.hidden = true;
      cover.hidden = false;
      cover.textContent = 'Loading frame…';
    }
    if (fetching) return;
    fetching = true;
    let incoming;
    try {
      const response = await fetch(target, {signal: AbortSignal.timeout(5000)});
      if (!response.ok) throw Error();
      const frame = new Image();
      frame.src = incoming = URL.createObjectURL(await response.blob());
      await frame.decode();
      if (destroyed || target !== path()) return;
      if (url) URL.revokeObjectURL(url);
      img.src = url = incoming;
      img.alt = board ? 'Recorded board at capture lock' : 'Recorded camera frame';
      visiblePath = target;
      present(true);
    } catch {
      if (destroyed || target !== path()) return;
      pause();
      visiblePath = '';
      cover.textContent = 'Frame unavailable. Step to another frame or reload to retry.';
      present(false);
    } finally {
      if (incoming && incoming !== url) URL.revokeObjectURL(incoming);
      fetching = false;
      if (!destroyed && target !== path() && path() !== visiblePath) seek(requested);
    }
  }

  function jump(i) { pause(); seek(i); }
  play.onclick = () => {
    if (playing) return pause();
    const first = index === meta.frames - 1 ? 0 : index;
    began = performance.now() - meta.times[first] * 1000;
    playing = true;
    play.innerHTML = icon('pause');
    play.setAttribute('aria-label', 'Pause playback');
    seek(first);
  };
  slider.oninput = () => jump(Number(slider.value));
  prev.onclick = () => jump(requested - 1);
  next.onclick = () => jump(requested + 1);
  if (toggle) toggle.onclick = () => {
    board = !board;
    toggle.innerHTML = board ? icon('camera') + ' Camera' : icon('grid') + ' Aligned board';
    jump(index);
  };
  seek(0);
  play.disabled = meta.frames < 2;
  return {
    get index() { return index; },
    get visible() { return !img.hidden; },
    onFrame(fn) { listeners.push(fn); fn(index); },
    jump, pause,
    destroy() { destroyed = true; pause(); if (url) URL.revokeObjectURL(url); },
  };
}
