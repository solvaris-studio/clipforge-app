# tests/web/test_web_app_gallery_browser.py
#
# 28.12.2026 (2.5): ריחוף על כרטיס בגלריה מחליף את התמונה לתצוגה מונפשת, ויציאה ממנו מחזירה אותה. השרת מדומה בדף.
CARD = """() => {
  const card = document.createElement('div'), img = document.createElement('img');
  card.id = 'motionCard'; card.tabIndex = 0;
  card.style.cssText = 'position:fixed;inset:0 auto auto 0;width:200px;height:120px;z-index:99999;background:#333';
  Object.defineProperty(img, 'src', {get() { return this._s || ''; }, set(v) { this._s = v; }});
  img.src = 'still?path=a';
  window.Image = class { set src(v) { this._s = v; window.__asked = (window.__asked || 0) + 1; window.__ready = () => this.onload(); } get src() { return this._s; } };
  card.append(img); document.body.append(card);
  _motionOnHover(card, img);
}"""


def _src(page):
    return page.evaluate("() => document.querySelector('#motionCard img').src")


def test_hovering_a_card_plays_the_preview_and_leaving_restores_it(editor_page):
    page = editor_page
    page.evaluate("() => closeVeEditor()")
    page.evaluate(CARD)
    page.mouse.move(100, 60)
    page.wait_for_function("() => window.__asked === 1")
    assert _src(page) == "still?path=a"                      # התמונה הרגילה נשארת עד שהתצוגה מוכנה
    page.evaluate("() => window.__ready()")
    assert _src(page) == "still?path=a&motion=1"
    page.mouse.move(600, 500)
    page.wait_for_function("() => document.querySelector('#motionCard img').src === 'still?path=a'")
    page.evaluate("() => window.__ready()")                  # הגיעה אחרי שהעכבר יצא - לא מוצגת
    assert _src(page) == "still?path=a"


def test_reduced_motion_keeps_the_still_picture(editor_page):
    page = editor_page
    page.evaluate("() => closeVeEditor()")
    page.emulate_media(reduced_motion="reduce")
    try:
        page.evaluate(CARD)
        page.focus("#motionCard")
        page.mouse.move(100, 60)
        assert page.evaluate("() => window.__asked || 0") == 0 and _src(page) == "still?path=a"
    finally:
        page.emulate_media(reduced_motion=None)
