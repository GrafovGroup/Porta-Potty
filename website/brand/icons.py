"""Render each option's transparent ICO, touch and app icons with Chrome."""
from pathlib import Path
import struct
from playwright.sync_api import sync_playwright


def resize(page, size):
    page.set_viewport_size({'width': size, 'height': size})
    # Wait for Chrome to repaint every tile before taking the next icon.
    page.evaluate('() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => requestAnimationFrame(done))))')
    page.wait_for_timeout(120)


def render(page, source):
    page.goto(source.as_uri())
    layers = []
    for size in (16, 32, 48, 64, 128, 256):
        resize(page, size)
        layers.append((size, page.screenshot(omit_background=True)))
    header = struct.pack('<HHH', 0, 1, len(layers))
    offset = 6 + 16 * len(layers)
    for size, image in layers:
        header += struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0, 1, 32, len(image), offset)
        offset += len(image)
    source.with_name('favicon.ico').write_bytes(header + b''.join(image for _, image in layers))


def launcher_icons(page, source):
    # A white inset keeps the mark legible when an OS masks the edges.
    page.goto('about:blank')
    page.set_content('<body style="margin:0;background:white;display:grid;place-items:center;height:100vh">'
                     '<div style="width:68%">' + source.read_text() + '</div></body>')
    for size in (180, 512):
        resize(page, size)
        page.screenshot(path=str(source.with_name(f'icon-{size}.png')))


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome', headless=True, args=['--disable-gpu', '--run-all-compositor-stages-before-draw'])
        page = browser.new_page()
        page.route('https://**', lambda route: route.abort())
        page.route('http://**', lambda route: route.abort())
        for path in sorted(Path(__file__).resolve().parent.glob('options/*/icon.svg')):
            render(page, path)
            launcher_icons(page, path)
        browser.close()
