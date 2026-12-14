import importlib.machinery
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

SCRIPT = (
    ROOT / "packaging/iulinux-repository"
    / "DEBIAN/postinst"
)

loader = importlib.machinery.SourceFileLoader(
    "repository_migration", str(SCRIPT)
)

spec = importlib.util.spec_from_loader(
    loader.name, loader
)

migration = importlib.util.module_from_spec(spec)
loader.exec_module(migration)


class RepositoryMigrationTests(unittest.TestCase):

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)

        self.root = Path(temp.name)
        self.owner = os.geteuid()

        self.legacy = self.root / migration.LEGACY
        self.canonical = self.root / migration.CANONICAL
        self.backup = self.root / migration.BACKUP

        self.original = (
            "deb [signed-by="
            + migration.KEY + "] "
            + migration.URI
            + " resolute-alpha main\n"
        )

    def run_migration(self, architecture="amd64"):
        return migration.migrate(
            self.root, self.owner, architecture
        )

    def test_exact_legacy_source(self):
        self.legacy.write_text(self.original)

        self.assertEqual(
            self.run_migration(), "migrated"
        )

        self.assertFalse(self.legacy.exists())
        self.assertEqual(
            self.backup.read_text(), self.original
        )

        self.assertEqual(
            self.canonical.read_text(),
            migration.canonical_text("amd64")
        )

    def test_existing_correct_deb822_source(self):
        self.legacy.write_text(self.original)

        expected = migration.canonical_text("amd64")
        self.canonical.write_text(expected)

        self.assertEqual(
            self.run_migration(), "migrated"
        )

        self.assertEqual(
            self.canonical.read_text(), expected
        )

    def test_idempotent_second_configuration(self):
        self.legacy.write_text(self.original)

        self.assertEqual(
            self.run_migration(), "migrated"
        )

        self.assertEqual(
            self.run_migration(), "no-legacy-source"
        )

        self.assertEqual(
            self.backup.read_text(), self.original
        )

    def test_custom_legacy_preserved(self):
        custom = self.original + "# User customization\n"
        self.legacy.write_text(custom)

        self.assertEqual(
            self.run_migration(),
            "custom-legacy-preserved"
        )

        self.assertEqual(
            self.legacy.read_text(), custom
        )

        self.assertFalse(self.canonical.exists())

    def test_custom_canonical_preserved(self):
        self.legacy.write_text(self.original)

        custom = (
            migration.canonical_text("amd64")
            + "Enabled: no\n"
        )

        self.canonical.write_text(custom)

        self.assertEqual(
            self.run_migration(),
            "custom-canonical-preserved"
        )

        self.assertTrue(self.legacy.exists())
        self.assertEqual(
            self.canonical.read_text(), custom
        )

    def test_existing_backup_preserved(self):
        self.legacy.write_text(self.original)
        self.backup.write_text("previous backup")

        self.assertEqual(
            self.run_migration(),
            "existing-backup-preserved"
        )

        self.assertEqual(
            self.backup.read_text(),
            "previous backup"
        )

        self.assertTrue(self.legacy.exists())

    def test_symbolic_link_rejected(self):
        target = self.root / "unrelated.list"
        target.write_text(self.original)

        self.legacy.symlink_to(target)

        with self.assertRaises(OSError):
            self.run_migration()

        self.assertEqual(
            target.read_text(), self.original
        )

        self.assertTrue(self.legacy.is_symlink())

    def test_unpublished_arm64_archive_rejected(self):
        self.legacy.write_text(self.original)

        self.assertEqual(
            self.run_migration("arm64"),
            "unsupported-archive-architecture"
        )

        self.assertTrue(self.legacy.exists())
        self.assertFalse(self.canonical.exists())

    def test_third_party_sources_unchanged(self):
        other = self.root / "ubuntu.sources"

        content = (
            "Types: deb\n"
            "Architectures: amd64 i386\n"
        )

        other.write_text(content)
        self.legacy.write_text(self.original)

        self.assertEqual(
            self.run_migration(), "migrated"
        )

        self.assertEqual(
            other.read_text(), content
        )

    def test_no_legacy_does_not_create_source(self):
        self.assertEqual(
            self.run_migration(), "no-legacy-source"
        )

        self.assertFalse(self.canonical.exists())


if __name__ == "__main__":
    unittest.main()
