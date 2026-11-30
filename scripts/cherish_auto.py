#!/usr/bin/env python3
"""Cherish Journal daily auto-publish (launchd com.pati.genseo-cherish, 07:45 ICT). Calendar rows with approval=auto only.

  1. run_store --apply --generate --hold for the day (default: tomorrow, ICT). Every run_store gate runs (template rules machine,
     hero budget/hero_set, number/fact checks, product-handle guard, isolation guard). Articles are created UNPUBLISHED.
  2. Fidelity gate per held post on a hidden noindex journal-qa copy: gate selftest first, noindex read in Chrome, copies deleted after.
  3. PASS -> publish, read back, gate again on the real URL (FAIL -> unpublish). Any failure leaves the article unpublished.
  4. ~/PATI/work/cherish-seo/daily/<run date>.md lists the published links and every row that did not publish.

  /usr/bin/python3 cherish_auto.py [--day YYYY-MM-DD] [--skip-generate]
The MAIN theme is read, never written. No Wellness Nest path is touched.
"""
import argparse
import csv
import datetime as dt
import fcntl
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from store_profiles import Profile, StoreGuardError, ROOT, require  # noqa: E402
import run_store  # noqa: E402

ICT = ZoneInfo('Asia/Ho_Chi_Minh')
PY = '/usr/bin/python3'  # has bs4, Playwright, Pillow, numpy
QA_PY = '/opt/homebrew/bin/python3'  # qa_stage -> the shared store adapter needs Python 3.10+ (3.9 fails on `str | None`)
SKILL = Path.home()/'.claude/skills/shopify-article-template-genseo/scripts'
WORK = Path.home()/'PATI/work/cherish-seo'
GATE_PROFILE = WORK/'genseo-auto/store.json'
STATE = ROOT/'state'/'cherish'


def log(*a):
    print(dt.datetime.now(ICT).strftime('%H:%M:%S'), *a, flush=True)


# Values the Journal shell prints from metafields and theme settings, never from the writer's page (the day-23 truth pages carry the same).
# ponytail: constants mirror the live shell; change them with the theme (journal shell snippet, band guarantee setting).
SHELL_IMG = {'width': '1122', 'height': '1402', 'sizes': '(min-width:1100px) 720px, 100vw', 'loading': 'eager'}
SHIP_LINE = '100 nights from delivery · you keep it · no return postage · free standard shipping on 4+ items · fulfilled and shipped in the US in 1–3 working days on average, with tracking'


def set_attrs(tag, attrs):
    for key, value in attrs.items():
        tag, n = re.subn(rf'\s{key}="[^"]*"', f' {key}="{value}"', tag)
        tag = tag if n else tag.replace('<img', f'<img {key}="{value}"', 1)
    return tag


def shell_owned(page):
    """The truth page as the shell prints it: hero and card image boxes, band guarantee line, sticky bar (from journal.pick)."""
    # Match journal_fields' publisher-owned note; leave competitor prose untouched.
    page = re.sub(r'<p class="meta">.*?</p>', lambda m: re.sub(
        r'(<span>)[^<]*competitor[^<]*(</span>)', r'\1Facts checked against our product pages\2',
        m.group(0), flags=re.I), page, flags=re.S)
    hero = {k: SHELL_IMG[k] for k in ('width', 'height')}
    page = re.sub(r'(<figure class="hero">\s*)(<img\b[^>]*>)', lambda m: m.group(1) + set_attrs(m.group(2), hero), page, count=1)
    def card(m, widths):   # the shell prints the image URL list per card type: pick 300/600/1200 (src 600), mini 200/400/800 (src 400)
        base = re.search(r'src="([^"]+?)(?:&(?:amp;)?width=\d+)?"', m.group(2)).group(1)   # slot 5 2026-11-05: writer src had no width
        base += '' if '?' in base else '?'
        srcset = ', '.join(f'{base}&amp;width={w} {w}w' for w in widths)
        return m.group(1) + set_attrs(m.group(2), dict(SHELL_IMG, src=f'{base}&amp;width={widths[1]}', srcset=srcset))
    page = re.sub(r'(<div class="pick"[^>]*>\s*)(<img\b[^>]*>)', lambda m: card(m, (300, 600, 1200)), page)
    # band minis only: style 3 also uses .mini inside the article, which the shell prints as written
    page = re.sub(r'<section class="band".*?</section>', lambda b: re.sub(r'(<div class="mini"[^>]*>\s*)(<img\b[^>]*>)', lambda m: card(m, (200, 400, 800)), b.group(0)), page, flags=re.S)
    page = re.sub(r'(<section class="band"[^>]*>.*?<p class="small">).*?(</p>)', lambda m: m.group(1) + SHIP_LINE + m.group(2), page, count=1, flags=re.S)
    # shell prints two things a writer page can lack (slots 3 and 5, 2026-11-06 gate fails): the band guarantee line and the rail TOC
    band = re.search(r'<section class="band"[^>]*>.*?</section>', page, re.S)
    if band and 'class="small"' not in band.group(0):
        page = page[:band.end() - len('</section>')] + f'<p class="small">{SHIP_LINE}</p>' + page[band.end() - len('</section>'):]
    inline = re.search(r'<details class="toc inline">.*?<ol>(.*?)</ol>', page, re.S)
    if inline and '<details class="toc" open>' not in page and '<div class="rail-in">' in page:
        page = page.replace('<div class="rail-in">', '<div class="rail-in"><details class="toc" open><summary>In this guide</summary><ol>' + inline.group(1) + '</ol></details>', 1)
    if 'class="stick"' not in page:
        pick = re.search(r'<div class="pick"[^>]*>.*?<b>(.*?)</b>.*?<a class="btn" href="(/products/[a-z0-9-]+)"', page, re.S)
        if pick:
            page = page.replace('</body>', f'<div class="stick" id="stick" aria-hidden="true"><b>{pick.group(1)}</b><a class="btn" href="{pick.group(2)}" tabindex="-1">See it</a></div>\n</body>', 1)
    # These fields are plain text or product handles in journal_fields, not HTML/URLs.
    from journal_fields import norm
    def shell_fragment(match):
        fragment = re.sub(
            r'(<a\b[^>]*href=")(?:https://thecherishcompany\.com)?(/products/[a-z0-9-]+)(?:[?#][^"]*)?(")',
            r'\1\2\3', match.group(0))
        if fragment.startswith('<section'):
            fragment = re.sub(r'(<h2\b[^>]*>.*?</h2>\s*<p\b[^>]*>)(.*?)(</p>)',
                              lambda m: m[1] + html.escape(norm(m[2]), quote=False) + m[3],
                              fragment, count=1, flags=re.S)
        if fragment.startswith('<div'):
            fragment = re.sub(r'(<a\b[^>]*class="btn"[^>]*>).*?(</a>)',
                              r'\1See it\2', fragment, count=1, flags=re.S)
        return fragment
    page = re.sub(r'<aside\b[^>]*class="rail"[^>]*>.*?</aside>|<section\b[^>]*class="band"[^>]*>.*?</section>|<div\b[^>]*class="stick"[^>]*>.*?</div>', shell_fragment, page, flags=re.S)
    def publisher_url(match):
        graph = json.loads(match.group(1))
        for node in graph.get('@graph', []):
            if node.get('@type') == 'BlogPosting' and isinstance(node.get('publisher'), dict):
                node['publisher'].setdefault('url', '')
        return '<script type="application/ld+json">' + json.dumps(graph) + '</script>'
    return re.sub(r'<script type="application/ld\+json">(.*?)</script>', publisher_url, page, flags=re.S)

def shell_contract_self_test():
    from bs4 import BeautifulSoup
    page = ('<article><a href="/products/socks?variant=1">Keep body link</a></article>'
            '<aside class="rail"><div class="pick"><a class="btn" href="/products/socks?variant=1">Socks</a></div></aside>'
            '<section class="band"><h2>Pick</h2><p>Read <a href="/collections/all">more</a> today.</p></section>'
            '<div class="stick"><a class="btn" href="https://thecherishcompany.com/products/socks">See socks</a></div>'
            '<script type="application/ld+json">{"@graph":[{"@type":"BlogPosting","publisher":{"name":"Cherish"}}]}</script>')
    out = shell_owned(page)
    soup = BeautifulSoup(out, 'html.parser')
    assert soup.article.a['href'] == '/products/socks?variant=1'
    assert soup.select_one('aside a')['href'] == '/products/socks'
    assert soup.select_one('section p').get_text() == 'Read more today.'
    assert not soup.select_one('section p a')
    assert soup.select_one('.stick a').get_text() == 'See it'
    assert json.loads(soup.script.string)['@graph'][0]['publisher']['url'] == ''
    assert shell_owned(out) == out
    print('shell contract self-test PASS')

def gate_page(page, template, title=None):
    """The fidelity gate's truth page: the writer's filled template with the approved CSS and the approved sticky-bar script
    (minus the preview label toggle, whose button the writer removed)."""
    style = re.search(r'<style\b[^>]*>.*?</style>', template, re.S).group(0)
    script = re.findall(r'<script>(.*?)</script>', template, re.S)[-1]
    script = '\n'.join(line for line in script.split('\n') if "getElementById('tgl')" not in line)
    marker = '<!-- Approved CSS is inserted by the runner. -->'
    page = page.replace(marker, style, 1) if marker in page else page.replace('</head>', style + '</head>', 1)
    require(style in page and '</body>' in page, 'Gate page assembly failed')
    page = shell_owned(page)
    if title:   # the shell prints <title> from article.title (no global.title_tag is written); the writer may add a brand suffix
        page = re.sub(r'<title>[^<]*</title>', lambda m: f'<title>{html.escape(title, quote=False)}</title>', page, count=1)
    return page.replace('</body>', '<script>' + script + '</script>\n</body>', 1)


def noindex(url, tries=3):
    """robots meta as a real browser sees it (curl gets HTTP 429 on this store). Returns (ok, detail); fails closed.
    A non-200 answer or a browser error is retried after a pause (the store rate-limits right after a fidelity run),
    and the detail names the HTTP status or the error, so a blocked read never reads as 'no noindex'."""
    code = ('import sys,json\nfrom playwright.sync_api import sync_playwright\n'
            'with sync_playwright() as p:\n'
            ' b=p.chromium.launch(channel="chromium",args=["--disable-gpu"]); pg=b.new_page(); r=pg.goto(sys.argv[1],wait_until="domcontentloaded",timeout=90000)\n'
            ' m=pg.query_selector(\'meta[name="robots"]\'); print(json.dumps({"status": r.status if r else 0, "robots": m.get_attribute("content") if m else "", "title": pg.title()})); b.close()\n')
    detail = ''
    for attempt in range(tries):
        if attempt:
            time.sleep(30 * attempt)
        try:
            out = subprocess.run([PY, '-c', code, url], capture_output=True, text=True, timeout=180)
            res = json.loads((out.stdout.strip().splitlines() or ['{}'])[-1])
        except (subprocess.SubprocessError, ValueError) as error:
            detail = f'browser error: {error}'
            continue
        if not res:
            detail = 'browser error: ' + (out.stderr.strip().splitlines() or ['no output'])[-1][:200]
            continue
        if res['status'] != 200 or 'verif' in res.get('title', '').lower():   # Shopify bot check can answer 200 "Browser verification"
            detail = f"HTTP {res['status']} {res.get('title', '')!r}"
            continue
        return 'noindex' in res['robots'].lower(), f"robots={res['robots']!r}"
    return False, detail + f' after {tries} tries'


def fidelity(pairs, run_id, theme, qa_copy, rundir):
    """One retry with a fresh run id (a reused id replays old verdicts): an image that did not load is a network blip; a real difference fails twice."""
    ok, last = fidelity_once(pairs, run_id, theme, qa_copy, rundir)
    return (ok, last) if ok else fidelity_once(pairs, run_id + '-r2', theme, qa_copy, rundir)


def fidelity_once(pairs, run_id, theme, qa_copy, rundir):
    env = dict(os.environ, JOURNAL_PROFILE=str(GATE_PROFILE))
    env.pop('GATE_QA_COPY', None)
    if qa_copy:
        env['GATE_QA_COPY'] = '1'
    logf = rundir/f'gate-{run_id}.log'
    with logf.open('w') as f:
        try:   # 15 min cap: a hung capture must fail into the retry, not block the day (slot 2 2026-11-05 hung 20 min)
            code = subprocess.call([PY, '-I', str(SKILL/'fidelity_gate.py'), '--theme', str(theme), '--pairs', str(pairs),
                                    '--jobs', '2', '--run-id', run_id], stdout=f, stderr=subprocess.STDOUT, env=env, timeout=900)
        except subprocess.TimeoutExpired:
            f.write('\nGATE: FAIL (timeout 900 s)\n'); code = 124
    last = (logf.read_text().strip().splitlines() or [''])[-1]
    ok = code == 0 and 'GATE: PASS' in last
    return ok, last if ok else last + gate_why(Path(json.loads(GATE_PROFILE.read_text())['runs_dir'])/run_id)


def gate_why(run_dir):
    """The failing rules of a fidelity run, from its REPORT.md table and first dom.diff, so a FAIL names its cause."""
    report = run_dir/'REPORT.md'
    if not report.exists():
        return ' (no REPORT.md in ' + str(run_dir) + ')'
    heads, cells = None, []
    for line in report.read_text().splitlines():
        cols = [c.strip() for c in line.strip('|').split('|')]
        if cols[:2] == ['style', 'width']:
            heads = cols
        elif heads and len(cols) == len(heads) and 'FAIL' in line:
            cells.append(f"{cols[0]}@{cols[1]}: " + ', '.join(f'{h} {v}' for h, v in zip(heads[2:], cols[2:]) if 'FAIL' in v))
        elif heads and not line.startswith('|'):
            heads = None if cells else heads
    diff = next(iter(sorted(run_dir.glob('*/*/dom.diff'))), None)
    first = [l.strip() for l in diff.read_text().splitlines() if l[:1] in '-+' and l[:3] not in ('---', '+++')][:2] if diff else []
    return ' | ' + '; '.join(cells[:3]) + (' | dom: ' + ' => '.join(x[:160] for x in first) if first else '')


def qa_stage(cmd, rundir, targets=None):
    args = [QA_PY, str(SKILL/'qa_stage.py'), '--profile', str(GATE_PROFILE)] + (['--targets', str(targets)] if targets else []) + [cmd]
    out = subprocess.run(args, cwd=rundir, capture_output=True, text=True, timeout=900)
    (rundir/f'qa-{cmd}.log').write_text(out.stdout + out.stderr)
    require(out.returncode == 0, f'qa_stage {cmd} failed: ' + (out.stdout + out.stderr)[-400:])


def indexnow(urls):
    """Submit new posts to Bing (feeds ChatGPT search + Copilot) via Webmaster URL Submission API.
    ponytail: IndexNow key file cannot sit at Shopify root (Bing 403 on 301), so Bing API key (Keychain) instead;
    100 URLs/day quota, no retry; a failed submit only logs, the sitemap still covers the URL."""
    if not urls:
        return
    try:
        key = subprocess.run(['security', 'find-generic-password', '-a', 'pati', '-s', 'bing-webmaster-api-key', '-w'],
                             capture_output=True, text=True, check=True).stdout.strip()
        body = json.dumps({'siteUrl': 'https://thecherishcompany.com/', 'urlList': urls}).encode()
        req = urllib.request.Request(f'https://ssl.bing.com/webmaster/api.svc/json/SubmitUrlBatch?apikey={key}', data=body,
                                     method='POST', headers={'Content-Type': 'application/json; charset=utf-8'})
        log('bing submit', urllib.request.urlopen(req, timeout=30).getcode(), len(urls), 'urls')
    except Exception as error:
        log('bing submit FAILED', type(error).__name__, getattr(error, 'code', ''), error.read()[:200] if hasattr(error, 'read') else '')

def save_ledger(ledger):
    path = STATE/'articles.json'
    # Merge: a run_store write during this run (another slot) must survive (slot 5 2026-11-05 was lost on overwrite).
    disk = json.loads(path.read_text()) if path.exists() else {}
    ledger = {**disk, **ledger}
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(ledger, indent=2) + '\n')
    temp.replace(path)


def next_day(profile):
    """One calendar day per run, the first from today that still has an unpublished auto row (Kevin 2026-10-30).
    "Tomorrow" broke when earlier runs had already published days ahead: 29 and 30 Oct got no new post."""
    open_days = sorted({r['day'] for r in eligible_rows(profile)})
    return open_days[0] if open_days else dt.datetime.now(ICT).date().isoformat()


LOW_ROWS = 14  # two days at daily_volume 7


def eligible_rows(profile, today=None):
    """Unpublished approval=auto calendar rows from today on: the work the runner can still publish."""
    today = today or dt.datetime.now(ICT).date().isoformat()
    ledger_path = STATE/'articles.json'
    ledger = json.loads(ledger_path.read_text()) if ledger_path.exists() else {}
    rows = csv.DictReader(profile.read_context(profile.data['calendar']).splitlines())
    return [r for r in rows if r['day'] >= today and r['approval'] == 'auto'
            and not ledger.get(r['uniqueness_key'], {}).get('published')]


def incident(kind, shortfall, cause, action, checkpoint='next run 07:45 ICT (catch-up 09:45)'):
    """One Lark message per kind per ICT day through the existing GenSEO bot. Never raises."""
    try:
        subprocess.run(['/bin/bash', str(ROOT/'scripts'/'notify_lark.sh'), '--incident', 'cherish', kind,
                        shortfall, cause, action, checkpoint], timeout=60, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        log('incident not sent:', error)


def queue_check(profile, today=None):
    n = len(eligible_rows(profile, today=today))
    if n < LOW_ROWS:
        incident('queue-empty' if n == 0 else 'queue-low', f'{n} eligible calendar rows < {LOW_ROWS} (2 days at 7/day)',
                 'calendar.csv has too few unpublished approval=auto rows', 'add researched rows to genseo-400/calendar.csv')
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--day', default=None, help='Calendar day; default = first day from today with an unpublished auto row')
    ap.add_argument('--skip-generate', action='store_true', help='Gate and publish rows already held (no writer call)')
    args = ap.parse_args(argv)
    started = dt.datetime.now(ICT)
    profile = Profile('cherish')
    if args.day is None:
        # Catch-up runs (09:45, 11:45, 13:45, 15:45) retry until the day holds daily_volume posts (Kevin 2026-11-05: hit the target).
        report = WORK/'daily'/f'{started.date().isoformat()}.md'
        done = max(map(int, re.findall(r'· published: (\d+)', report.read_text())), default=0) if report.exists() else 0
        if done >= int(profile.data.get('daily_volume', 7)):
            log('daily target reached, skip'); return 0
        args.day = next_day(profile)
    require(profile.credential_domain() == 'uxfaue-s1.myshopify.com', 'Not the Cherish store')
    rows = [r for r in profile.calendar(args.day) if r['approval'] == 'auto']
    rundir = WORK/'genseo-auto/runs'/f"{args.day}-{started:%H%M}"
    rundir.mkdir(parents=True, exist_ok=True)
    notes, results = [], []
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE/'auto.lock').open('w') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise StoreGuardError('Another Cherish auto run is active')
        log('day', args.day, 'auto rows', len(rows))
        if rows and not args.skip_generate:
            try:
                code = run_store.main(['--store', 'cherish', '--day', args.day, '--apply', '--generate', '--hold'])
                log('run_store exit', code)
            except StoreGuardError as error:
                notes.append(f'run_store stopped: {error}')
        from store_publisher import Shopify
        api = Shopify(profile)
        api.identity()
        main_theme = next(t['id'] for t in api.request('/admin/api/2026-04/themes.json')['themes'] if t['role'] == 'main')
        ledger = json.loads((STATE/'articles.json').read_text())
        topics = {r['uniqueness_key']: r for r in rows}
        # A gate FAIL is retried on later runs (max 3 gate tries): runner fixes and flaky captures (lazy image) clear on a rerun.
        # ponytail: a structural writer error fails all 3; upgrade = regenerate the body and PUT it onto the held article.
        for e in ledger.values():
            if e.get('held') and not e['published'] and str(e.get('gate', '')).startswith('FAIL') and e.get('tries', 1) < 3:
                e['tries'] = e.get('tries', 1) + 1; e.pop('gate')
        held = {t: e for t, e in ledger.items() if t in topics and e.get('held') and not e['published'] and 'gate' not in e}
        domain, blog = profile.data['domain'], profile.data['blog_handle']
        if held:
            ok, last = fidelity_selftest(rundir)
            if not ok:
                notes.append('Fidelity gate selftest failed, nothing published: ' + last)
                held = {}
        targets = {e['handle']: str(e['id']) for e in held.values()}
        passed = {}
        if targets:
            (rundir/'targets.json').write_text(json.dumps(targets, indent=1))
            try:
                qa_stage('create', rundir, rundir/'targets.json')
                for topic, e in held.items():
                    row = topics[topic]
                    package = json.loads((ROOT/'stores/cherish/drafts'/f"{row['day']}-{row['slot']}.json").read_text())
                    template, _ = profile.template(row['style'])
                    tpl = rundir/f"style-{row['style']}-{e['handle']}.html"
                    tpl.write_text(gate_page(package['body_html'], template, package['title']))
                    qa_url = f"https://{domain}/blogs/{profile_gate()['qa_blog_handle']}/{e['handle']}"
                    hidden, why = noindex(qa_url)
                    log('noindex', row['slot'], e['handle'], why)
                    if not hidden:
                        e['gate'] = 'FAIL: QA copy noindex not proven: ' + why
                        continue
                    pairs = rundir/f"qa-{e['handle']}.json"
                    pairs.write_text(json.dumps([{'style': row['style'], 'slug': e['handle'], 'tpl': str(tpl),
                                                  'live_url': qa_url + '?preview_theme_id={theme}'}], indent=1))
                    ok, last = fidelity(pairs, f"auto-{args.day}-{row['slot']}-{started:%H%M}-qa", main_theme, True, rundir)
                    e['gate_run'] = f"auto-{args.day}-{row['slot']}-{started:%H%M}-qa"
                    log('gate', row['slot'], e['handle'], last)
                    if ok:
                        passed[topic] = tpl
                    else:
                        e['gate'] = 'FAIL: ' + last
            finally:
                qa_stage('delete', rundir)
        for topic, tpl in passed.items():
            e, row = held[topic], topics[topic]
            path = f"/admin/api/2026-04/blogs/{api.blog()}/articles/{e['id']}.json"
            url = f"https://{domain}/blogs/{blog}/{e['handle']}"
            try:
                api.request(path, {'article': {'id': e['id'], 'published': True}}, method='PUT')
                require(bool(api.request(path)['article'].get('published_at')), 'Publication status readback failed')
                pairs = rundir/f"live-{e['handle']}.json"
                pairs.write_text(json.dumps([{'style': row['style'], 'slug': e['handle'], 'tpl': str(tpl), 'url': url}], indent=1))
                ok, last = fidelity(pairs, f"auto-{args.day}-{row['slot']}-{started:%H%M}-live", main_theme, False, rundir)
                log('post-publish gate', row['slot'], e['handle'], last)
            except run_store.ROW_ERRORS as error:
                ok, last = False, f'publish step error: {error}'
            if ok:
                e.update(gate='PASS', published=True, url=url, published_on=dt.datetime.now(ICT).isoformat(timespec='seconds'))
            else:
                api.request(path, {'article': {'id': e['id'], 'published': False}}, method='PUT')
                require(not api.request(path)['article'].get('published_at'), 'Unpublish readback failed for ' + str(e['id']))
                e['gate'] = 'FAIL after publish (unpublished again): ' + last
        ledger.update(held)
        save_ledger(ledger)
        indexnow([e['url'] for e in held.values() if e.get('published') and e.get('url')])
        for topic, row in sorted(topics.items(), key=lambda kv: int(kv[1]['slot'])):
            results.append((row, ledger.get(topic)))
        failures = [json.loads(l) for l in (STATE/'failures.jsonl').read_text().splitlines()] if (STATE/'failures.jsonl').exists() else []
        failures = {f['slot']: f['error'] for f in failures if f['day'] == args.day and f['at'] >= started.isoformat(timespec='seconds')}
        write_daily(args.day, started, results, failures, notes, rundir)
    pub = sum(1 for _, e in results if e and e.get('published'))
    if rows and not pub:
        incident('batch-failed', f'0/{len(rows)} posts published for calendar day {args.day}',
                 '; '.join(notes)[:300] or 'every row failed a gate (see daily list)',
                 f'read {WORK}/daily/{started.date().isoformat()}.md and {rundir}')
    queue_check(profile)
    return 0 if all(e and e.get('published') for _, e in results) and not notes else 2


def profile_gate():
    return json.loads(GATE_PROFILE.read_text())


def fidelity_selftest(rundir):
    ok, last = selftest_once(rundir)
    return (ok, last) if ok else selftest_once(rundir)   # one retry: a control that fails on an unloaded image is a network blip


def selftest_once(rundir):
    env = dict(os.environ, JOURNAL_PROFILE=str(GATE_PROFILE))
    env.pop('GATE_QA_COPY', None)
    logf = rundir/'gate-selftest.log'
    with logf.open('w') as f:
        code = subprocess.call([PY, '-I', str(SKILL/'fidelity_gate.py'), '--selftest'], stdout=f, stderr=subprocess.STDOUT,
                               env=env, timeout=3600, cwd=rundir)
    last = (logf.read_text().strip().splitlines() or [''])[-1]
    return code == 0, last


def write_daily(day, started, results, failures, notes, rundir):
    out = WORK/'daily'/f'{started.date().isoformat()}.md'
    out.parent.mkdir(parents=True, exist_ok=True)
    pub = [(r, e) for r, e in results if e and e.get('published')]
    lines = [f'# Cherish Journal auto-publish — {started.date().isoformat()}', '',
             f'Calendar day {day} · approval=auto rows: {len(results)} · published: {len(pub)} · job `com.pati.genseo-cherish` · run `{rundir}`', '',
             '## Published', '']
    lines += [f"{i}. [{r['primary_keyword']}]({e['url']}) (slot {r['slot']}, style {r['style']})" for i, (r, e) in enumerate(pub, 1)] or ['None.']
    lines += ['', '## Not published (left unpublished, needs a look)', '']
    rest = []
    for r, e in results:
        if e and e.get('published'):
            continue
        why = (e or {}).get('gate') or failures.get(r['slot']) or ('held, not gated' if e else 'not written')
        admin = f" · [admin](https://admin.shopify.com/store/uxfaue-s1/content/articles/{e['id']})" if e else ''
        rest.append(f"- slot {r['slot']} `{r['primary_keyword']}`{admin}: {why}")
    lines += rest or ['None.']
    if notes:
        lines += ['', '## Run notes', ''] + [f'- {n}' for n in notes]
    text = '\n'.join(lines) + '\n'
    out.write_text((out.read_text() + '\n---\n\n' if out.exists() else '') + text)
    log('daily list', out)


def blocked(error):
    """A run that stops before its daily list: one incident, exit 1. A renamed approved input is 'missing-source'."""
    print('Cherish auto blocked:', str(error), file=sys.stderr)
    kind = 'missing-source' if 'Missing approved input' in str(error) else 'batch-failed'
    incident(kind, 'batch did not start or stopped early', str(error)[:300],
             'fix the named input or guard, then rerun scripts/cherish_auto.py')
    return 1

if __name__ == '__main__':
    try:
        sys.exit(main())
    except (StoreGuardError, subprocess.SubprocessError, OSError, json.JSONDecodeError) as error:
        sys.exit(blocked(error))
