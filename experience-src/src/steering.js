export function steering() {
  const toggle = document.getElementById('gyro')
  const status = document.getElementById('motion')
  const mobile = matchMedia('(pointer: coarse)').matches || navigator.maxTouchPoints > 0
  let enabled = false, neutral, angle, value = 0, timer, generation = 0

  function stop(message = '') {
    generation++
    enabled = false
    value = 0
    neutral = undefined
    clearTimeout(timer)
    window.removeEventListener('deviceorientation', sample)
    toggle.textContent = 'Enable tilt'
    toggle.setAttribute('aria-pressed', 'false')
    status.textContent = message
  }

  function sample({beta, gamma}) {
    if (!enabled || !Number.isFinite(beta) || !Number.isFinite(gamma)) return
    const orientation = screen.orientation?.angle ?? window.orientation ?? 0
    const rad = Math.PI / 180
    const x = Math.sin(gamma * rad) * Math.cos(beta * rad)
    const y = Math.sin(beta * rad)
    const roll = Math.asin(Math.max(-1, Math.min(1,
      x * Math.cos(orientation * rad) + y * Math.sin(orientation * rad)))) / rad
    if (neutral === undefined || angle !== orientation) {
      neutral = roll
      angle = orientation
      status.textContent = 'Tilt to steer · Hold ↑ to drive'
    }
    const delta = roll - neutral
    value = Math.sign(delta) * Math.min(1, Math.max(0, Math.abs(delta) - 3) / 19)
    clearTimeout(timer)
    timer = setTimeout(() => stop('Motion stopped · Use arrows'), 2500)
  }

  async function enable() {
    stop('Hold phone level')
    const id = generation
    const fallback = 'Tilt unavailable · Use arrows'
    try {
      const api = window.DeviceOrientationEvent
      if (!api || !window.isSecureContext) return stop(fallback)
      const allowed = !api.requestPermission || await api.requestPermission() === 'granted'
      if (id !== generation) return
      if (!allowed) return stop(fallback)
      enabled = true
      toggle.textContent = 'Tilt off'
      toggle.setAttribute('aria-pressed', 'true')
      window.addEventListener('deviceorientation', sample)
      timer = setTimeout(() => stop(fallback), 3500)
    } catch {
      if (id === generation) stop(fallback)
    }
  }
  if (mobile) {
    document.body.classList.add('touch')
    toggle.onclick = () => enabled ? stop('Use arrows to steer') : enable()
    document.addEventListener('visibilitychange', () => {
      if (document.hidden && enabled) stop('Tap Enable tilt to resume')
    })
  }
  return { stop, enable, read: () => value }
}
