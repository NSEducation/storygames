// One player per active passage. The caller owns the master gain and the sound preference.
(() => {
  'use strict';
  const root = new URL('.', document.currentScript.src);
  const library = window.STORY_LIBRARY || {};
  window.soundCredits = (scenes, calls) => {
    const ids = new Set([...Object.values(scenes).flatMap(Object.values), ...Object.values(calls)]);
    const files = Array.from(ids, id => library[id]).filter(Boolean);
    const licences = new Map(files.map(f => [f.license, f.license_url]));
    return [
      ...files.map(f => [f.label + ' · ' + f.creator,
        f.original_title + ' · ' + f.license + '. ' + f.attribution + ' ' + f.web_changes + ' Playback uses fades and a maximum of ' +
        f.seconds + ' s at ' + f.db + ' dB.', f.source_url]),
      ...Array.from(licences, ([name,url]) => [name, 'Read the licence for these recordings.', url])
    ];
  };

  window.storyRecordings = (context, output, cues) => {
    const active = new Map();
    function stop(channel, fade = 0.06) {
      const item = active.get(channel);
      if (!item) return;
      active.delete(channel);
      item.request.abort();
      if (!item.source) return;
      const t = context.currentTime;
      const volume = item.gain.gain;
      const level = volume.value;
      volume.cancelScheduledValues(t);
      volume.setValueAtTime(level, t);
      volume.linearRampToValueAtTime(0, t + fade);
      item.source.stop(t + fade);
    }

    async function play(channel, id) {
      const file = library[id];
      if (!file || document.hidden) return;
      stop(channel);
      const item = {request: new AbortController()};
      const {signal} = item.request;
      active.set(channel, item);
      try {
        const response = await fetch(new URL(id + '.ogg', root), {signal});
        if (!response.ok) throw Error('Missing recording');
        const bytes = await response.arrayBuffer();
        if (signal.aborted) return;
        const buffer = await context.decodeAudioData(bytes);
        // decodeAudioData itself cannot be cancelled.
        if (signal.aborted || document.hidden) return;
        const src = item.source = context.createBufferSource();
        const gain = item.gain = context.createGain();
        src.buffer = buffer;
        src.connect(gain);
        gain.connect(output);
        const start = context.currentTime;
        const duration = Math.min(buffer.duration, file.seconds);
        const level = 10 ** (file.db / 20);
        const edge = Math.min(duration / 3, file.kind === 'bed' ? 1 : 0.025);
        gain.gain.setValueAtTime(0, start);
        gain.gain.linearRampToValueAtTime(level, start + edge);
        gain.gain.setValueAtTime(level, start + duration - edge);
        gain.gain.linearRampToValueAtTime(0, start + duration);
        src.onended = () => {
          src.disconnect();
          gain.disconnect();
          if (active.get(channel) === item) active.delete(channel);
        };
        src.start(start, 0, duration);
      } catch (err) {
        // A failed or unsupported file leaves this cue silent. Reading can continue.
        if (!signal.aborted) console.warn('Recording unavailable', id, err.name);
        if (active.get(channel) === item) active.delete(channel);
      }
    }

    const used = new Set();
    function close() {
      stop('entry', 0.12);
      stop('detail');
    }
    if (cues.entry) play('entry', cues.entry);
    return {
      get playing() { return [...active.values()].some(item => item.source); },
      detail(event) {
        if (!cues[event] || used.has(event)) return;
        used.add(event);
        play('detail', cues[event]);
      },
      call(id) { if (library[id]?.kind === 'call') play('detail', id); },
      leaveQuest() { stop('detail'); },
      close
    };
  };

  // A passage can contain a quest. Moving between its two views keeps the
  // entry cue and its one-shot history. Leaving the passage releases both.
  window.createStoryAudio = (scenes, calls, isQuiet) => {
    let ctx, master, player, mark = '', playing = '', on = false;
    const voices = new Set();
    const level = () => !on ? 0 : voices.size ? .08 : .9;
    function mix() {
      if (master) master.gain.setTargetAtTime(level(), ctx.currentTime, voices.size || !on ? .012 : .085);
    }
    function resume() {
      if (ctx?.state === 'suspended') ctx.resume().catch(() => {});
    }
    function unlock() {
      try {
        if (!ctx) {
          ctx = new (window.AudioContext || window.webkitAudioContext)();
          master = ctx.createGain();
          master.gain.value = level();
          master.connect(ctx.destination);
        }
        resume();
      } catch { /* Reading and choices still work with Web Audio disabled. */ }
    }
    function close() {
      player?.close();
      player = null;
      playing = '';
    }
    function refresh() {
      if (mark === playing && player) return;
      close();
      if (!mark || !on || !master || document.hidden || isQuiet(mark)) return;
      playing = mark;
      player = window.storyRecordings(ctx, master, scenes[mark] || {});
    }
    function call(name) {
      if (!on || !mark || !calls[name] || document.hidden) return;
      resume();
      player?.call(calls[name]);
    }
    // Stop in-flight work on hide, keeping the one-shot history for future clues.
    // Returning to this tab must not replay the entry sound.
    const silence = () => player?.close();
    document.addEventListener('visibilitychange', () => { if (document.hidden) silence(); });
    window.addEventListener('pagehide', silence);
    return {
      get on() { return on; },
      get playing() { return playing; },
      set(value) {
        on = !!value;
        if (on) unlock();
        mix();
        if (on) refresh();
        else close();
      },
      page() {
        mark = '';
        // show() renders the page and then scene() identifies its passage.
        queueMicrotask(() => { if (!mark) close(); });
      },
      scene(id) { mark = String(id); refresh(); },
      duck(active, group = 'speech') {
        if (active) voices.add(group);
        else voices.delete(group);
        mix();
      },
      detail(id, event) {
        if (on && mark === String(id)) player?.detail(event);
      },
      leaveQuest(id) { if (mark === String(id)) player?.leaveQuest(); },
      chickadee() { call('chickadee'); },
      owl() { call('owl'); },
      call, resume,
      _audio: () => ({ctx, master})
    };
  };
})();
