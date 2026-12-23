"""Generate the portable validation report, optionally print with Chromium."""
import argparse,os
from pathlib import Path
from tempfile import TemporaryDirectory
from lab_server import create_app
def main():
    p=argparse.ArgumentParser();p.add_argument('--pdf',type=Path);a=p.parse_args()
    with TemporaryDirectory() as d:
        t=Path(d);app=create_app(archive_dir=t/'games',job_dir=t/'lab',sens_dir=t/'sens')
        r=app.test_client().get('/validation?download');assert r.status_code==200
        file=Path('results_v2_final/ShuttleLab_系统专项验证报告.html').resolve();file.write_bytes(r.data)
        if a.pdf:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as q:
                b=q.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),args=['--no-sandbox','--disable-dev-shm-usage'])
                page=b.new_page();page.goto(file.as_uri());page.wait_for_selector('#detailRows tr')
                page.evaluate('document.fonts.ready')
                page.pdf(path=str(a.pdf),format='A4',print_background=True,prefer_css_page_size=True,display_header_footer=True,header_template='<span></span>',footer_template='<div style="font-size:8px;color:#5a6a77;text-align:center;width:100%;font-family:Arial">ShuttleLab V2.0 · <span class="pageNumber"></span> / <span class="totalPages"></span></div>')
                b.close()
        print(file)
if __name__=='__main__':main()
