from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from threading import Event, Lock
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'labs'))
from common import git
from release import INTERVAL, Lab, START


class Canary(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.lab = Lab(Path(temp.name))
        self.baseline = self.lab.prod
        self.candidate = self.lab.candidate(('PR-11',))
        self.lab.stage(self.candidate)
        self.round = self.lab.open_canary(self.candidate, START)
        self.cutoff = START + 3 * INTERVAL

    def observe(self, minute):
        return self.lab.observe_canary(self.round, START + timedelta(minutes=minute))

    def decide(self, now, samples=()):
        return self.lab.promote(self.candidate, self.candidate, self.round,
                                now=now, samples=samples)

    def assert_untouched(self):
        self.assertEqual(self.lab.prod, self.baseline)
        self.assertEqual(git(self.lab.repo, 'tag', '--list'), self.baseline.tag)

    def test_omitted_failure_cannot_promote(self):
        good = [self.observe(i) for i in (0, 10, 20)]
        bad = self.observe(31)
        now = self.cutoff + timedelta(minutes=2)
        self.assertEqual(self.decide(now, good + [bad]), 'ABORT')
        self.assertEqual(self.decide(now, good), 'ABORT')
        self.assert_untouched()
        before = self.lab.canary_evidence(self.round)
        self.assertEqual(len(before['receipts']), 4)
        self.assertEqual(before['decision'], 'ABORT')
        with self.assertRaisesRegex(ValueError, 'round closed'):
            self.observe(0)
        with self.assertRaisesRegex(ValueError, 'new window'):
            self.lab.open_canary(self.candidate, self.cutoff)
        first = self.round
        self.round = self.lab.open_canary(self.candidate, START + 4 * INTERVAL)
        with self.assertRaisesRegex(ValueError, 'not bound to round'):
            self.decide(START + 4 * INTERVAL, good)
        clean = [self.observe(i) for i in (60, 40, 50)]
        builds = self.lab.build_count
        closing = START + 7 * INTERVAL
        with self.assertRaisesRegex(ValueError, 'not bound to round'):
            self.decide(closing, [replace(clean[0])])
        self.assertEqual(self.decide(closing, clean[::-1]), 'PASS')
        self.assertEqual(self.decide(closing), 'PASS')
        self.assertEqual(self.lab.canary_evidence(first), before)
        self.assertEqual(self.lab.prod, self.candidate)
        self.assertEqual(self.lab.build_count, builds)
        self.assertEqual(git(self.lab.repo, 'rev-parse', self.candidate.tag + '^{}'),
                         self.candidate.source)

    def test_exposure_and_retries(self):
        self.assertEqual(self.decide(START), 'HOLD')
        for _ in range(3):
            self.observe(0)
        self.observe(10)
        self.assertEqual(self.decide(START + 2 * INTERVAL), 'HOLD')
        self.assertEqual(self.decide(self.cutoff), 'ABORT')
        self.assert_untouched()

    def test_bad_receipts(self):
        for index, (name, mutate) in enumerate({
                'exact deadline': lambda s: replace(s, visible=s.interval + INTERVAL),
                'post cutoff': lambda s: replace(s, visible=s.interval + 2 * INTERVAL),
                'stale key': lambda s: replace(s, observed_interval=s.interval - INTERVAL),
                'foreign source': lambda s: replace(s, source='foreign'),
                'malformed': lambda s: replace(s, visible=None),
                'invalid body': lambda s: replace(s, body=b'101\n102\n102\n'),
        }.items()):
            with self.subTest(reason=name):
                opening = START + index * 3 * INTERVAL
                cutoff = opening + 3 * INTERVAL
                if index:
                    self.round = self.lab.open_canary(self.candidate, opening)
                for i in range(3):
                    self.observe(index * 30 + i * 10)
                sample = self.lab.reader(self.candidate, cutoff - INTERVAL)
                receipt = mutate(sample)
                with patch.object(self.lab, 'reader', return_value=receipt):
                    self.lab.observe_canary(self.round, sample.interval)
                self.assertEqual(self.decide(cutoff), 'ABORT')
                self.assert_untouched()

    def test_decision_excludes_racing_writer(self):
        for minute in (0, 10, 20):
            self.observe(minute)
        self.assertEqual(self.decide(self.cutoff - timedelta(seconds=1)), 'HOLD')
        deciding, blocked, resume = Event(), Event(), Event()
        gate = self.lab.gate
        lock = Lock()

        class ObservedLock:
            def __enter__(self):
                if not lock.acquire(blocking=False):
                    blocked.set()
                    lock.acquire()

            def __exit__(self, *_):
                lock.release()

        def pause(*args):
            deciding.set()
            self.assertTrue(resume.wait(5))
            gate(*args)

        with (patch.object(self.lab, '_canary_lock', ObservedLock()),
              patch.object(self.lab, 'gate', side_effect=pause), ThreadPoolExecutor(2) as pool):
            decision = pool.submit(self.decide, self.cutoff)
            try:
                self.assertTrue(deciding.wait(5))
                writer = pool.submit(self.observe, 31)
                self.assertTrue(blocked.wait(5))
            finally:
                resume.set()
            self.assertEqual(decision.result(5), 'PASS')
            with self.assertRaisesRegex(ValueError, 'round closed'):
                writer.result(5)
