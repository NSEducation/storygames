// One player per active passage. The caller owns the master gain and the sound preference.
(() => {
  'use strict';
  const root = new URL('.', document.currentScript.src);
  // Gain in dB relative to the Web files. One play only, with fades instead of loop seams.
  const levels = {
    'bsb-1046': -14, // light waves
    'bsb-0908': -11, // field breeze
    'bsb-0227': -23, // steam
    'bsb-2890': -17, // single snow step
    'bsb-2754': -17, // running water
    'bsb-3053': -22, // oak floor
    'bsb-0164': -19, // paper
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
      volume.cancelScheduledValues(t);
      volume.setValueAtTime(volume.value, t);
      volume.linearRampToValueAtTime(0, t + fade);
      item.source.stop(t + fade);
    }

    async function play(channel, id) {
      if (!Object.hasOwn(levels, id) || document.hidden) return;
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
        const duration = Math.min(buffer.duration, id === 'bsb-2890' ? 1 : 45);
        const level = 10 ** (levels[id] / 20);
        const edge = duration > 6 ? 1 : 0.015;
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
    function hide() { if (document.hidden) close(); }
    document.addEventListener('visibilitychange', hide);
    if (cues.entry) play('entry', cues.entry);
    return {
      detail(event) {
        if (!cues[event] || used.has(event)) return;
        used.add(event);
        play('detail', cues[event]);
      },
      leaveQuest() { stop('detail'); },
      close() {
        document.removeEventListener('visibilitychange', hide);
        close();
      }
    };
  };
})();
