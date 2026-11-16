def capture_page(url, photo):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as engine:
        browser = engine.chromium.launch(channel='msedge')
        page = browser.new_page(viewport={'width': 1280, 'height': 850}, device_scale_factor=1)
        response = page.goto(url, wait_until='domcontentloaded', timeout=45000)
        if not response or response.status != 200:
            raise RuntimeError('Model page could not be captured.')
        page.locator('h1').first.wait_for()
        page.screenshot(path=str(photo))
        browser.close()

