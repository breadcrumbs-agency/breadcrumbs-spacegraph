"""The explorer page in a real browser: a headless Chrome draws it from a small store (tests/demo_store.py) and a mouse, a
finger and keys act on it (tests/chrome.py). Skipped when no Chrome or Chromium is installed (BREADCRUMBS_CHROME names one).

Each test keeps its pictures: in a scratch folder, or in the folder that BREADCRUMBS_SHOTS names (the pictures in
screenshots/ were made that way: tests/shots.py)."""
import json
import os
import tempfile
import threading
import unittest

import chrome
import demo_store
from breadcrumbs_spacegraph import disclosure, view

BODY_WORDS = (demo_store.SECRET, demo_store.SHARED, demo_store.QUERY)
# Everything that the page holds of the store as text: what it drew on the canvas comes from here, and the DOM beside it.
HELD = """(() => {
  const out = [document.body.innerText, document.title];
  for (const n of nodes.values()) {
    out.push(n.title || "", (n.cues || []).join(" "), n.tip || "", n.say || "", n.head || "", n.label || "", n.detail || "", n.trail || "",
             n.full || "", n.gist || "", n.sum || "", [...(n.texts ? n.texts.values() : [])].join("\\n"));
  }
  for (const e of cueEdges) out.push((e.shared || []).join(" "));
  for (const r of MEA.rows.values()) out.push(r.label || "");
  out.push(JSON.stringify(ctxData || {}), [...MEA_NAMES.values()].join(" "));
  return out.join("\\n");
})()"""


@unittest.skipUnless(chrome.available(), "no Chrome or Chromium to draw the page (set BREADCRUMBS_CHROME)")
class PageCase(unittest.TestCase):
    DISCLOSE = None  # the flag that the server of the class starts with
    SIZE = (1280, 800)
    TOUCH = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = os.path.join(cls.tmp.name, "profile", "breadcrumbs")
        cls.saved = {k: os.environ.pop(k, None) for k in (disclosure.ENV, disclosure.ENV_TTL)}
        cls.store = demo_store.build(cls.root)
        cls.server = view.make_server(cls.root, port=0, disclose=cls.DISCLOSE)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/#k=%s" % (cls.server.server_address[1], view.token(cls.root))
        cls.shots = os.environ.get("BREADCRUMBS_SHOTS") or os.path.join(cls.tmp.name, "shots")
        os.makedirs(cls.shots, exist_ok=True)
        try:
            cls.tab = chrome.Chrome(*cls.SIZE, touch=cls.TOUCH)
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "tab", None):
            cls.tab.close()
        cls.server.shutdown()
        cls.server.server_close()
        for k, v in cls.saved.items():
            if v is not None:
                os.environ[k] = v
        cls.tmp.cleanup()

    def open(self, more="", ready=True):
        """A new page (so at level 2 again), with the map drawn."""
        tab = self.tab
        tab.events.clear()
        tab.goto("about:blank")
        tab.goto(self.url + more + ('&layout=grid' if ready and '&layout=' not in more else ''))
        if ready:
            tab.wait("typeof GRAPH === 'object' && GRAPH.state === 'ready' && roots.length > 0 && !$('disclose').hidden")
        return tab

    def shot(self, name):
        png = self.tab.screenshot(os.path.join(self.shots, name + ".png"))
        self.assertEqual(chrome.png_size(png), self.SIZE, name)
        self.assertGreater(chrome.png_colors(png), 16, "%s is a blank picture" % name)
        return png

    def held(self):
        return self.tab.js(HELD)

    def absent(self, words=BODY_WORDS):
        text = self.held()
        self.assertEqual([w for w in words if w in text], [])

    def log(self):
        return disclosure.read_log(self.root, 50)

    def open_session(self, sid=None):
        """Zoom to a chat so that its document opens; the key of its box."""
        ref = self.store["sess"][sid or self.store["private"]]
        self.tab.js("focus(%s)" % json.dumps(ref))
        self.tab.wait("(() => { const n = nodes.get(%s); return n && n.doc && n.doc.state === 'ready'; })()" % json.dumps(ref))
        return ref

    def no_errors(self):
        self.assertEqual(self.tab.errors(), [])


class DefaultLevel(PageCase):
    DISCLOSE = 3  # a launch that lowered the ceiling
    def test_the_page_starts_at_level_2_and_holds_no_word_of_a_body(self):
        tab = self.open()
        self.assertEqual(tab.js("[DISCLOSE.level, DISCLOSE.ceiling, GRANT]"), [2, 3, ""])
        self.assertIn("Level 2", tab.js("$('disclose').innerText"))
        self.absent()
        ref = self.open_session()
        tab.wait("cam.k > 2")  # the camera is on its way into the chat
        tab.js("new Promise(r => setTimeout(r, 900))")
        self.absent()
        cards = tab.js("nodes.get(%s).doc.cards.map(n => n.label)" % json.dumps(ref))
        self.assertIn("read_file", cards, "a tool card is named by its tool")
        self.assertIn("user", cards)
        self.assertIn("kettle question 1", self.held(), "titles show")
        self.shot("level2-session")
        self.no_errors()

    def test_the_side_panel_says_why_the_text_is_not_there(self):
        tab = self.open()
        tab.js("show(%s, 1, false)" % json.dumps(self.store["first"][self.store["private"]]))
        tab.wait("!!document.querySelector('#sbody .dl-note')")
        note = tab.js("document.querySelector('#sbody .dl-note').innerText")
        self.assertIn("level 2", note)
        self.assertNotIn(demo_store.SECRET, tab.js("$('side').innerText"))
        b = tab.box("#sbody .dl-note .btn")
        tab.click(b["cx"], b["cy"])
        tab.wait("!$('disclose-panel').hidden")
        self.no_errors()

    def test_level_4_is_not_offered_under_a_lowered_ceiling(self):
        tab = self.open()
        tab.click_on("#disclose")
        tab.wait("!$('disclose-panel').hidden && $('disclose-levels').children.length === 3")
        self.assertTrue(tab.js("$('disclose-four').hidden"))
        self.assertIsNone(tab.box("#disclose-slide"), "no bar to slide")
        text = tab.js("$('disclose-four-no').innerText")
        self.assertIn("lower ceiling", text)
        self.assertIn(disclosure.ENV, text)
        got = tab.js("discloseAsk(4, 'drag').then(() => [DISCLOSE.level, $('disclose-status').innerText])")
        self.assertEqual(got[0], 2, "the server refuses whatever the page sends")
        self.assertIn("--disclose 4", got[1])
        self.assertEqual(self.log()[-1]["why"], "ceiling")
        self.shot("level2-panel-no-flag")
        tab.key("Escape")
        tab.wait("$('disclose-panel').hidden")
        self.no_errors()

    def test_level_3_is_one_click_and_shows_public_text_only(self):
        tab = self.open()
        tab.click_on("#disclose")
        tab.wait("$('disclose-levels').children.length === 3")
        tab.click_on('#disclose-levels .dl-row[data-level="3"]')
        tab.wait("DISCLOSE.level === 3 && GRAPH.state === 'ready' && roots.length > 0")
        self.assertTrue(tab.js("GRANT.length > 0 && $('disclose').classList.contains('l3') && $('disclose-banner').hidden"))
        tab.js("show(%s, 1, false)" % json.dumps(self.store["first"][self.store["public"]]))
        tab.wait("$('sbody').innerText.includes(%s)" % json.dumps(demo_store.SHARED))
        tab.js("show(%s, 1, false)" % json.dumps(self.store["first"][self.store["private"]]))
        tab.wait("!!document.querySelector('#sbody .dl-note')")
        self.assertIn("private", tab.js("document.querySelector('#sbody .dl-note').innerText"))
        self.absent((demo_store.SECRET, demo_store.QUERY))
        self.assertEqual((self.log()[-1]["level"], self.log()[-1]["ok"]), ("3", "1"))
        tab.click_on("#disclose-lock")
        tab.wait("DISCLOSE.level === 2 && GRANT === '' && GRAPH.state === 'ready'")
        self.absent()
        self.no_errors()

    def test_structure_only_has_no_title(self):
        tab = self.open()
        tab.js("discloseAsk(1, '')")
        tab.wait("DISCLOSE.level === 1 && GRAPH.state === 'ready' && roots.length > 0")
        self.open_session()
        self.absent(BODY_WORDS + ("kettle", "question", "garden"))
        self.shot("level1-structure")
        self.no_errors()


class LevelFour(PageCase):
    DISCLOSE = None  # no switch: the slide is the only key

    def slide(self, tab, to=1.0):
        tab.click_on("#disclose")
        tab.wait("!$('disclose-panel').hidden && !$('disclose-four').hidden")
        b = tab.box("#disclose-slide")
        return b, (b["x"] + 24, b["cy"], b["x"] + 24 + (b["w"] - 30) * to, b["cy"])

    def test_the_drag_bar_unlocks_private_text_with_a_banner_and_a_line_in_the_log(self):
        tab = self.open()
        before = len(self.log())
        self.assertEqual(tab.js("[DISCLOSE.level, DISCLOSE.ceiling]"), [2, 4], "no switch: the ceiling is 4 and the page still starts at 2")
        b, path = self.slide(tab)
        self.assertGreaterEqual(b["h"], 44, "a finger can hold the bar")
        self.shot("level4-drag-bar")
        tab.drag(*path)
        tab.wait("DISCLOSE.level === 4 && GRAPH.state === 'ready' && roots.length > 0")
        self.assertEqual(tab.js("[$('disclose-banner').hidden, TOP, $('disclose').classList.contains('l4'), GRANT.length > 0]"), [False, 132, True, True])
        banner = tab.js("$('disclose-banner').innerText")
        self.assertIn("Private text is shown", banner)
        self.assertRegex(banner, r"locks itself in \d+:\d\d")
        line = self.log()[-1]
        self.assertEqual(len(self.log()), before + 1)
        self.assertEqual((line["ok"], line["from"], line["level"], line["how"], line["via"], line["ceiling"]), ("1", "2", "4", "drag", "page", "4"))
        self.assertEqual(line["store"], os.path.abspath(self.root))
        tab.key("Escape")
        tab.js("show(%s, 1, false)" % json.dumps(self.store["first"][self.store["private"]]))
        tab.wait("$('sbody').innerText.includes(%s)" % json.dumps(demo_store.SECRET))
        self.assertIsNone(tab.js("document.querySelector('#sbody .dl-note')"))
        self.open_session()
        tab.js("new Promise(r => setTimeout(r, 900))")
        self.shot("level4-banner")
        tab.click_on("#disclose-banner-lock")
        tab.wait("DISCLOSE.level === 2 && GRANT === '' && GRAPH.state === 'ready' && roots.length > 0")
        self.assertEqual(tab.js("[$('disclose-banner').hidden, TOP]"), [True, 102])
        self.absent()
        self.assertFalse(tab.js("$('side').classList.contains('on')"), "the panel that held the text is closed")
        self.assertEqual([(l["from"], l["level"]) for l in self.log()[-2:]], [("2", "4"), ("4", "2")])
        self.no_errors()

    def test_a_press_at_the_end_of_the_bar_and_a_slide_that_stops_short_do_not_unlock(self):
        tab = self.open()
        before = len(self.log())
        b, path = self.slide(tab)
        tab.click(b["x"] + b["w"] - 8, b["cy"])
        tab.js("new Promise(r => setTimeout(r, 300))")
        self.assertEqual(tab.js("[DISCLOSE.level, $('disclose-slide').value]"), [2, "0"], "a press at the end is no slide")
        b, path = self.slide_again(tab, 0.7)
        tab.drag(*path)
        tab.js("new Promise(r => setTimeout(r, 300))")
        self.assertEqual(tab.js("[DISCLOSE.level, $('disclose-slide').value]"), [2, "0"], "let go before the end: back to the start")
        self.assertEqual(len(self.log()), before, "nothing was asked")
        self.no_errors()

    def test_a_quick_flick_of_the_thumb_is_a_slide(self):
        tab = self.open()
        b, path = self.slide(tab)
        tab.drag(*path, steps=2, pause=0)  # two moves: the value jumps by half the bar between events
        tab.wait("DISCLOSE.level === 4")
        self.no_errors()

    def slide_again(self, tab, to):
        b = tab.box("#disclose-slide")
        return b, (b["x"] + 24, b["cy"], b["x"] + 24 + (b["w"] - 30) * to, b["cy"])

    def test_the_grant_is_of_one_page_and_a_new_page_starts_at_2(self):
        tab = self.open()
        b, path = self.slide(tab)
        tab.drag(*path)
        tab.wait("DISCLOSE.level === 4")
        tab = self.open()
        self.assertEqual(tab.js("[DISCLOSE.level, GRANT, $('disclose-banner').hidden]"), [2, "", True])
        self.absent()

    def test_a_grant_that_runs_out_locks_the_page_by_itself(self):
        self.server_gate().ttl = 2.0
        self.addCleanup(setattr, self.server_gate(), "ttl", disclosure.TTL)
        tab = self.open()
        b, path = self.slide(tab)
        tab.drag(*path)
        tab.wait("DISCLOSE.level === 4")
        tab.wait("DISCLOSE.level === 2 && $('disclose-banner').hidden", timeout=15)
        tab.wait("GRAPH.state === 'ready' && roots.length > 0")
        self.absent()

    def server_gate(self):
        """The gate of the server of this class (the View is closed over by its handler)."""
        import gc
        for obj in gc.get_objects():
            if isinstance(obj, view.View) and os.path.abspath(obj.root) == os.path.abspath(self.root) and not obj._closed:
                return obj.gate
        raise AssertionError("no view")


class DatesScope(PageCase):  # the layout is named in each address: the page keeps the last one in localStorage, and the tests share a browser
    """The dates of the page: the calendar (first among the arrangements), the scope button and its popup, and the views that follow
    the scope. The store lies on four days from 2026-11-18 (UTC); the clock of the run is later, so the page's own week is empty."""
    SCOPE = "&scope=day@2026-11-19"  # appended to the hash of the page

    def start(self, hash_="", empty=False):
        tab = self.open("&layout=calendar" + hash_, ready=False)
        tab.wait("typeof CAL === 'object' && CAL.state === 'ready' && CAL.plan !== null" + ("" if empty else " && roots.length > 0"))
        return tab

    def hash(self, tab):
        return tab.js("decodeURIComponent(location.hash)")

    def test_the_dates_button_comes_first_and_the_calendar_is_the_first_layout(self):
        tab = self.open("&layout=grid", ready=False)
        tab.wait("typeof GRAPH === 'object' && GRAPH.state === 'ready'")
        order = tab.js("[...document.querySelectorAll('#lay > *')].map(e => e.id || e.querySelector('input').value)")
        self.assertEqual(order, ["scopebtn", "calendar", "grid", "treemap", "tree", "radial", "force"])
        b = tab.box("#scopebtn")
        self.assertTrue(b["w"] > 20 and b["x"] + b["w"] <= 1280, "the dates button is on the screen at 1280 px: %r" % b)
        self.no_errors()

    def test_fresh_view_starts_in_a_shared_calendar_week(self):
        self.open("&layout=grid")
        self.tab.js("localStorage.removeItem('breadcrumbs.layout')")
        tab = self.open(ready=False)
        tab.wait("typeof CAL === 'object' && (CAL.state === 'ready' || GRAPH.state === 'ready')")
        self.assertEqual(tab.js("[layout, SCOPE.gran]"), ["calendar", "week"])

    def test_all_dates_has_week_defaults_for_the_dialog_and_arrows(self):
        tab = self.start("&scope=all")
        tab.click_on("#scopename")
        self.assertEqual(tab.js("$('scope-from').value"), tab.js("scIso(scAlign('week', Date.now() / 1000))"))
        tab.click_on("#scope-back")
        tab.wait("SCOPE.gran === 'week' && CAL.state === 'ready'")
        self.assertEqual(tab.js("SCOPE.at"), tab.js("scStep({gran:'week'}, -1).at"))

    def test_stacking_days_does_not_change_the_shared_window(self):
        tab = self.start("&scope=range@2026-11-18..2026-11-20")
        scope = self.hash(tab)
        self.assertEqual(tab.js("$('cal-linear')?.getAttribute('aria-pressed')"), "true")
        tab.click_on("#cal-linear")
        tab.wait("CAL.plan.days && CAL.plan.days.length === 3")
        self.assertEqual(tab.js("CAL.plan.days.map(d => scIso(d.t0))"), ["2026-11-18", "2026-11-19", "2026-11-20"])
        self.assertEqual(self.hash(tab), scope)
        self.assertEqual(tab.js("new Set(CAL.plan.pieces.map(p => p.key)).size"), tab.js("CAL.recs.length"))
        self.assertEqual(tab.js("CAL.plan.pieces.filter(p => p.first).length"), tab.js("CAL.recs.length"))
        tab.js("new Promise(r => setTimeout(r, 600))")
        self.shot("dates-stacked-days")
        tab.click_on("#cal-linear")
        tab.wait("!CAL.plan.days")
        tab.click_on("#lay label:has([value=radial])")
        tab.wait("layout === 'radial' && GRAPH.state === 'ready' && !dirty")
        self.assertEqual(self.hash(tab), scope)
        self.assertEqual(set(tab.js("roots.map(a => a.session)")), set(tab.js("CAL.recs.map(r => r.sid)")))
        self.assertTrue(tab.js("$('cal-linear').hidden"))
        tab.js("new Promise(r => setTimeout(r, 600))")
        self.shot("dates-radial")
        self.no_errors()

    def test_stacked_midnight_splits_a_session_and_keeps_cross_day_family_links(self):
        tab = self.start(self.SCOPE)
        tab.send("Emulation.setTimezoneOverride", timezoneId="America/Chicago")
        try:
            result = tab.js("""(() => {
              const t0 = scFromIso('2026-11-01'), t1 = scShift('day', t0, 2), next = calNext(t0);
              const p = calStack([{key:'p', t0:next-1800, t1:next+1800},
                                  {key:'q', t0:next-3600, t1:next-2700},
                                  {key:'c', parent:'q', t0:next+3600, t1:next+5400}], {t0,t1});
              return {pieces: p.pieces.filter(x => x.key === 'p').map(x => [x.first, x.cutL, x.cutR]),
                      hours: p.days.map(d => (d.t1-d.t0)/3600), links: p.lines.map(l => [l.from,l.to])};
            })()""")
        finally:
            tab.send("Emulation.setTimezoneOverride", timezoneId="")
        self.assertEqual(result, {"pieces": [[True, False, True], [False, True, False]], "hours": [25, 24], "links": [["q", "c"]]})

    def test_treemap_focus_opens_a_wide_session(self):
        tab = self.open("&layout=treemap&scope=all")
        tab.wait("!dirty")
        self.assertTrue(tab.js("""(() => {
          const a = roots[0];
          Object.assign(a, {w: 1200, h: 40});
          stack.push(a.key);
          aimTop();
          const opens = tgt.k * a.h >= OPEN;
          stack.pop();
          return opens;
        })()"""))

    def test_radial_does_not_inflate_sparse_inner_rings(self):
        tab = self.open("&layout=radial" + self.SCOPE)
        result = tab.js("""(() => {
          const leaf = () => ({sub: []});
          const tree = {sub: [leaf(), leaf(), {sub: Array.from({length: 30}, leaf)}]};
          ringsAt(tree, 70);
          return {inner: tree.rings[0], spacing: Math.min(...tree.sub.flatMap((a, i) => tree.sub.slice(i + 1).map(b => Math.hypot(a.lx-b.lx, a.ly-b.ly))))};
        })()""")
        self.assertLess(result["inner"], 150)
        self.assertGreater(result["spacing"], 100)
        self.no_errors()

    def test_a_calendar_that_starts_on_an_empty_week_goes_to_the_newest_chat_and_says_the_dates(self):
        tab = self.start()
        self.assertTrue(tab.js("SCOPE.auto"))
        self.assertEqual(tab.js("SCOPE.gran"), "week")
        self.assertEqual(tab.js("CAL.plan.pieces.filter(p => !p.undated).length"), tab.js("roots.filter(a => a.cal && a.cal.length).length"))
        self.assertGreater(tab.js("CAL.plan.pieces.length"), 0)
        self.assertIn("2026", tab.js("$('scopetext').textContent"))
        self.assertIn("week@", self.hash(tab))
        self.shot("dates-calendar-week")
        self.no_errors()

    def test_back_and_forward_move_the_window_and_the_calendar_follows(self):
        tab = self.start(self.SCOPE)
        self.assertEqual(tab.js("$('scopetext').textContent"), "Thu 19 Nov 2026")
        self.assertEqual(sorted(tab.js("CAL.recs.map(r => r.sid)")), ["local-deploy-0004", "local-teanotes-0003"])
        day = tab.js("CAL.recs.length")
        tab.click_on("#scopeback")
        tab.wait("SCOPE.at !== null && $('scopetext').textContent === 'Wed 18 Nov 2026' && CAL.state === 'ready' && CAL.plan && CAL.recs.length > 0")
        tab.click_on("#scopefwd")
        tab.wait("$('scopetext').textContent === 'Thu 19 Nov 2026' && CAL.state === 'ready' && CAL.recs.length === %d" % day)
        tab.key("[")
        tab.wait("$('scopetext').textContent === 'Wed 18 Nov 2026'")
        tab.key("]")
        tab.wait("$('scopetext').textContent === 'Thu 19 Nov 2026'")
        self.assertIn("day@2026-11-19", self.hash(tab))
        self.no_errors()

    def test_a_double_click_on_the_calendar_opens_the_popup_at_the_date_and_two_dates_set_the_scope(self):
        tab = self.start(self.SCOPE)
        tab.click_on("#scopegr [data-g=week]")
        tab.wait("SCOPE.gran === 'week' && CAL.state === 'ready' && CAL.plan")
        self.assertTrue(tab.js("$('scope-panel').hidden"))
        b = tab.js("(() => { const A = calAxis(); return [A.xAt(CAL.plan.t0 + (CAL.plan.t1 - CAL.plan.t0) * 0.7), TOP + 300]; })()")
        tab.js("document.querySelector('#g').dispatchEvent(new MouseEvent('dblclick', {clientX: %f, clientY: %f, bubbles: true, cancelable: true}))" % (b[0], b[1]))
        tab.wait("!$('scope-panel').hidden")
        self.assertRegex(tab.js("$('scope-from').value"), r"^2026-11-\d\d$")
        self.assertEqual(tab.js("$('scope-from').value"), tab.js("$('scope-to').value"))
        self.shot("dates-popup")
        tab.js("$('scope-from').value = '2026-11-18'; $('scope-to').value = '2026-11-20'")
        tab.click_on("#scope-apply")
        tab.wait("SCOPE.gran === 'range' && $('scope-panel').hidden && CAL.state === 'ready' && CAL.plan")
        self.assertEqual(tab.js("$('scopetext').textContent"), "Wed 18 Nov \u2013 Fri 20 Nov 2026")
        self.assertIn("range@2026-11-18..2026-11-20", self.hash(tab))
        self.assertEqual(tab.js("CAL.recs.every(r => r.t0 < SCOPE.to + 86400 && r.t1 >= SCOPE.from)"), True)
        self.shot("dates-range")
        self.no_errors()

    def test_every_view_asks_inside_the_scope(self):
        tab = self.open("&layout=calendar" + self.SCOPE, ready=False)
        tab.wait("CAL.state === 'ready'")
        win = tab.js("scWin(SCOPE)")
        tab.js("""(() => { const urls = []; const f = window.fetch; window.fetch = (u, o) => { urls.push(String(u)); return f(u, o); }; window.__urls = urls; return 1; })()""")
        tab.js("scopeRefresh()")
        tab.wait("CAL.state === 'ready'")
        tab.js("$('meaon').checked = true; meaSet(true)")
        tab.wait("MEA.ready && !MEA.busy")
        urls = tab.js("window.__urls")
        for route in ("calendar", "measures"):
            mine = [u for u in urls if "api/%s?" % route in u]
            self.assertTrue(mine, route)
            self.assertTrue(all("t0=%d" % win["t0"] in u and "t1=%d" % win["t1"] in u for u in mine), (route, mine))
        cols = tab.js("MEA.dims.context.length")
        self.assertEqual(cols, 24, "a day: one column an hour")
        self.assertTrue(all(r.get("t0") is None or r["t0"] < win["t1"] for r in tab.js("MEA.dims.family")))
        self.assertIn("Thu 19 Nov 2026", tab.js("$('meaon').closest('label').title"), "the label of the panel names the dates it shows")
        self.assertTrue(tab.js("getComputedStyle($('meaon').closest('label').querySelector('.scn')).display !== 'none'"))
        self.shot("dates-measures")
        self.no_errors()

    def test_the_graph_layouts_list_only_the_chats_of_the_dates_and_all_lists_every_chat(self):
        tab = self.open("&layout=grid" + self.SCOPE, ready=False)
        tab.wait("GRAPH.state === 'ready'")
        inside = tab.js("roots.length")
        self.assertEqual(sorted(tab.js("roots.map(a => a.session)")), ["local-deploy-0004", "local-teanotes-0003"])
        tab.click_on("#scopegr [data-g=all]")
        tab.wait("SCOPE.gran === 'all' && GRAPH.state === 'ready' && roots.length > %d" % inside)
        self.assertEqual(tab.js("roots.length"), 8)
        self.assertIn("scope=all", self.hash(tab))
        tab.js("location.reload()")
        tab.wait("GRAPH.state === 'ready' && SCOPE.gran === 'all' && roots.length === 8")
        self.no_errors()

    def test_a_scope_with_no_chat_says_so_and_does_not_move(self):
        tab = self.start("&scope=day@2026-01-05", empty=True)
        self.assertEqual(tab.js("CAL.plan.pieces.length"), 0)
        self.assertFalse(tab.js("SCOPE.auto"))
        self.assertEqual(tab.js("$('scopetext').textContent"), "Mon 5 Jan 2026")
        self.shot("dates-empty")
        self.no_errors()


class Phone(PageCase):
    """390 px wide, a touch screen: the level chip and the bar are in reach of a finger."""
    DISCLOSE = 4
    SIZE = (390, 844)
    TOUCH = True

    def test_layout_switches_are_reachable_on_a_phone(self):
        tab = self.open("&layout=grid")
        for kind in ("calendar", "radial", "treemap"):
            selector = f"#lay label:has([value={kind}])"
            box = tab.box(selector)
            self.assertLessEqual(box["x"] + box["w"], self.SIZE[0], kind)
            tab.tap(box["cx"], box["cy"])
            tab.wait(f"layout === '{kind}' && !dirty")
        self.no_errors()

    def test_a_finger_slides_the_bar(self):
        tab = self.open()
        chip = tab.box("#disclose")
        self.assertTrue(0 <= chip["x"] and chip["x"] + chip["w"] <= 390, "the chip is on the screen: %r" % chip)
        tab.tap(chip["cx"], chip["cy"])
        tab.wait("!$('disclose-panel').hidden && !$('disclose-four').hidden")
        b = tab.box("#disclose-slide")
        self.assertTrue(b["x"] >= 0 and b["x"] + b["w"] <= 390 and b["y"] + b["h"] <= 844, "the bar is on the screen: %r" % b)
        self.assertGreaterEqual(b["h"], 44)
        for row in tab.js("[...document.querySelectorAll('#disclose-levels .dl-row')].map(e => e.getBoundingClientRect().height)"):
            self.assertGreaterEqual(row, 44, "a level is a touch target")
        self.shot("phone-drag-bar")
        tab.swipe(b["x"] + 24, b["cy"], b["x"] + b["w"] - 6, b["cy"])
        tab.wait("DISCLOSE.level === 4")
        self.assertEqual(self.log()[-1]["how"], "drag")
        self.assertFalse(tab.js("$('disclose-banner').hidden"))
        lock = tab.box("#disclose-banner-lock")
        self.assertTrue(lock and lock["x"] + lock["w"] <= 390, "Lock now is on the screen: %r" % lock)
        self.shot("phone-level4")
        self.no_errors()


if __name__ == "__main__":
    unittest.main()
