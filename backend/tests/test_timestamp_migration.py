import unittest
from unittest.mock import patch

from app.database import Database


TABLES = {
    "aturan_pemetaan_nlp",
    "cpl",
    "data_mahasiswa",
    "hasil_rekomendasi_spk",
    "mata_kuliah",
    "mk_cpl",
    "okupasi_skkni",
    "profesi_okupasi",
    "riwayat_pencocokan",
    "skkni",
    "transkrip_nilai_ekstraksi",
    "user",
}


class MigrationCursor:
    def __init__(self, columns):
        self.columns = columns
        self.query = ""
        self.params = ()
        self.statements = []

    def execute(self, query, params=None):
        self.query = " ".join(query.split())
        self.params = params or ()
        self.statements.append(self.query)

    def fetchall(self):
        if "information_schema.TABLES" in self.query:
            return [(table,) for table in sorted(TABLES)]
        if "information_schema.COLUMNS" in self.query:
            return self.columns
        return []

    def close(self):
        pass


class MigrationConnection:
    def __init__(self, columns):
        self.test_cursor = MigrationCursor(columns)

    def cursor(self):
        return self.test_cursor

    def commit(self):
        pass

    def close(self):
        pass


class TimestampMigrationTests(unittest.TestCase):
    def test_adds_missing_timestamps_to_every_base_table(self):
        connection = MigrationConnection([
            (
                "riwayat_pencocokan",
                "created_at",
                "datetime",
                "YES",
                "CURRENT_TIMESTAMP",
                "DEFAULT_GENERATED",
            ),
        ])
        database = Database()

        with patch.object(database, "_connect", return_value=connection):
            database.initialize()

        statements = connection.test_cursor.statements
        for table in TABLES:
            for column in ("created_at", "updated_at", "deleted_at"):
                expected = f"ALTER TABLE `{table}` ADD COLUMN `{column}`"
                if table == "riwayat_pencocokan" and column == "created_at":
                    continue
                self.assertTrue(
                    any(statement.startswith(expected) for statement in statements),
                    f"{column} was not added to {table}",
                )
        self.assertIn(
            "UPDATE `riwayat_pencocokan` SET `created_at` = CURRENT_TIMESTAMP "
            "WHERE `created_at` IS NULL",
            statements,
        )
        self.assertIn(
            "ALTER TABLE `riwayat_pencocokan` MODIFY COLUMN `created_at` "
            "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP",
            statements,
        )

    def test_does_not_add_columns_that_already_exist(self):
        columns = []
        for table in TABLES:
            for column, extra in (
                ("created_at", "DEFAULT_GENERATED"),
                ("updated_at", "DEFAULT_GENERATED ON UPDATE CURRENT_TIMESTAMP"),
                ("deleted_at", ""),
            ):
                columns.append(
                    (
                        table,
                        column,
                        "datetime",
                        "YES" if column == "deleted_at" else "NO",
                        None if column == "deleted_at" else "CURRENT_TIMESTAMP",
                        extra,
                    )
                )
        connection = MigrationConnection(columns)
        database = Database()

        with patch.object(database, "_connect", return_value=connection):
            database.initialize()

        self.assertFalse(
            any("ADD COLUMN" in statement for statement in connection.test_cursor.statements)
        )


if __name__ == "__main__":
    unittest.main()
