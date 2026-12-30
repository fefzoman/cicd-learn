from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit, unquote
from dataclasses import replace
from datetime import datetime, timedelta
import json
import importlib.util
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'labs'), str(ROOT / 'tools')]
from common import git, run
from reader import exchange, valid_body
from release import Lab, START, check_sample, digest, encoded
from rollout import checked_report

# Python's standard library already registers 'site'; load our reader builder by path.
spec = importlib.util.spec_from_file_location('course_site', ROOT / 'tools/site.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class Document(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.references = []
        self.feed(path.read_text(encoding='utf-8'))
        self.close()

    def handle_starttag(self, tag, attrs):
        props = dict(attrs)
        if 'id' in props:
            self.ids.append(props['id'])
        for attr in ('href', 'src'):
            if attr in props:
                self.references.append(props[attr])
        for attr in ('aria-labelledby', 'aria-controls'):
            self.references.extend('#' + value for value in props.get(attr, '').split())


class Course(unittest.TestCase):
    def test_coverage_navigation_and_answers(self):
        modules = builder.modules()
        ids = [f'CI{i:02}' for i in range(1, 19)]
        self.assertEqual([row[0] for row in modules], ids)
        self.assertEqual([row[1] for row in modules], ['7'] * 7 + ['+'] + ['7'] + ['8'] * 9)
        self.assertEqual(sorted(p.stem for p in (ROOT / 'chapters').glob('*.html')), ids)
        page = (ROOT / 'index.html').read_text()
        self.assertEqual(page, builder.render())
        for index, chapter in enumerate(ids):
            with self.subTest(chapter=chapter):
                start = page.index(f'<article id="{chapter}"')
                body = page[start:page.index('</article>', start)]
                self.assertIn(f'id="{chapter}-lab"', body)
                self.assertIn(f'data-source="{chapter}-answer"', body)
                self.assertIn('<summary>Worked answer</summary><p>', body)
                self.assertIn(f'data-record="{chapter}"', body)
                self.assertIn(f'Previous: <a href="#{ids[index-1] if index else "home"}">', body)
                self.assertIn(f'Next: <a href="#{ids[index+1] if index+1 < len(ids) else "progress"}">', body)
                if chapter != 'CI08':
                    self.assertIn(f'href="#{chapter}-core">mechanism excerpt', body)
        intensive = page.split('aria-label="Intensive week order"', 1)[1].split('</nav>', 1)[0]
        self.assertNotIn('#CI08', intensive)
        layout = [intensive.index(f'href="#{i}"') for i in ids if i != 'CI08']
        self.assertEqual(layout, sorted(layout))
        self.assertIn('CI07 intensive lesson navigation"><span>Previous: <a href="#CI06">', page)

    def test_links_and_fragments(self):
        index = ROOT / 'index.html'
        doc = Document(index)
        self.assertEqual(len(doc.ids), len(set(doc.ids)))
        for href in set(doc.references):
            with self.subTest(link=href):
                parsed = urlsplit(href)
                if parsed.scheme:
                    self.assertEqual(parsed.scheme, 'https')
                    continue
                target = (ROOT / unquote(parsed.path)).resolve() if parsed.path else index
                parts = Path(unquote(parsed.path)).parts
                if (len(parts) >= 3 and parts[0] == '..' and parts[1] in (
                        'linux', 'c-learn', 'k8s-learn', 'docker-learn',
                        'observability-learn', 'terraform-learn', 'perfomance-learn', 'performance-learn')
                        and not (ROOT.parent / parts[1]).exists()):
                    self.skipTest(f'optional sibling not installed: {parts[1]}')
                self.assertTrue(target.is_file())
                if parsed.fragment:
                    target_doc = doc if target == index else Document(target)
                    self.assertIn(unquote(parsed.fragment), target_doc.ids)

    def test_ci18_performance_links(self):
        chapter = Document(ROOT / 'chapters/CI18.html')
        self.assertEqual([href for href in chapter.references if href.startswith('../')], [
            '../perfomance-learn/index.html#PERF20',
            '../performance-learn/index.html#PERF20',
        ])

    def test_standard_c_clone_link(self):
        href = '../c-learn/lessons/29-file-records.html#record-trace'
        self.assertIn(href, Document(ROOT / 'index.html').references)
        self.assertNotIn('/C-lern/', builder.render())
        with TemporaryDirectory() as temp:
            root = Path(temp) / 'cicd-learn'
            root.mkdir()
            lesson = Path(temp) / 'c-learn/lessons/29-file-records.html'
            lesson.parent.mkdir(parents=True)
            lesson.write_text('<h2 id="record-trace">Trace seen IDs</h2>')
            target = root / urlsplit(href).path
            self.assertEqual(target.resolve(), lesson.resolve())
            self.assertIn(urlsplit(href).fragment, Document(target).ids)

    def test_fixture_contract(self):
        data = ROOT / 'labs/fixtures'
        for fixture, expected in [('good', True), ('duplicate', False), ('nul', False), ('reordered', True)]:
            self.assertEqual(valid_body((data / f'{fixture}.txt').read_bytes()), expected, fixture)
        self.assertTrue(valid_body(b'103\n102\n101'))
        for body in (b'', b'101\r\n102\n103\n', b'101\n102\n103\n\n', b'101\n102\n104'):
            self.assertFalse(valid_body(body))

    def test_experiments(self):
        commands = [('git_objects.py',), ('replay.py',)] + [
            ('experiments.py', name) for name in ('ci', 'gitlab', 'build', 'identity', 'oci', 'plan',
                                                'quality', 'rollout', 'gitops', 'supply')]
        for script, *args in commands:
            with self.subTest(script=script, args=args):
                run(sys.executable, str(ROOT / 'labs' / script), *args, cwd=ROOT)

    def test_capstone_receipt_and_no_overwrite(self):
        with TemporaryDirectory() as temp:
            output = Path(temp) / 'receipt.json'
            cmd = (sys.executable, str(ROOT / 'labs/release.py'), '--evidence', str(output))
            run(*cmd, cwd=ROOT)
            original = output.read_bytes()
            run(*cmd, cwd=ROOT, status=1)
            self.assertEqual(output.read_bytes(), original)
            data = json.loads(original)
            manifest = data['manifest']
            self.assertTrue(data['simulation'])
            self.assertEqual(manifest['selected'], ['PR-11'])
            self.assertNotIn('extra.txt', data['selected_files'])
            self.assertTrue(data['group_rehearsal']['stale_after_hotfix'])
            self.assertEqual(data['hotfix_rehearsal']['selected'], ['PR-14'])
            self.assertEqual(data['hotfix_rehearsal']['files'], ['body.txt', 'fix.txt'])
            self.assertEqual(manifest['source'], data['tag_target'])
            self.assertEqual(manifest['digest'], data['stage']['digest'])
            self.assertEqual(manifest['digest'], data['prod_sim_digest_before_rollback'])
            self.assertEqual(manifest['build_id'], data['stage']['build_id'])
            self.assertEqual(manifest['build_id'], data['prod_sim_build_before_rollback'])
            self.assertNotEqual(manifest['digest'], data['dev_digest'])
            self.assertEqual(manifest['config'], data['stage']['config'])
            self.assertEqual(manifest['config'], data['prod_sim_config_before_rollback'])
            self.assertEqual(data['negative_controls'], {
                'bad_body': 'INVALID BODY', 'no_samples': 'HOLD', 'two_samples': 'HOLD'})
            self.assertEqual(data['manifest_revision'], digest(encoded(manifest)))
            aborted, passed = data['canary_rounds']
            self.assertEqual((aborted['decision'], passed['decision']), ('ABORT', 'PASS'))
            self.assertEqual(len(aborted['receipts']), 4)
            self.assertEqual(len({s['scheduled_utc'] for s in passed['receipts']}), 3)
            self.assertEqual(data['rollback']['reader'], ['GOOD', 'GOOD'])
            confirmation = data['rollback']['confirmations']
            first = data['rollback']['first_verified']
            self.assertEqual(first['delivery_verdict'], 'GOOD')
            self.assertLess(first['scheduled_utc'], confirmation[0]['scheduled_utc'])
            self.assertLess(confirmation[0]['scheduled_utc'], confirmation[1]['scheduled_utc'])
            self.assertLess(data['rollback']['local_seconds'], 1200)
            self.assertNotEqual(data['rollback']['release']['digest'], manifest['digest'])
            self.assertNotEqual(data['rollback']['release']['config'], manifest['config'])

    def test_gate_refuses_substitution_and_stale_baseline(self):
        with TemporaryDirectory() as temp:
            lab = Lab(Path(temp))
            candidate = lab.candidate(('PR-11',))
            good = lab.reader(candidate)
            lab.samples[candidate] = replace(good, interval=START.replace(minute=10))
            self.assertEqual(check_sample(lab.samples[candidate]), 'STALE OR WRONG KEY')
            with self.assertRaisesRegex(ValueError, 'staging receipt'):
                lab.gate(candidate, candidate)
            substitution = replace(candidate, digest=lab.dev)
            lab.stage(substitution)
            with self.assertRaisesRegex(ValueError, 'artifact source differs'):
                lab.gate(substitution, substitution)
            wrong_build = replace(candidate, build_id=lab.prod.build_id)
            lab.stage(wrong_build)
            with self.assertRaisesRegex(ValueError, 'build identity differs'):
                lab.gate(wrong_build, wrong_build)
            lab.stage(candidate)
            round_id = lab.open_canary(candidate, START)
            self.assertEqual(lab.promote(candidate, candidate, round_id, now=START), 'HOLD')
            self.assertEqual(git(lab.repo, 'tag', '--list', 'v1.1.0'), '')
            change = lab.changes['PR-11']
            lab.changes['PR-11'] = replace(change, group='changed-after-review')
            with self.assertRaisesRegex(ValueError, 'selection metadata differs'):
                lab.gate(candidate, candidate)
            lab.changes['PR-11'] = change
            lab.prod = candidate
            with self.assertRaisesRegex(ValueError, 'stale baseline'):
                lab.gate(candidate, candidate)

    def test_assessment_fixtures_and_receipt_adapter(self):
        fixtures = ROOT / 'labs/fixtures'
        case = json.loads((fixtures / 'case-07.json').read_text())
        self.assertEqual(case['run']['event_sha'], case['run']['checkout'])
        self.assertEqual(set(case['trees'][case['proposed']['tree']])
                         - set(case['trees'][case['review']['tree']]), {'extra.txt'})
        case = json.loads((fixtures / 'case-08.json').read_text())
        expected = datetime.fromisoformat(case['expected']['scheduled_utc'])
        for observation, outcome in zip(case['observations'], ('STALE OR WRONG KEY', 'GOOD'), strict=True):
            body = (fixtures / observation['body']).read_bytes()
            observed = datetime.fromisoformat(observation['observed_utc'])
            result = checked_report([200, observation['http'], observation['source'],
                                     observation['reported_utc'], body.hex()], expected, observed, 'attempt-1')
            self.assertEqual(result['delivery_verdict'], outcome)
            self.assertEqual(result['body_verdict'], 'VALID')
        detection = datetime.fromisoformat(case['incident_detected_utc'])
        self.assertEqual((observed - detection).total_seconds(), 540)
        self.assertEqual(checked_report([200, 200, 'inventory', expected.isoformat(), b'101\n102\n102\n'.hex()],
                                        expected, observed, 'bad')['delivery_verdict'], 'INVALID BODY')
        self.assertEqual(exchange('inventory', START, 'attempt-1', None, None, 'MISSING'),
                         json.loads((fixtures / 'receipt-v1.json').read_text()))

    def test_recorded_rollout_windows(self):
        log = ROOT / 'evidence/minikube-rollout.jsonl'
        events = {row['step']: row for row in map(json.loads, log.read_text().splitlines())}
        self.assertEqual(events['detected']['http_status'], [200, 200])
        self.assertEqual(events['detected']['receipt']['delivery_verdict'], 'INVALID BODY')
        self.assertEqual(events['drift-returned']['receipt']['delivery_verdict'], 'INVALID BODY')
        restored, baseline = (events[id] for id in ('reverted-declaration', 'baseline'))
        self.assertEqual(restored['values'], baseline['values'])
        self.assertEqual(restored['runtime_config_id'], baseline['built_config_id'])
        self.assertGreater(len(restored['history']), len(baseline['history']))
        self.assertLess(events['mitigation']['elapsed_seconds'], 1200)
        windows = []
        for step in ('first-verified', 'confirmation-1', 'confirmation-2'):
            receipt = events[step]['receipt']
            self.assertEqual(receipt['delivery_verdict'], 'GOOD')
            start = datetime.fromisoformat(receipt['scheduled_utc'])
            observed = datetime.fromisoformat(receipt['observed_utc'])
            self.assertTrue(start <= observed < start + timedelta(minutes=10))
            windows.append(start)
        self.assertEqual(windows, [windows[0] + timedelta(minutes=i * 10) for i in range(3)])
        self.assertTrue(events['complete']['observed_kubernetes'])
        self.assertFalse(events['complete']['observed_argo'])
