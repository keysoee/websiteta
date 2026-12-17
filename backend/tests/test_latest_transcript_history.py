import unittest
from decimal import Decimal
from unittest.mock import patch

from app.database import Database


class MemoryCursor:
    def __init__(self, connection):
        self.connection = connection
        self.query = ""
        self.lastrowid = None

    def execute(self, query, params=None):
        self.query = " ".join(query.split())
        params = params or ()
        self.connection.executions.append((self.query, params))
        if self.query.startswith("DELETE FROM riwayat_pencocokan"):
            student_id = params[0]
            self.connection.history = [
                entry for entry in self.connection.history
                if entry["student_id"] != student_id
            ]
        elif self.query.startswith("INSERT INTO riwayat_pencocokan"):
            self.connection.next_id += 1
            self.lastrowid = self.connection.next_id
            self.connection.history.append({
                "student_id": params[0],
                "filename": params[1],
            })

    def fetchone(self):
        if "FROM data_mahasiswa" in self.query:
            return {"id_mahasiswa": 1}
        return None

    def fetchall(self):
        return []

    def close(self):
        pass


class MemoryConnection:
    def __init__(self):
        self.history = []
        self.next_id = 0
        self.executions = []

    def cursor(self, dictionary=False):
        return MemoryCursor(self)

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        pass


class LatestTranscriptHistoryTests(unittest.TestCase):
    def test_new_upload_replaces_previous_history_for_student(self):
        connection = MemoryConnection()
        database = Database()

        with patch.object(database, "_connect", return_value=connection):
            database.analyze_student_transcript("12345", [], "first.pdf")
            database.analyze_student_transcript("12345", [], "latest.pdf")

        self.assertEqual(
            connection.history,
            [{"student_id": 1, "filename": "latest.pdf"}],
        )

    def test_transcript_values_are_inserted_into_semantic_columns(self):
        connection = MemoryConnection()
        database = Database()
        courses = [{
            "code": "MK-1",
            "name": "Course 1",
            "credit": 3,
            "grade": "A-",
            "grade_point": 3.7,
            "weight": 3.7,
        }]

        with patch.object(database, "_connect", return_value=connection):
            database.analyze_student_transcript("12345", courses, "transcript.pdf")

        transcript_insert = next(
            (query, params)
            for query, params in connection.executions
            if query.startswith("INSERT INTO transkrip_nilai_ekstraksi")
        )
        self.assertIn(
            "(id_mahasiswa, kode_mk, nilai_angka, nilai_huruf, sks)",
            transcript_insert[0],
        )
        self.assertEqual(
            transcript_insert[1],
            (1, "MK-1", Decimal("3.7"), "A-", 3),
        )


if __name__ == "__main__":
    unittest.main()
