import unittest
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SOURCE = (ROOT / 'extension/page.mjs').read_text(encoding='utf-8').replace(
    'export async function runPageCommand', 'window.runPageCommand = async function')

SESSION_MOCK = '''() => {
  window.fetch = async (input) => new Response(JSON.stringify(String(input).includes('/api/auth/session')
    ? {user: {id: 7}} : {}), {status: 200, headers: {'content-type': 'application/json'}});
}'''


def dashboard_html(*, blue=True, rows=None, switch=True, switch_works=True):
    rows = rows if rows is not None else [
        ('25', 'By claiming it daily in the Image generator', '0 / 25'),
        ('4', 'For feedback given on the generator', '4 / 40'),
        ('25', 'For the first image post you make each day', '25 / 25')]
    cards = ''.join(f'<div class="x_rewardCard"><p>{a}</p><p>{b}</p><p>{c}</p><p>0%</p></div>' for a, b, c in rows)
    controls = ''
    for name in ('Blue', 'Green', 'Yellow'):
        if name == 'Blue' and not switch:
            continue
        checked = 'checked' if (name == 'Blue') == blue else ''
        controls += (f'<div><input type="radio" name="c" value="{name.lower()}" id="{name}" {checked}>'
                     f'<label class="mantine-SegmentedControl-label" for="{name}">{name}</label></div>')
    header = '<p id="hdr">Ways to earn Blue Buzz</p>' if blue else '<p id="hdr">Ways to earn Yellow Buzz</p>'
    script = '''<script>
      const works = %s;
      document.addEventListener('click', e => {
        if (!works || !e.target.matches('label')) return;
        if (e.target.textContent.trim() === 'Blue') {
          document.getElementById('hdr').textContent = 'Ways to earn Blue Buzz';
          document.getElementById('cards').style.display = '';
        }
      });
    </script>''' % ('true' if switch_works else 'false')
    hidden = '' if blue else ' style="display:none"'
    return f'<main>{controls}{header}<div id="cards"{hidden}>{cards}</div>{script}</main>'


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(channel='chrome', headless=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.pw.stop()

    def open(self, path, html):
        page = self.browser.new_page()
        self.addCleanup(page.close)
        page.route('https://civitai.red/**', lambda route: route.fulfill(body=html, content_type='text/html'))
        page.goto('https://civitai.red' + path)
        page.evaluate(SESSION_MOCK)
        page.add_script_tag(content=SOURCE)
        return page

    @staticmethod
    def run_cmd(page, **cmd):
        return page.evaluate('cmd => runPageCommand({accountId: "7", expiresAt: Date.now() + 60000, ...cmd})', cmd)


class DashboardTests(Base):
    def test_blue_already_selected_returns_progress(self):
        page = self.open('/user/buzz-dashboard', dashboard_html())
        result = self.run_cmd(page, op='rewardsProgress')
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['result'], {'claim': [0, 25], 'thumbs': [4, 40], 'post': [25, 25]})

    def test_default_yellow_is_switched_to_blue(self):
        page = self.open('/user/buzz-dashboard', dashboard_html(blue=False))
        page.evaluate("document.querySelector('#Blue').checked = false")
        # clicking the Blue label checks the radio natively (label[for]); the page script swaps the header and rows
        result = self.run_cmd(page, op='rewardsProgress', waitMs=3000)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['result']['claim'], [0, 25])
        self.assertTrue(page.evaluate("document.querySelector('#Blue').checked"))

    def test_blue_switch_missing_is_unreadable(self):
        page = self.open('/user/buzz-dashboard', dashboard_html(blue=False, switch=False))
        result = self.run_cmd(page, op='rewardsProgress', waitMs=500)
        self.assertFalse(result['ok'])
        self.assertEqual(result['code'], 'DASHBOARD_UNREADABLE')

    def test_stuck_on_yellow_never_returns_numbers(self):
        page = self.open('/user/buzz-dashboard', dashboard_html(blue=False, switch_works=False))
        result = self.run_cmd(page, op='rewardsProgress', waitMs=800)
        self.assertFalse(result['ok'])
        self.assertEqual(result['code'], 'DASHBOARD_UNREADABLE')

    def test_missing_row_is_unreadable(self):
        rows = [('25', 'By claiming it daily in the Image generator', '0 / 25')]
        page = self.open('/user/buzz-dashboard', dashboard_html(rows=rows))
        result = self.run_cmd(page, op='rewardsProgress', waitMs=500)
        self.assertFalse(result['ok'])
        self.assertEqual(result['code'], 'DASHBOARD_UNREADABLE')


def generator_html(*, claim=None, likes=(), images=0, post_button=True):
    """likes: list of aria-pressed values, one card each; images: extra cards for Post selection."""
    cards = ''
    for pressed in likes:
        cards += (f'<div class="card"><input type="checkbox" class="cb"><img src="data:,">'
                  f'<button aria-label="Like" aria-pressed="{pressed}">up</button>'
                  f'<button aria-label="Favorite">heart</button><button aria-label="Dislike">down</button></div>')
    toolbar = '<div class="bar"><input type="checkbox" id="all"><span id="sel"></span><div id="barbtn"></div></div>'
    claim_html = f'<button id="claim">{claim}</button>' if claim else ''
    script = '''<script>
      window.postClicks = 0; window.claimClicks = 0; window.likeClicks = 0; window.heartClicks = 0;
      document.addEventListener('click', e => {
        const b = e.target.closest('button'); if (!b) return;
        if (b.id === 'claim') { window.claimClicks++; b.remove(); }
        if (b.getAttribute('aria-label') === 'Like') { window.likeClicks++; if (!window.noFlip) b.setAttribute('aria-pressed', 'true'); }
        if (b.getAttribute('aria-label') === 'Favorite') window.heartClicks++;
        if (b.id === 'post') window.postClicks++;
      });
      document.addEventListener('change', e => {
        if (!e.target.matches('.cb')) return;
        const n = document.querySelectorAll('.cb:checked').length;
        document.getElementById('barbtn').innerHTML = n ? '<button id="post">Post</button>' : '';
        window.checkedCount = n;
      });
    </script>'''
    return f'<main>{toolbar}{claim_html}{cards}{script}</main>'


class ClaimTests(Base):
    def test_clicks_unique_button_once(self):
        page = self.open('/generate', generator_html(claim='Claim 25 Buzz'))
        result = self.run_cmd(page, op='claimBuzz', waitMs=500)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['result']['found'], True)
        self.assertEqual(result['result']['clicked'], True)
        self.assertEqual(page.evaluate('window.claimClicks'), 1)

    def test_other_amount_is_recognised(self):
        page = self.open('/generate', generator_html(claim='Claim 100 Buzz'))
        self.assertTrue(self.run_cmd(page, op='claimBuzz', waitMs=500)['result']['clicked'])

    def test_absent_returns_found_false(self):
        page = self.open('/generate', generator_html())
        result = self.run_cmd(page, op='claimBuzz', waitMs=300)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['result'], {'found': False, 'clicked': False})

    def test_ambiguous_fails_without_click(self):
        page = self.open('/generate', generator_html(claim='Claim 25 Buzz') + '<button id="claim2">Claim 25 Buzz</button>')
        result = self.run_cmd(page, op='claimBuzz', waitMs=500)
        self.assertFalse(result['ok'])
        self.assertEqual(result['code'], 'AMBIGUOUS')
        self.assertEqual(page.evaluate('window.claimClicks'), 0)


class ThumbsTests(Base):
    def test_clicks_only_unpressed_and_never_heart(self):
        page = self.open('/generate', generator_html(likes=['false'] * 5 + ['true'] * 3))
        result = self.run_cmd(page, op='thumbsUp', limit=10, waitMs=500)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['result']['clicked'], 5)
        self.assertEqual(result['result']['available'], 5)
        self.assertEqual(page.evaluate('window.likeClicks'), 5)
        self.assertEqual(page.evaluate('window.heartClicks'), 0)

    def test_respects_limit(self):
        page = self.open('/generate', generator_html(likes=['false'] * 12))
        result = self.run_cmd(page, op='thumbsUp', limit=10, waitMs=500)
        self.assertEqual(result['result']['clicked'], 10)
        self.assertEqual(page.evaluate('window.likeClicks'), 10)
        self.assertEqual(result['result']['available'], 12)

    def test_none_available(self):
        page = self.open('/generate', generator_html(likes=['true', 'true']))
        result = self.run_cmd(page, op='thumbsUp', limit=10, waitMs=300)
        self.assertEqual(result['result']['clicked'], 0)
        self.assertEqual(result['result']['available'], 0)

    def test_unconfirmed_press_stops(self):
        page = self.open('/generate', generator_html(likes=['false'] * 3))
        page.evaluate('window.noFlip = true')
        result = self.run_cmd(page, op='thumbsUp', limit=10, waitMs=300, confirmMs=300)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['result']['clicked'], 0)
        self.assertEqual(result['result']['stopped'], 'UNCONFIRMED')
        self.assertEqual(page.evaluate('window.likeClicks'), 1)


class PostTests(Base):
    def test_start_post_no_images(self):
        page = self.open('/generate', generator_html())
        result = self.run_cmd(page, op='startPost', waitMs=300)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['result'], {'started': False, 'noImage': True})

    def test_start_post_selects_one_card_not_select_all(self):
        page = self.open('/generate', generator_html(likes=['false'] * 4))
        result = self.run_cmd(page, op='startPost', waitMs=1000)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['result'], {'started': True, 'noImage': False})
        self.assertEqual(page.evaluate('window.checkedCount'), 1)
        self.assertEqual(page.evaluate('document.getElementById("all").checked'), False)
        self.assertEqual(page.evaluate('window.postClicks'), 1)

    def test_publish_waits_until_enabled_then_clicks_once(self):
        html = ('<main><button id="pub" disabled>Publish</button><p>Your Post is currently hidden</p>'
                '<script>window.pubClicks=0;document.getElementById("pub").onclick=()=>{window.pubClicks++;'
                'document.querySelector("p").textContent="Your Post is live";};'
                'setTimeout(()=>document.getElementById("pub").disabled=false,700);</script></main>')
        page = self.open('/posts/123/edit', html)
        result = self.run_cmd(page, op='publishPost', waitMs=5000)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['result']['state'], 'published')
        self.assertEqual(page.evaluate('window.pubClicks'), 1)

    def test_publish_never_enabled_returns_waiting_without_click(self):
        html = ('<main><button id="pub" disabled>Publish</button>'
                '<script>window.pubClicks=0;document.getElementById("pub").onclick=()=>window.pubClicks++;</script></main>')
        page = self.open('/posts/123/edit', html)
        result = self.run_cmd(page, op='publishPost', waitMs=600)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['result']['state'], 'waiting')
        self.assertEqual(page.evaluate('window.pubClicks'), 0)

    def test_publish_wrong_page_refused(self):
        page = self.open('/generate', '<main><button>Publish</button></main>')
        result = self.run_cmd(page, op='publishPost', waitMs=300)
        self.assertFalse(result['ok'])
        self.assertEqual(result['code'], 'WRONG_TARGET')


if __name__ == '__main__':
    unittest.main()
