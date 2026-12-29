"""Run against a static web/ directory via Playwright and Chrome."""
from base64 import b64encode
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import tempfile
import threading
import wave

from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root/"web")))
threading.Thread(target=server.serve_forever, daemon=True).start()
with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
    executable = os.environ.get("MEDIAGUARD_BROWSER_EXECUTABLE")
    browser = pw.chromium.launch(executable_path=executable) if executable else pw.chromium.launch(channel="chrome")
    page = browser.new_page()
    errors, requests = [], []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("request", lambda req: requests.append((req.method, req.url)))
    origin=f"http://127.0.0.1:{server.server_port}/"
    page.goto(origin)

    def local_requests(assets):
        allowed={origin+asset for asset in assets}
        return all(method=="GET" and (url.startswith("blob:"+origin) or url in allowed)
                   for method,url in requests)

    page.wait_for_function("document.querySelector('#summary').innerText.includes('7 files')")
    page.locator("#example").click()
    page.wait_for_function("document.querySelector('#source').textContent.includes('sample')")
    print(page.locator("#issues").inner_text())
    assert "Black frames" in page.locator("#issues").inner_text()
    assert "Frozen video" in page.locator("#issues").inner_text()
    page.locator("#issues button").first.click()
    assert page.locator("#player").evaluate("v=>v.currentTime") >= 1.7
    wav = Path(folder)/"quiet.wav"
    with wave.open(str(wav),"wb") as w:
        w.setparams((1,2,48000,0,"NONE","NONE"))
        w.writeframes(bytes(96000))
    bad = Path(folder)/"broken.mp4"
    bad.write_bytes(b"invalid file")
    page.locator("#settings summary").click()
    page.fill("#studio","Demo Studio")
    page.fill("#project","Trailer")
    page.fill("#black_s","1.25")
    requests.clear()
    page.locator("#mediaFiles").set_input_files([bad,wav,root/"web/ribbon.mp4"])
    page.wait_for_function("document.querySelector('#summary').innerText.includes('3 files')")
    print(page.locator("#summary").inner_text())
    assert "1 error" in page.locator("#summary").inner_text()
    page.locator(".file").nth(1).click()
    assert "Silence" in page.locator("#issues").inner_text()
    # Chrome may reload the bundled poster when a preview is detached.
    assert local_requests(["poster.jpg"]), requests
    for selector,ext in [("#pdf","pdf"),("#export","json")]:
        with page.expect_download() as dl:
            page.locator(selector).click()
        path=Path(folder)/("test."+ext)
        dl.value.save_as(path)
        if ext=="pdf":
            assert b"Demo Studio" in path.read_bytes() and b"Black 1.25" in path.read_bytes()
            assert path.read_bytes().startswith(b"%PDF-")
        else:
            data=json.loads(path.read_text())
            assert data["files"][1]["events"][0]["kind"]=="silence"
            assert data["files"][2]["browser_samples"]==32
            assert data["brand"]["project"]=="Trailer"
            assert not any(e["kind"]=="black" for e in data["files"][2]["events"])
            assert "blob:" not in path.read_text()
    page.locator("#reset").click()
    page.wait_for_function("document.querySelector('#summary').innerText.includes('7 files')")
    page.locator("#upload").set_input_files(path)
    page.wait_for_function("document.querySelector('#summary').innerText.includes('3 files')")
    assert page.locator("#player").is_hidden()
    page.locator("#example").click()
    page.locator("#cancel").click()
    page.locator("#notice").wait_for()
    assert "cancelled" in page.locator("#notice").inner_text()
    # Drop a tiny local WAV through the same DataTransfer path as the UI.
    transfer=page.evaluate_handle("""data => {
      const bytes=Uint8Array.from(atob(data), c=>c.charCodeAt(0));
      const drop=new DataTransfer();
      drop.items.add(new File([bytes], 'dropped.wav', {type:'audio/wav'}));
      return drop;
    }""", b64encode(wav.read_bytes()).decode())
    page.locator("#drop").dispatch_event("drop", {"dataTransfer":transfer})
    page.wait_for_function("document.querySelector('#name').textContent==='dropped.wav'")
    assert "Silence" in page.locator("#issues").inner_text()
    page.set_viewport_size({"width":390,"height":860})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert local_requests(["demo.json?v=040","ribbon.mp4","poster.jpg"]), requests
    page.locator("#defaults").click()
    assert page.input_value("#black_s")=="0.5"
    data["version"]="0.4.0"
    del data["brand"]
    path.write_text(json.dumps(data))
    page.locator("#upload").set_input_files(path)
    page.wait_for_function("document.querySelector('#summary').innerText.includes('3 files')")
    page.get_by_text("For studios",exact=True).click()
    page.wait_for_load_state("load")
    assert page.get_by_role("link",name="Email Vivek about a batch").count()==2
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto(origin+"pricing.html")
    assert page.locator("#quote").get_attribute("href").startswith("mailto:vivekiitb2708@gmail.com?")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.goto(origin+"compare.html")
    page.click("#demo")
    page.wait_for_selector("#result")
    assert page.locator("#bar1 .pulse").count()>=8
    assert page.locator("#bar1 .repeat").count()>=12
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.locator("#jumps button").first.click()
    assert float(page.input_value("#seek"))>0
    for selector in ["#before","#after"]:
        page.locator(selector).set_input_files(root/"web/ribbon.mp4")
    requests.clear()
    page.click("#run")
    page.get_by_text("Local comparison",exact=False).wait_for()
    assert local_requests([]),requests
    with page.expect_download() as export:
        page.click("#save")
    result=json.loads(Path(export.value.path()).read_text())
    left,right=result["clips"]
    assert result["identical"] and left==right and left["samples"]==96
    # An extra valid MP4 free box forces separate decoder paths.
    other=Path(folder)/"other.mp4"
    other.write_bytes((root/"web/ribbon.mp4").read_bytes()+bytes([0,0,0,8])+b"free")
    page.locator("#after").set_input_files(other)
    page.click("#run")
    page.get_by_text("other.mp4",exact=True).wait_for()
    assert "identical files" not in page.locator("#state").inner_text()
    assert local_requests([]),requests
    assert left["repeats"] and not result["sample"]
    page.click("#demo")
    page.click("#stop")
    page.get_by_text("Comparison cancelled.").wait_for()
    page.goto(origin+"benchmark.html")
    page.get_by_text("50 cases",exact=False).wait_for()
    assert page.locator("#ranking tr").count()==3
    assert page.locator("#cases tr").count()==10
    assert "82.2%" in page.locator("#ranking").inner_text()
    page.select_option("#metric","flicker")
    page.select_option("#profile","sensitive")
    assert "85.7%" in page.locator("#ranking").inner_text()
    assert page.locator("#cases tr").nth(8).locator("td").last.inner_text()=="40"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    browser.close()
server.shutdown()
