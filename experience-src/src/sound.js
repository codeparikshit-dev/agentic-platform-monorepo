// Synthesized on demand. The scene never needs microphone access or audio files.
export function soundscape() {
  const switches = document.querySelectorAll('[data-sound]')
  let ctx, master, fx, road, engine, motor, wind, water, enabled = false
  let braking = false, nextCue = 0, lastUpdate = -1
  const roots = [392, 330, 440, 294, 494, 370]

  function gain(output, level) {
    const node = ctx.createGain()
    node.gain.value = level
    node.connect(output)
    return node
  }
  function init() {
    ctx = new AudioContext()
    const compressor = ctx.createDynamicsCompressor()
    compressor.threshold.value = -12
    compressor.ratio.value = 6
    compressor.connect(ctx.destination)
    master = gain(compressor, 0)
    fx = gain(master, .75)
    road = gain(master, .65)
    motor = gain(road, 0)
    engine = ctx.createOscillator()
    engine.type = 'triangle'
    engine.connect(motor)
    engine.start()

    const noise = ctx.createBuffer(1, ctx.sampleRate * 3, ctx.sampleRate)
    const data = noise.getChannelData(0)
    for (let i = 0; i < data.length; i++) data[i] = Math.random() * 2 - 1
    function wash(frequency, offset) {
      const source = ctx.createBufferSource()
      source.buffer = noise
      source.loop = true
      const filter = ctx.createBiquadFilter()
      filter.type = 'bandpass'
      filter.frequency.value = frequency
      filter.Q.value = .6
      const volume = gain(road, 0)
      source.connect(filter).connect(volume)
      source.start(0, offset)
      return volume
    }
    wind = wash(570, 0)
    water = wash(1600, .84)
  }
  function note(start, end, duration, volume, delay = 0) {
    const t = ctx.currentTime + delay
    const oscillator = ctx.createOscillator()
    const envelope = gain(fx, 0)
    oscillator.frequency.setValueAtTime(start, t)
    oscillator.frequency.exponentialRampToValueAtTime(end, t + duration)
    envelope.gain.setValueAtTime(0, t)
    envelope.gain.linearRampToValueAtTime(volume, t + .012)
    envelope.gain.exponentialRampToValueAtTime(.0001, t + duration)
    oscillator.connect(envelope)
    oscillator.start(t)
    oscillator.stop(t + duration + .01)
  }
  function cue(type, i = 0) {
    if (!enabled || document.hidden || ctx.currentTime < nextCue) return
    nextCue = ctx.currentTime + .075
    const f = roots[i] * (.99 + Math.random() * .02)
    if (type === 'brake') return note(210, 67, .21, .09)
    if (type === 'pin') return note(610, 920, .16, .12)
    if (type === 'close') return note(480, 320, .12, .09)
    if (type === 'fault') {
      note(320, 220, .22, .15)
      note(270, 190, .23, .11, .12)
      return
    }
    // Each exhibit has a characteristic interval or rhythm.
    const motifs = [[1,1.5],[1,1.25,1.5],[1.5,1,2],[1,1.335,1],[1,2],[1,1.5,2,2.5]]
    const pattern = {
      found: [1, 1.5, 2], open: motifs[i], ready: [1, 1.5], ride: [1, 1.25, 1.5, 2],
      step: [1.5], success: [1, 1.25, 1.5, 2]
    }[type]
    if(type==='step' && i===3){
      note(260,470,.21,.1)
      note(470,320,.23,.09,.15)
    }
    pattern.forEach((ratio, j) => note(f * ratio, f * ratio, .5, .17, j * .095))
  }
  function update(speed, z, brake, quiet) {
    if (!enabled || document.hidden) return
    if (!braking && brake && speed > 2 && !quiet) cue('brake')
    braking = brake
    const t = ctx.currentTime
    if (t - lastUpdate < .03) return
    lastUpdate = t
    const v = Math.min(1, speed / 13)
    engine.frequency.setTargetAtTime(66 + 93 * v, t, .08)
    motor.gain.setTargetAtTime(.09 * v, t, .07)
    wind.gain.setTargetAtTime(.12 * v * v, t, .18)
    water.gain.setTargetAtTime(.06 * Math.max(0, 1 - Math.abs(z + 24) / 22), t, .4)
    road.gain.setTargetAtTime(quiet ? 0 : .65, t, .07)
  }
  function sync() {
    for (const b of switches) {
      b.setAttribute('aria-pressed', String(enabled))
      b.querySelector('span').textContent = enabled ? 'Sound on' : 'Sound off'
    }
  }
  async function toggle() {
    try {
      if (!ctx) init()
      if (!enabled) await ctx.resume()
      enabled = !enabled
      master.gain.setTargetAtTime(enabled ? .75 : 0, ctx.currentTime, .012)
      sync()
      if (enabled) cue('ready')
    } catch {
      for (const b of switches) {
        b.disabled = true
        b.textContent = 'Audio unavailable'
      }
    }
  }
  for (const b of switches) b.onclick = toggle
  document.addEventListener('visibilitychange', () => {
    if (enabled) (document.hidden ? ctx.suspend() : ctx.resume()).catch(() => {})
  })
  return {cue, update}
}
