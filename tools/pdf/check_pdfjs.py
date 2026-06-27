"""Read the final PDF through a locally bundled Mozilla PDF.js reader."""
import argparse
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright
from browser import launch_browser

ROOT = Path.cwd()
parser = argparse.ArgumentParser()
parser.add_argument('pdf', type=Path, nargs='?', default=ROOT / 'build/sample-native.pdf')
parser.add_argument('--report',type=Path,default=ROOT / 'qa/pdfjs-sample-native-text.json')
parser.add_argument('--marked-report',type=Path)
args = parser.parse_args()
pdf_bytes = args.pdf.read_bytes()


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == '/_sample.pdf':
            self.send_response(200)
            self.send_header('Content-Type', 'application/pdf')
            self.send_header('Content-Length', str(len(pdf_bytes)))
            self.end_headers()
            self.wfile.write(pdf_bytes)
        else:
            super().do_GET()


server = ThreadingHTTPServer(
    ('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT))
)
Thread(target=server.serve_forever, daemon=True).start()
try:
    with sync_playwright() as playwright:
        browser = launch_browser(playwright)
        page = browser.new_page()
        page.goto(f'http://127.0.0.1:{server.server_port}/qa/pdfjs/check.html')
        page.wait_for_function('typeof window.extractPdf === "function"')
        data = page.evaluate('(url) => extractPdf(url)', '/_sample.pdf')
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8'
        )
        if args.marked_report:
            marked=page.evaluate('(url) => extractMarkedPdf(url)', '/_sample.pdf')
            args.marked_report.parent.mkdir(parents=True,exist_ok=True)
            args.marked_report.write_text(json.dumps(marked,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(f'PDF.js read {len(data)} pages from {args.pdf.name}', flush=True)
        browser.close()
finally:
    server.shutdown()
    server.server_close()
