from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit, unquote
from dataclasses import replace
import json
import importlib.util
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'labs'), str(ROOT / 'tools')]
from common import git, run
from reader import valid_body
from release import Lab, START, check_sample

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
                # Optional annotated sibling sources have local explanations.
                if not target.is_relative_to(ROOT) and not target.exists():
                    self.assertTrue(href.startswith(('../linux/', '../C-lern/', '../k8s-learn/')))
                    continue
                self.assertTrue(target.is_file())
                if parsed.fragment:
                    target_doc = doc if target == index else Document(target)
                    self.assertIn(unquote(parsed.fragment), target_doc.ids)

    def test_fixture_contract(self):
        data = ROOT / 'labs/fixtures'
        for fixture, expected in [('good', True), ('duplicate', False), ('nul', False), ('reordered', True)]:
            self.assertEqual(valid_body((data / f'{fixture}.txt').read_bytes()), expected, fixture)
        self.assertTrue(valid_body(b'103\n102\n101'))
        for body in (b'', b'101\r\n102\n103\n', b'101\n102\n103\n\n', b'101\n102\n104'):
            self.assertFalse(valid_body(body))

    def test_experiments(self):
        commands = [('git_objects.py',), ('replay.py',)] + [
            ('experiments.py', name) for name in ('ci', 'build', 'identity', 'quality', 'rollout', 'gitops', 'supply')]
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
            self.assertEqual(manifest['source'], data['tag_target'])
            self.assertEqual(manifest['digest'], data['stage']['digest'])
            self.assertEqual(manifest['digest'], data['prod_sim_digest_before_rollback'])
            self.assertNotEqual(manifest['digest'], data['dev_digest'])
            self.assertEqual(manifest['config'], data['stage']['config'])
            self.assertEqual(manifest['config'], data['prod_sim_config_before_rollback'])
            self.assertEqual(data['negative_controls'], {
                'bad_body': 'INVALID BODY', 'no_samples': 'HOLD', 'two_samples': 'HOLD'})
            self.assertEqual(len({s['interval'] for s in data['canary']}), 3)
            self.assertEqual(data['rollback']['reader'], ['GOOD', 'GOOD'])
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
            lab.stage(candidate)
            self.assertEqual(lab.promote(candidate, candidate, []), 'HOLD')
            self.assertEqual(git(lab.repo, 'tag', '--list', 'v1.1.0'), '')
            lab.prod = candidate
            with self.assertRaisesRegex(ValueError, 'stale baseline'):
                lab.gate(candidate, candidate)
