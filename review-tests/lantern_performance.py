"""Compare the same harbour views in Chromium's software renderer.

Serve Storygames on localhost:8217 and run python3 review-tests/lantern_performance.py.
Optional arguments select individual modes, e.g. "light school". Set PICTURES to
write full viewport screenshots and a JSON report. Each measurement includes
drawing the scene and a synchronous pixel read, excluding navigation, loading,
the simulation and screenshots. These timings are not Chromebook frame rates.
"""
import json
import os
from pathlib import Path
import shutil
from statistics import median
import sys

from playwright.sync_api import sync_playwright

ROOT = os.environ.get('STORYGAMES_URL', 'http://127.0.0.1:8217/').rstrip('/') + '/lantern-reach/'
VIEWPORT = {'width': 1366, 'height': 768}
# Keep the requested starting resolution throughout, even for Automatic.
# The interactive timing controller is tested separately from this comparison.
CLOCK = """
const scheduleFrame = window.requestAnimationFrame.bind(window)
window.requestAnimationFrame = fn => fn.name === 'draw' ? 1 : scheduleFrame(fn)
"""
INSTRUMENT = """
() => {
  // Count geometry submitted to WebGL, including reflections and shadow maps.
  // Forward every call unchanged. The final read waits for an actual frame.
  let triangles = 0
  for (const [method, n] of [['drawArrays', 2], ['drawElements', 1]]) {
    const drawCall = gl[method].bind(gl)
    gl[method] = (...args) => {
      if (args[0] === gl.TRIANGLES) triangles += args[n] / 3
      return drawCall(...args)
    }
  }
  const pixel = new Uint8Array(4)
  window.measureFrame = steps => {
    for (let i = 0; i < steps; ++i) simulate(1/60)
    sizeScene()
    const state = scene()
    triangles = 0
    const start = performance.now()
    paintScene(state)
    const width = gl.drawingBufferWidth, height = gl.drawingBufferHeight
    gl.readPixels(width >> 1, height >> 1, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel)
    const ms = performance.now() - start
    if (gl.isContextLost() || gl.getError() !== gl.NO_ERROR || !triangles)
      throw Error('Invalid frame')
    return {ms, triangles, width, height, seconds: game.time, zoom: game.zoom}
  }
}
"""


def compare(browser, mode, out):
    assert mode in ('auto', 'high', 'light', 'school'), mode
    errors = []
    page = browser.new_page(viewport=VIEWPORT, device_scale_factor=1, reduced_motion='no-preference')
    page.set_default_timeout(60000)
    page.add_init_script(CLOCK)
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.on('console', lambda msg: errors.append(msg.text[:200]) if msg.type == 'error' else None)
    page.goto(ROOT + ('?graphics=school' if mode == 'school' else ''))
    page.wait_for_function('ready || document.body.classList.contains("failed")')
    assert page.evaluate('ready'), errors
    if mode != 'school' and page.locator('#quality').input_value() != mode:
        page.locator('#help').click()
        page.locator('#quality').select_option(mode)
        page.locator('#resume').click()
    assert page.locator('#quality').input_value() == mode
    page.evaluate(INSTRUMENT)
    for _ in range(2):
        page.evaluate('measureFrame(0)')

    samples = []

    def measure(view, steps, capture=False):
        frame = page.evaluate('steps => measureFrame(steps)', steps)
        if mode == 'auto':
            assert (frame['width'], frame['height']) == (1366, 768), frame
        samples.append(dict(view=view, **frame))
        if capture and out:
            page.screenshot(path=out / f'{mode}-{view}.jpg', quality=95)

    measure('opening', 0, True)
    page.keyboard.down('w')
    measure('rowing', 180, True)
    measure('rowing', 1)
    measure('rowing', 1)
    page.keyboard.up('w')
    assert page.evaluate('game.z < -1')
    page.keyboard.press('Space')
    measure('spyglass', 60, True)
    measure('spyglass', 1)
    assert samples[-1]['zoom'] > .95
    assert not errors, errors
    page.close()
    summary = dict(mode=mode, median_ms=round(median(f['ms'] for f in samples), 1),
                   mean_triangles=round(sum(f['triangles'] for f in samples) / len(samples)))
    print(mode, f"{samples[0]['width']}x{samples[0]['height']}", summary['median_ms'],
          'ms median,', summary['mean_triangles'], 'mean submitted triangles', flush=True)
    return dict(**summary, samples=samples)


if __name__ == '__main__':
    out = Path(os.environ['PICTURES']) if os.environ.get('PICTURES') else None
    if out:
        out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'), args=[
            '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-dev-shm-usage'])
        reports = [compare(browser, mode, out)
                   for mode in (sys.argv[1:] or ['auto', 'light', 'school'])]
        browser.close()
    if out:
        (out / 'lantern-performance.json').write_text(
            json.dumps(dict(renderer='SwiftShader', viewport=VIEWPORT, reports=reports), indent=2) + '\n')
