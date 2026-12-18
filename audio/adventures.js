// Shared by the standalone adventure prototypes. Scene IDs are local to each route.
(() => {
  'use strict';
  const entries = {
    'day-the-soldiers-came/anne-adventure': {p68: 'bsb-2754'},
    'day-the-soldiers-came/emile-adventure': {p701: 'bsb-1046'},
    'day-the-soldiers-came/muin-adventure': {p501: 'bsb-2754', p526: 'bsb-2856'},
    'day-the-soldiers-came/pierre-adventure': {p360: 'bsb-2856'},
    'milling-table/angus-adventure': {p201: 'bsb-1046', p224: 'bsb-3053'},
    'milling-table/kirsty-adventure': {p1: 'bsb-1046', p3: 'bsb-2856'},
    'milling-table/mary-adventure': {p505: 'bsb-0227'},
    'what-the-box-remembers/isaac-adventure': {p205: 'bsb-1046'},
    'what-the-box-remembers/ruth-adventure': {p501: 'bsb-1046', p509: 'bsb-3053'},
    'what-the-box-remembers/sam-adventure': {p34: 'bsb-3053'},
    'words-we-carry/adventure': {jul: 'bsb-1046'},
    'words-we-carry/chickadee-adventure': {p721: 'bsb-1046'},
    'words-we-carry/frank-adventure': {p922: 'bsb-0908'},
    'words-we-carry/muin-adventure': {p507: 'bsb-1046', p509: 'bsb-1820'},
    'words-we-carry/theresa-adventure': {p201: 'bsb-2754'},
    'world-war-one/home-adventure': {p401: 'bsb-0227'},
    'world-war-one/nurse-adventure': {p304: 'bsb-1046'},
    'world-war-one/somme-adventure': {p204: 'bsb-2856'},
    'world-war-one/vimy-adventure': {p1: 'bsb-0908'}
  };

  // Existing optional interface confirmations, kept separate from the recording list.
  // Each note is [frequency, delay, duration]. The same master gain protects speech.
  const chimes = {
    point: [[784, 0, .09], [1047, .1, .16]],
    oops: [[330, 0, .1], [247, .11, .1], [165, .22, .22]],
    coin: [[2100, 0, .05], [2800, .06, .09]],
    soft: [[392, 0, .5], [523, .25, .7]],
    pick: [[900, 0, .04]],
    goal: [[523, 0, .09], [659, .09, .09], [784, .18, .09], [1047, .27, .25]]
  };

  window.adventureAudio = route => {
    let context, master, player, scene = '';
    const voices = new Set();
    const notes = new Set();
    const level = () => voices.size ? .08 : 1;

    function unlock() {
      try {
        if (!context) {
          context = new (window.AudioContext || window.webkitAudioContext)();
          master = context.createGain();
          master.gain.value = level();
          master.connect(context.destination);
        }
        if (context.state === 'suspended') context.resume().catch(() => {});
      } catch { /* Play and read-aloud still work without web audio. */ }
    }

    function duck(active, voice = 'read') {
      if (active) voices.add(voice);
      else voices.delete(voice);
      if (master) master.gain.setTargetAtTime(level(), context.currentTime, active ? .012 : .09);
    }

    function stop() {
      player?.close();
      player = null;
      scene = '';
      for (const note of notes) note.stop();
      notes.clear();
    }

    function select(id) {
      if (scene === id) return;
      if (scene) stop();
      if (!master || document.hidden || !window.storyRecordings) return;
      scene = id;
      const entry = entries[route]?.[id];
      if (entry) player = window.storyRecordings(context, master, {entry});
      else if (route === 'words-we-carry/adventure' && id === 'fish')
        player = window.storyRecordings(context, master, {letter: 'bsb-0164'});
    }

    function feedback(event) {
      if (!master || document.hidden || notes.size) return;
      for (const [frequency, delay, duration] of chimes[event]) {
        const source = context.createOscillator();
        const volume = context.createGain();
        const start = context.currentTime + delay;
        source.frequency.value = frequency;
        volume.gain.setValueAtTime(0, start);
        volume.gain.linearRampToValueAtTime(.02, start + .01);
        volume.gain.linearRampToValueAtTime(0, start + duration);
        source.connect(volume);
        volume.connect(master);
        source.onended = () => {
          notes.delete(source);
          source.disconnect();
          volume.disconnect();
        };
        notes.add(source);
        source.start(start);
        source.stop(start + duration);
      }
    }

    document.addEventListener('visibilitychange', () => { if (document.hidden) stop(); });
    window.addEventListener('pagehide', stop);
    return {unlock, select, stop, duck, feedback, letter: () => player?.detail('letter'),
      rec: () => [scene, player?.playing ? 1 : 0]};
  };
})();
