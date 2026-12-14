"""Offline state-machine tests; no real services, D-Bus or sysfs writes."""
from pathlib import Path
import sys
import tempfile
import unittest
from dataclasses import replace
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'packaging/iulinux-system/rootfs/usr/lib/iulinux/power_coordinator'))
from coordinator import Coordinator, Journal, Snapshot, Busy, Stale


class TestCoordinator(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.journal = Journal(self.directory)
        self.addCleanup(self.journal.close)
        self.backend = Mock()
        self.initial = Snapshot(':1.5', True, 'Quiet', 'quiet', {'Quiet':'quiet', 'Performance':'performance'}, frozenset({'quiet','performance'}))
        self.final = replace(self.initial, native='Performance', platform='performance')
        self.backend.snapshot.side_effect = [self.initial, self.final]
        self.events = []
        self.core = Coordinator(self.journal, self.backend, self.events.append)

    def test_generation_and_verified_transitions(self):
        generation = self.core.request('Performance', 0)
        self.assertEqual(generation, 1)
        self.assertEqual(self.core.process(generation).phase, 'Applied')
        self.assertEqual([s.phase for s in self.events], ['Requested','Pending','Applied'])
        self.backend.apply.assert_called_once_with('Performance', ':1.5')
        self.assertEqual(self.journal.load(), self.core.get())
        self.assertEqual(self.core.request('Quiet', 1), 2)

    def test_stale_and_busy_never_write(self):
        self.core.request('Performance', 0)
        with self.assertRaises(Stale): self.core.request('Quiet', 0)
        with self.assertRaises(Busy): self.core.request('Quiet', 1)
        self.core.process(0)
        self.backend.apply.assert_not_called()

    def test_conflicting_owner_never_writes(self):
        self.backend.snapshot.side_effect = [replace(self.initial, exclusive=False)]
        self.assertEqual(self.core.process(self.core.request('Performance', 0)).phase, 'Uncertain')
        self.backend.apply.assert_not_called()

    def test_missing_mapping_never_writes(self):
        self.assertEqual(self.core.process(self.core.request('Balanced', 0)).phase, 'Uncertain')
        self.backend.apply.assert_not_called()

    def test_firmware_mismatch_never_applied(self):
        self.backend.snapshot.side_effect = [self.initial, replace(self.final, platform='quiet')]
        self.assertEqual(self.core.process(self.core.request('Performance', 0)).phase, 'Uncertain')
        self.backend.apply.assert_called_once()

    def test_owner_change_never_applied(self):
        self.backend.snapshot.side_effect = [self.initial, replace(self.final, owner=':1.6')]
        self.assertEqual(self.core.process(self.core.request('Performance', 0)).phase, 'Uncertain')
        self.backend.apply.assert_called_once()

    def test_restart_retains_generation_never_replays(self):
        self.core.request('Performance', 0)
        self.journal.close()
        journal = Journal(self.directory)
        self.addCleanup(journal.close)
        restarted = Coordinator(journal, self.backend)
        self.assertEqual((restarted.get().generation, restarted.get().phase), (1,'Uncertain'))
        self.backend.apply.assert_not_called()
        self.assertEqual(restarted.request('Quiet', 1), 2)

    def test_duplicate_service_lock(self):
        with self.assertRaises(BlockingIOError): Journal(self.directory)

    def test_external_change_invalidates_without_retry(self):
        self.backend.snapshot.side_effect = [self.initial, self.final, self.initial]
        self.core.process(self.core.request('Performance', 0))
        self.assertEqual(self.core.reconcile().phase, 'Uncertain')
        self.backend.apply.assert_called_once()

    def test_backend_timeout_no_retry(self):
        self.backend.apply.side_effect = TimeoutError()
        self.assertEqual(self.core.process(self.core.request('Performance', 0)).phase, 'Uncertain')
        self.core.process(1)
        self.backend.apply.assert_called_once()

    def test_already_matching_verified_without_write(self):
        self.backend.snapshot.side_effect = [self.final, self.final]
        self.assertEqual(self.core.process(self.core.request('Performance', 0)).phase, 'Applied')
        self.backend.apply.assert_not_called()

    def test_corrupt_journal_never_resets_generation(self):
        self.core.request('Performance', 0)
        self.journal.path.write_text('not json')
        with self.assertRaises(ValueError): Coordinator(self.journal, self.backend)
        self.backend.apply.assert_not_called()

    def test_incomplete_journal_never_resets_generation(self):
        self.core.request('Performance', 0)
        self.journal.path.write_text('{}')
        with self.assertRaises(ValueError): Coordinator(self.journal, self.backend)

    def test_journal_failure_disables_instance_without_writes(self):
        self.journal.save = Mock(side_effect=OSError('disk full'))
        with self.assertRaises(OSError): self.core.request('Performance', 0)
        with self.assertRaises(RuntimeError): self.core.request('Performance', 0)
        with self.assertRaises(RuntimeError): self.core.process(1)
        with self.assertRaises(RuntimeError): self.core.get()
        self.backend.apply.assert_not_called()
