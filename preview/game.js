import {$, api, esc, notify} from './ui.js';

const symbols = {
  K:'♔', Q:'♕', R:'♖', B:'♗', N:'♘', P:'♙',
  k:'♚', q:'♛', r:'♜', b:'♝', n:'♞', p:'♟'
};

function board(fen) {
  const ranks = fen.split(' ')[0].split('/');
  return ranks.map((rank, row) => {
    let file = 0, html = '';
    for (const item of rank) {
      const count = /[1-8]/.test(item) ? Number(item) : 1;
      for (let n = 0; n < count; n++, file++) {
        const square = String.fromCharCode(97 + file) + (8 - row);
        const piece = symbols[item] || '';
        html += `<div class="game-square ${(row + file) % 2 ? 'dark' : 'light'}"
          role="gridcell" aria-label="${square} ${piece || 'empty'}">${piece}
          ${file === 0 ? `<small class="rank">${8-row}</small>` : ''}
          ${row === 7 ? `<small class="file">${String.fromCharCode(97+file)}</small>` : ''}
        </div>`;
      }
    }
    return html;
  }).join('');
}

export function gamePanel() {
  return `<section class="panel game-panel">
    <div class="game-header"><div><small>GAME RECORD</small><h2>Last confirmed position</h2></div>
      <span class="game-turn" id="game-turn">White to move</span></div>
    <div class="game-content">
      <div class="chessboard" id="game-board" role="grid" aria-label="Recorded chess position"></div>
      <div class="game-moves"><h3>PGN moves</h3><ol id="game-moves"></ol><p id="game-empty" class="help">Moves will appear here.</p></div>
    </div>
    <p id="game-note" class="game-note">Select models for automatic recognition. Manual moves are available.</p>
    <form id="game-start" class="game-start">
      <label>White player<input name="white" maxlength="80" placeholder="White"></label>
      <label>Black player<input name="black" maxlength="80" placeholder="Black"></label>
      <label class="game-confirm"><input name="confirmed" type="checkbox"> The physical board is in the starting position</label>
      <button class="primary" type="submit">Start game</button>
    </form>
    <form id="game-move" class="game-move" hidden>
      <label>Record a move<input name="move" placeholder="e4 or e2e4" maxlength="12" autocomplete="off" required></label>
      <button type="submit">Add move</button>
    </form>
    <div class="game-actions">
      <button id="game-pause" type="button" hidden>Pause</button>
      <button id="game-undo" type="button" hidden>Undo last move</button>
      <button id="game-finish" type="button" hidden>Finish game</button>
      <button id="game-auto" type="button" hidden>Enable automatic</button>
      <a id="game-download" class="button" href="/game/pgn" hidden>Download PGN</a>
    </div>
    <p class="problem" id="game-error" hidden></p>
  </section>`;
}

export function setupGame() {
  let current = null, live = null, submitting = false;
  const error = $('#game-error');
  async function act(action, data = {}) {
    if (submitting) return;
    submitting = true;
    error.hidden = true;
    try { render(await api('game/' + action, data)); }
    catch (e) { error.textContent = e.message; error.hidden = false; }
    finally { submitting = false; }
  }
  $('#game-start').onsubmit = e => {
    e.preventDefault();
    const form = e.currentTarget;
    if (!form.confirmed.checked) {
      error.textContent = 'Confirm the starting position before starting.';
      error.hidden = false;
      return;
    }
    act('start', {confirmed:true, headers:{White:form.white.value, Black:form.black.value}});
  };
  $('#game-move').onsubmit = async e => {
    e.preventDefault();
    const input = e.currentTarget.elements.move;
    await act('move', {move:input.value});
    if (error.hidden) input.value = '';
  };
  $('#game-pause').onclick = () => act(current?.state === 'paused' ? 'resume' : 'pause');
  $('#game-undo').onclick = () => act('undo');
  $('#game-finish').onclick = () => {
    if (confirm('Finish this game? Its PGN will remain saved on the Pi.')) act('finish');
  };
  $('#game-auto').onclick = async () => {
    if (!live?.automatic && !confirm('Automatic recognition uses experimental models and thresholds. Check the board and recorded moves. Enable it?')) return;
    try {
      await api('game/automatic', {enabled:!live?.automatic});
      notify(live?.automatic ? 'Automatic recognition off.' : 'Automatic recognition enabled.');
    } catch (e) { error.textContent = e.message; error.hidden = false; }
  };
  function render(game, status) {
    if (!game) return;
    current = game;
    if (status) live = status;
    $('#game-board').innerHTML = board(game.fen);
    $('#game-turn').textContent = game.state === 'idle' ? 'No game' :
      game.state === 'finished' ? 'Finished' :
      game.turn === 'white' ? 'White to move' : 'Black to move';
    const moves = game.moves || [];
    const pairs = [];
    for (let i = 0; i < moves.length; i += 2) {
      pairs.push(`<li><span>${Math.floor(i/2)+1}.</span><b>${esc(moves[i].san)}</b><b>${esc(moves[i+1]?.san || '')}</b></li>`);
    }
    $('#game-moves').innerHTML = pairs.join('');
    $('#game-empty').hidden = moves.length > 0;
    $('#game-start').hidden = !['idle', 'finished'].includes(game.state);
    $('#game-move').hidden = game.state !== 'active';
    $('#game-pause').hidden = !['active', 'paused'].includes(game.state);
    $('#game-pause').textContent = game.state === 'paused' ? 'Resume' : 'Pause';
    $('#game-undo').hidden = !moves.length || !['active', 'paused'].includes(game.state);
    $('#game-finish').hidden = !['active', 'paused'].includes(game.state);
    $('#game-auto').hidden = !['active', 'paused'].includes(game.state);
    $('#game-auto').textContent = live?.automatic ? 'Disable automatic' : 'Enable automatic';
    $('#game-download').hidden = game.state === 'idle';
    const reason = live?.recognition?.reason;
    $('#game-note').textContent = game.state === 'paused' ? 'Game paused. Resume when you are ready.' :
      live?.automatic ? (reason || 'Automatic recognition enabled. Check all recorded moves.') :
      'Automatic recognition is off. Moves entered here are recorded manually.';
  }
  return {update: render};
}
