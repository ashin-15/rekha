"""Check Hub cards and import continuity using an isolated synthetic workspace.

Requires a demo-login web on port 3109 and its workspace signing secret.
The API and worker must use a disposable database and shared source storage.
"""

import os, re, secrets, shutil
from playwright.sync_api import sync_playwright, expect
from ui05_graph_live import session
from p05_workspace import ORDERING, import_file
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=shutil.which('chromium'))
    page = session(browser, 'http://127.0.0.1:3109', os.environ['AIGNITE_WORKSPACE_SIGNING_SECRET'])
    page.get_by_role('button', name='Knowledge Hub', exact=True).click()
    docs = page.get_by_role('region', name='Documents')
    webdav = page.get_by_role('region', name='WebDAV integration')
    status = page.get_by_role('region', name='Indexing status')
    expect(webdav).to_be_visible(timeout=30000)
    assert webdav.bounding_box()['x'] < status.bounding_box()['x']
    assert abs(webdav.bounding_box()['y'] - status.bounding_box()['y']) < 2
    assert abs(status.bounding_box()['x'] + status.bounding_box()['width'] - docs.bounding_box()['x'] - docs.bounding_box()['width']) < 2
    assert docs.bounding_box()['y'] + docs.bounding_box()['height'] <= status.bounding_box()['y']
    page.screenshot(path='/tmp/ui08-live-desktop.png', full_page=True)
    page.set_viewport_size({'width':390,'height':844})
    assert status.bounding_box()['y'] >= webdav.bounding_box()['y'] + webdav.bounding_box()['height']
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.screenshot(path='/tmp/ui08-live-mobile.png', full_page=True)
    latest = import_file(page, ORDERING, key='ui08-live-' + secrets.token_hex(8))
    page.get_by_role('button', name='Overview', exact=True).click()
    page.get_by_role('button', name='Knowledge Hub', exact=True).click()
    latest = page.get_by_role('region', name='Latest import')
    expect(latest.get_by_role('status')).to_contain_text(re.compile('Import complete|Import failed|Import partial'), timeout=180000)
    assert 'Import complete' in latest.inner_text(), latest.inner_text()
    delete = page.get_by_role('region', name='Documents').get_by_role('button', name=re.compile('^Delete '))
    expect(delete).to_have_count(1)
    delete.click()
    dialog = page.get_by_role('dialog', name='Delete document?', exact=True)
    dialog.get_by_role('button', name='Delete', exact=True).click()
    expect(dialog).to_be_hidden(timeout=30000)
    denied = session(browser, 'http://127.0.0.1:3109', os.environ['AIGNITE_WORKSPACE_SIGNING_SECRET'])
    denied.route('**/api/workspace/connectors/webdav', lambda route: route.fulfill(status=403, json={}))
    with denied.expect_response('**/api/workspace/connectors/webdav') as denied_response:
        denied.get_by_role('button', name='Knowledge Hub', exact=True).click()
    assert denied_response.value.status == 403
    expect(denied.get_by_role('region', name='WebDAV integration')).to_have_count(0)
    denied_docs = denied.get_by_role('region', name='Documents')
    denied_status = denied.get_by_role('region', name='Indexing status')
    expect(denied_docs).to_be_visible()
    expect(denied_status).to_be_visible()
    expect(denied.locator('.webdav-settings')).to_have_count(0)
    assert abs(denied_docs.bounding_box()['width'] - denied_status.bounding_box()['width']) < 2
    browser.close()
print('UI-08 live permitted/denied cards, desktop/mobile layout, import across navigation, and cleanup passed.')
