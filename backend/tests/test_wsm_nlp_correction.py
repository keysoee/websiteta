import unittest
from decimal import Decimal
from unittest.mock import patch

import numpy as np

from app.database import (
    Database,
    calculate_wsm_score,
    is_skkni_active,
    preprocess_text,
)


class MappingCursor:
    def __init__(self, connection):
        self.connection = connection
        self.rows = []

    def execute(self, query, params=None):
        normalized_query = " ".join(query.split())
        if normalized_query.startswith("SELECT mk.kode_mk"):
            self.rows = self.connection.course_cpl_rows
        elif normalized_query.startswith("SELECT s.kode_unit_skkni"):
            self.rows = self.connection.skkni_rows
        elif normalized_query.startswith("SELECT DISTINCT os.kode_unit_skkni"):
            self.rows = self.connection.occupation_rows
        elif normalized_query.startswith("INSERT INTO aturan_pemetaan_nlp"):
            self.connection.inserted.append(params)

    def fetchall(self):
        return self.rows

    def close(self):
        pass


class MappingConnection:
    def __init__(self, course_cpl_rows, skkni_rows, occupation_rows):
        self.course_cpl_rows = course_cpl_rows
        self.skkni_rows = skkni_rows
        self.occupation_rows = occupation_rows
        self.inserted = []

    def cursor(self, dictionary=False):
        return MappingCursor(self)

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        pass


class DummyTfidfVectorizer:
    def __init__(self, **kwargs):
        pass

    def fit(self, corpus):
        return self

    def transform(self, documents):
        return documents


class WsmAndNlpCorrectionTests(unittest.TestCase):
    def test_all_a_scores_higher_than_all_c(self):
        weights = {"MK-1": 0.8, "MK-2": 0.6}
        all_a = calculate_wsm_score(weights, {"MK-1": 4.0, "MK-2": 4.0})
        all_c = calculate_wsm_score(weights, {"MK-1": 2.0, "MK-2": 2.0})

        self.assertGreater(all_a[1], all_c[1])
        self.assertAlmostEqual(all_a[1], 100.0)
        self.assertAlmostEqual(all_c[1], 50.0)

    def test_e_and_missing_courses_keep_weights_in_denominator(self):
        weights = {"MK-1": 0.8, "MK-2": 0.6, "MK-3": 0.4}
        complete = calculate_wsm_score(weights, {"MK-1": 4.0, "MK-2": 4.0, "MK-3": 4.0})
        with_e = calculate_wsm_score(weights, {"MK-1": 4.0, "MK-2": 0.0, "MK-3": 4.0})
        missing = calculate_wsm_score(weights, {"MK-1": 4.0})

        self.assertGreater(complete[1], with_e[1])
        self.assertGreater(with_e[1], missing[1])
        self.assertAlmostEqual(with_e[1], 66.67)

    def test_duplicate_course_weights_use_max_once(self):
        rows = [
            {"kode_mk": "MK-1", "kode_okupasi": "P-1", "similarity_score": 0.20},
            {"kode_mk": "MK-1", "kode_okupasi": "P-1", "similarity_score": 0.35},
            {"kode_mk": "MK-2", "kode_okupasi": "P-1", "similarity_score": 0.10},
        ]
        aggregate = {}
        for row in rows:
            if row["kode_okupasi"] == "P-1":
                code = row["kode_mk"]
                aggregate[code] = max(aggregate.get(code, 0.0), float(row["similarity_score"]))

        wsm, percentage, raw_numerator = calculate_wsm_score(
            aggregate,
            {"MK-1": 4.0, "MK-2": 4.0},
        )

        self.assertEqual(set(aggregate), {"MK-1", "MK-2"})
        self.assertAlmostEqual(wsm, 1.0)
        self.assertAlmostEqual(percentage, 100.0)
        self.assertAlmostEqual(raw_numerator, 0.45)

    def test_revoked_status_is_excluded_and_preprocessing_is_explicit(self):
        self.assertFalse(is_skkni_active("Dicabut"))
        self.assertFalse(is_skkni_active(" dicABut "))
        self.assertTrue(is_skkni_active("Berlaku"))
        processed = preprocess_text(
            "Menganalisis dan merancang Data System untuk organisasi!"
        )
        self.assertNotIn("dan", processed.split())
        self.assertTrue(processed)

    def test_nlp_mapping_persists_only_exact_pairs_and_keeps_each_score(self):
        connection = MappingConnection(
            course_cpl_rows=[
                {
                    "kode_mk": "MK-1",
                    "nama_mk": "Course 1",
                    "kode_cpl": "CPL-1",
                    "deskripsi_cpl": "Description 1",
                },
                {
                    "kode_mk": "MK-1",
                    "nama_mk": "Course 1",
                    "kode_cpl": "CPL-2",
                    "deskripsi_cpl": "Description 2",
                },
            ],
            skkni_rows=[
                {
                    "kode_unit_skkni": "SK-1",
                    "judul_unit": "Unit 1",
                    "deskripsi_skkni": "Description 1",
                    "status_uk": "Berlaku",
                },
                {
                    "kode_unit_skkni": "SK-2",
                    "judul_unit": "Unit 2",
                    "deskripsi_skkni": "Description 2",
                    "status_uk": "Berlaku",
                },
            ],
            occupation_rows=[
                {"kode_unit_skkni": "SK-1", "kode_okupasi": "P-1", "nama_okupasi": "Role"},
                {"kode_unit_skkni": "SK-1", "kode_okupasi": "P-1", "nama_okupasi": "Role"},
                {"kode_unit_skkni": "SK-2", "kode_okupasi": "P-1", "nama_okupasi": "Role"},
            ],
        )
        database = Database()
        scores = np.array([
            [0.09996, 0.09994],
            [0.09994, 0.34996],
        ])

        with (
            patch.object(database, "_connect", return_value=connection),
            patch(
                "sklearn.feature_extraction.text.TfidfVectorizer",
                DummyTfidfVectorizer,
            ),
            patch(
                "sklearn.metrics.pairwise.cosine_similarity",
                return_value=scores,
            ),
        ):
            result = database.generate_nlp_mapping()

        self.assertEqual(
            connection.inserted,
            [
                ("MK-1", "P-1", "CPL-1", "SK-1", Decimal("0.1")),
                ("MK-1", "P-1", "CPL-2", "SK-2", Decimal("0.35")),
            ],
        )
        self.assertEqual(result["imported"], 2)
        self.assertEqual(result["pairs"], 1)
        self.assertEqual(result["skipped"], 1)

        weights = {}
        for course_code, _, _, _, similarity in connection.inserted:
            weights[course_code] = max(weights.get(course_code, 0.0), float(similarity))
        self.assertEqual(weights, {"MK-1": 0.35})
        self.assertEqual(calculate_wsm_score(weights, {"MK-1": 4.0})[:2], (1.0, 100.0))

    def test_profile_cpl_and_skkni_details_are_unique_across_courses(self):
        mapping_rows = [
            {
                "kode_okupasi": "P-1",
                "kode_mk": course_code,
                "similarity_score": score,
                "kode_cpl": "CPL-1",
                "cpl_description": "CPL description",
                "kode_unit_skkni": "SK-1",
                "skkni_title": "SKKNI title",
                "skkni_description": "SKKNI description",
                "course_name": course_name,
            }
            for course_code, course_name, score in (
                ("MK-1", "Course 1", 0.2),
                ("MK-2", "Course 2", 0.3),
            )
        ]
        cpls, units = Database._build_nlp_details(
            mapping_rows,
            "P-1",
            {"MK-1", "MK-2"},
        )

        self.assertEqual([cpl["code"] for cpl in cpls], ["CPL-1"])
        self.assertEqual([unit["code"] for unit in units], ["SK-1"])
        self.assertEqual([cpl["code"] for cpl in units[0]["cpls"]], ["CPL-1"])
        self.assertEqual(units[0]["courses"], ["Course 1", "Course 2"])


if __name__ == "__main__":
    unittest.main()
