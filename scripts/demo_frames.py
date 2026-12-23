"""Capture public sample flows from a local build, without any user files."""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright

server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory="web"))
Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_port}/"
Path("captures").mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="chrome")
    page=browser.new_page(viewport={"width":1200,"height":800})
    def snap(name, selector=None):
        view=page.locator(selector) if selector else page
        view.screenshot(path=f"captures/{name}.png")
    page.goto(url)
    page.wait_for_function("document.querySelector('#summary').innerText.includes('7 files')")
    snap("start")
    page.click("#example")
    page.wait_for_function("document.querySelector('#source').textContent.includes('sample')")
    snap("find",".findings")
    snap("queue",".grid")
    page.click("#settings summary")
    snap("rules","#settings")
    page.goto(url+"compare.html")
    snap("compare")
    page.click("#demo")
    page.wait_for_selector("#result")
    snap("pulse","#result")
    page.locator("#jumps button").filter(has_text="4.00 s").first.click()
    snap("hold","#result")
    page.goto(url+"benchmark.html")
    page.get_by_text("50 cases",exact=False).wait_for()
    snap("board")
    page.select_option("#metric","repeats")
    snap("errors","section.seek")
    browser.close()
server.shutdown()
