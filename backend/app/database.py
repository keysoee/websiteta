from __future__ import annotations

import json
import os
import re
from decimal import Decimal
from functools import lru_cache
from typing import Any

import mysql.connector
from mysql.connector import Error
import bcrypt
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from Sastrawi.Stemmer.StemmerFactory import StemmerFactory
from Sastrawi.StopWordRemover.StopWordRemoverFactory import StopWordRemoverFactory


_INDONESIAN_STOPWORDS = set(StopWordRemoverFactory().get_stop_words())
_ENGLISH_STOPWORDS = set(ENGLISH_STOP_WORDS)
_STOPWORDS = _INDONESIAN_STOPWORDS | _ENGLISH_STOPWORDS
_STEMMER = StemmerFactory().create_stemmer()


@lru_cache(maxsize=10000)
def stem_indonesian_word(word: str) -> str:
    return _STEMMER.stem(word)


def preprocess_text(text: str) -> str:
    folded = str(text or "").lower()
    tokens = re.findall(r"[a-z]+", folded)
    cleaned = [token for token in tokens if token not in _STOPWORDS]
    stemmed = [stem_indonesian_word(token) for token in cleaned]
    return " ".join(stemmed)


def is_skkni_active(status: str | None) -> bool:
    return not str(status or "").strip().lower() == "dicabut"


def calculate_wsm_score(
    mapping_weights: dict[str, float],
    grade_points: dict[str, float],
) -> tuple[float, float, float]:
    numerator = 0.0
    denominator = 0.0
    for course_code, weight in mapping_weights.items():
        performance = max(0.0, min(4.0, float(grade_points.get(course_code, 0.0)))) / 4.0
        numerator += float(weight) * performance
        denominator += float(weight)
    wsm_score = round(numerator / denominator, 4) if denominator else 0.0
    percentage = round(wsm_score * 100, 2)
    return wsm_score, percentage, numerator


TABLE_CONFIG = {
    "courses": {
        "table": "mata_kuliah",
        "pk": "kode_mk",
        "columns": ("kode_mk", "nama_mk"),
        "fields": ("code", "name"),
    },
    "cpl": {
        "table": "cpl",
        "pk": "kode_cpl",
        "columns": ("kode_cpl", "deskripsi_cpl", "referensi"),
        "fields": ("code", "description", "reference"),
    },
    "skkni": {
        "table": "skkni",
        "pk": "kode_unit_skkni",
        "columns": ("kode_unit_skkni", "judul_unit", "deskripsi_skkni", "status_uk"),
        "fields": ("code", "title", "description", "status_uk"),
    },
    "function_occupations": {
        "table": "profesi_okupasi",
        "pk": "kode_okupasi",
        "columns": ("kode_okupasi", "nama_okupasi"),
        "fields": ("code", "name"),
    },
}


class Database:
    def __init__(self) -> None:
        self.host = os.getenv("DB_HOST", "127.0.0.1")
        self.port = int(os.getenv("DB_PORT", "3306"))
        self.user = os.getenv("DB_USER", "root")
        self.password = os.getenv("DB_PASSWORD", "")
        self.name = os.getenv("DB_NAME", "job_matching")

        if not re.fullmatch(r"[A-Za-z0-9_]+", self.name):
            raise ValueError("DB_NAME hanya boleh berisi huruf, angka, dan underscore.")

    def _connect(self):
        return mysql.connector.connect(
            host=self.host,
            port=self.port,
            user=self.user,
            password=self.password,
            database=self.name,
        )

    def initialize(self) -> None:
        required_tables = {
            "mata_kuliah",
            "cpl",
            "mk_cpl",
            "skkni",
            "profesi_okupasi",
            "okupasi_skkni",
            "data_mahasiswa",
            "aturan_pemetaan_nlp",
            "user",
            "hasil_rekomendasi_spk",
            "transkrip_nilai_ekstraksi",
        }
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT TABLE_NAME FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE'",
                (self.name,),
            )
            existing = {row[0] for row in cursor.fetchall()}
            missing = sorted(required_tables - existing)
            if missing:
                raise RuntimeError(
                    "Tabel database yang dibutuhkan belum ada: " + ", ".join(missing)
                )
            cursor.execute(
                "CREATE TABLE IF NOT EXISTS riwayat_pencocokan ("
                "id_riwayat BIGINT UNSIGNED NOT NULL AUTO_INCREMENT, "
                "id_mahasiswa BIGINT UNSIGNED NOT NULL, "
                "nama_berkas VARCHAR(255) NOT NULL, "
                "courses_json JSON NOT NULL, "
                "profiles_json JSON NOT NULL, "
                "created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, "
                "updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP "
                "ON UPDATE CURRENT_TIMESTAMP, "
                "deleted_at DATETIME NULL DEFAULT NULL, "
                "PRIMARY KEY (id_riwayat), "
                "INDEX idx_riwayat_pencocokan_student_date "
                "(id_mahasiswa, created_at)"
                ") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"
            )
            existing.add("riwayat_pencocokan")
            cursor.execute(
                "SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, IS_NULLABLE, "
                "COLUMN_DEFAULT, EXTRA FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s",
                (self.name,),
            )
            columns: dict[str, dict[str, tuple[str, str, Any, str]]] = {}
            for table, column, data_type, nullable, default, extra in cursor.fetchall():
                columns.setdefault(table, {})[column] = (
                    str(data_type).lower(),
                    str(nullable).upper(),
                    default,
                    str(extra).upper(),
                )

            for table in sorted(existing):
                table_sql = f"`{table.replace('`', '``')}`"
                table_columns = columns.get(table, {})
                for column, definition in (
                    ("created_at", "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP"),
                    (
                        "updated_at",
                        "DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP "
                        "ON UPDATE CURRENT_TIMESTAMP",
                    ),
                    ("deleted_at", "DATETIME NULL DEFAULT NULL"),
                ):
                    metadata = table_columns.get(column)
                    if metadata is None:
                        cursor.execute(
                            f"ALTER TABLE {table_sql} "
                            f"ADD COLUMN `{column}` {definition}"
                        )
                        continue

                    data_type, nullable, default, extra = metadata
                    if column == "deleted_at":
                        needs_alter = data_type != "datetime" or nullable != "YES"
                    else:
                        if nullable == "YES":
                            cursor.execute(
                                f"UPDATE {table_sql} SET `{column}` = CURRENT_TIMESTAMP "
                                f"WHERE `{column}` IS NULL"
                            )
                        normalized_default = str(default or "").upper()
                        needs_alter = (
                            data_type != "datetime"
                            or nullable != "NO"
                            or "CURRENT_TIMESTAMP" not in normalized_default
                            or (
                                column == "updated_at"
                                and "ON UPDATE" not in extra
                            )
                        )
                    if needs_alter:
                        cursor.execute(
                            f"ALTER TABLE {table_sql} "
                            f"MODIFY COLUMN `{column}` {definition}"
                        )
            cursor.execute("SELECT id_user, password FROM `user`")
            for user_id, password in cursor.fetchall():
                if not str(password).startswith("$2"):
                    cursor.execute(
                        "UPDATE `user` SET password = %s WHERE id_user = %s",
                        (hash_password(str(password)), user_id),
                    )
            connection.commit()
        finally:
            cursor.close()
            connection.close()

    def list(self, name: str) -> list[dict[str, Any]]:
        if name == "occupations":
            return self._list_occupations()
        if name == "function_occupations":
            return self._list_profession_occupations()
        if name == "students":
            return self._list_students()
        if name == "courses":
            return self._list_courses()

        config = TABLE_CONFIG[name]
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            expressions = [
                f"`{column}` AS `{field}`"
                for column, field in zip(config["columns"], config["fields"])
            ]
            cursor.execute(
                f"SELECT `{config['pk']}` AS `id`, {', '.join(expressions)} "
                f"FROM `{config['table']}` ORDER BY `{config['pk']}`"
            )
            return list(cursor.fetchall())
        finally:
            cursor.close()
            connection.close()

    def list_course_names(self) -> list[dict[str, str]]:
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT kode_mk AS code, nama_mk AS name "
                "FROM mata_kuliah ORDER BY kode_mk"
            )
            return list(cursor.fetchall())
        finally:
            cursor.close()
            connection.close()

    def match_course_name(
        self,
        transcript_name: str,
        course_lookup: list[dict[str, str]],
    ) -> dict[str, str] | None:
        for course in course_lookup:
            normalized_course = re.sub(
                r"[^a-z0-9]+",
                " ",
                str(course["name"]).lower(),
            ).strip()
            if normalized_course and normalized_course in transcript_name:
                return course
        for course in course_lookup:
            normalized_course = re.sub(
                r"[^a-z0-9]+",
                " ",
                str(course["name"]).lower(),
            ).strip()
            course_words = set(normalized_course.split())
            transcript_words = set(transcript_name.split())
            overlap = course_words & transcript_words
            if len(course_words) >= 2 and len(overlap) / len(course_words) >= 0.75:
                return course
        return None

    def analyze_student_transcript(
        self,
        nim: str,
        courses: list[dict[str, Any]],
        filename: str,
    ) -> dict[str, Any]:
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT id_mahasiswa FROM data_mahasiswa WHERE nim = %s",
                (nim,),
            )
            student = cursor.fetchone()
            if student is None:
                raise ValueError("NIM mahasiswa tidak ditemukan.")
            student_id = student["id_mahasiswa"]

            cursor.execute(
                "DELETE FROM transkrip_nilai_ekstraksi WHERE id_mahasiswa = %s",
                (student_id,),
            )
            cursor.execute(
                "DELETE FROM hasil_rekomendasi_spk WHERE id_mahasiswa = %s",
                (student_id,),
            )

            extracted = []
            for course in courses:
                grade_point = round(float(course["grade_point"]), 2)
                cursor.execute(
                    "INSERT INTO transkrip_nilai_ekstraksi "
                    "(id_mahasiswa, kode_mk, nilai_angka, nilai_huruf, sks) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (
                        student_id,
                        course["code"],
                        Decimal(str(grade_point)),
                        course["grade"],
                        int(course["credit"]),
                    ),
                )
                extracted.append({
                    "code": course["code"],
                    "name": course["name"],
                    "credit": course["credit"],
                    "grade": course["grade"],
                    "grade_point": grade_point,
                    "weight": course["weight"],
                })

            student_grade_points = {
                course["code"]: float(course["grade_point"])
                for course in courses
            }
            cursor.execute(
                "SELECT m.kode_mk, m.kode_okupasi, m.similarity_score, "
                "m.kode_cpl, c.deskripsi_cpl AS cpl_description, "
                "m.kode_unit_skkni, s.judul_unit AS skkni_title, "
                "s.deskripsi_skkni AS skkni_description, "
                "mk.nama_mk AS course_name, s.status_uk AS skkni_status "
                "FROM aturan_pemetaan_nlp m "
                "JOIN mata_kuliah mk ON mk.kode_mk = m.kode_mk "
                "LEFT JOIN cpl c ON c.kode_cpl = m.kode_cpl "
                "LEFT JOIN skkni s ON s.kode_unit_skkni = m.kode_unit_skkni"
                " WHERE (s.status_uk IS NULL OR LOWER(TRIM(s.status_uk)) != 'dicabut')"
            )
            mapping_rows = list(cursor.fetchall())

            profession_scores: dict[str, dict[str, Any]] = {}
            cursor.execute(
                "SELECT kode_okupasi, nama_okupasi "
                "FROM profesi_okupasi"
            )
            professions = list(cursor.fetchall())

            for profession in professions:
                occupation_code = profession["kode_okupasi"]
                occupation_name = profession["nama_okupasi"]
                mapping_weights: dict[str, float] = {}

                for mapping in mapping_rows:
                    if mapping["kode_okupasi"] != occupation_code:
                        continue
                    course_code = mapping["kode_mk"]
                    similarity = float(mapping["similarity_score"])
                    mapping_weights[course_code] = max(
                        mapping_weights.get(course_code, 0.0),
                        similarity,
                    )

                if not mapping_weights:
                    continue
                wsm_score, percentage, raw_numerator = calculate_wsm_score(
                    mapping_weights,
                    student_grade_points,
                )
                matched_courses = []
                for course_code, similarity in sorted(mapping_weights.items()):
                    grade_point = float(student_grade_points.get(course_code, 0.0))
                    matched_courses.append({
                        "code": course_code,
                        "weight": similarity,
                        "similarity": similarity,
                        "grade_point": grade_point,
                    })
                cpls, skkni_units = self._build_nlp_details(
                    mapping_rows,
                    occupation_code,
                    {course["code"] for course in matched_courses},
                )
                profession_scores[occupation_code] = {
                    "code": occupation_code,
                    "name": occupation_name,
                    "description": "Profesi yang direkomendasikan berdasarkan nilai kinerja akademik ternormalisasi dan bobot kemiripan NLP.",
                    "color": "#0284c7",
                    "wsm": wsm_score,
                    "percentage": percentage,
                    "_raw_numerator": raw_numerator,
                    "matched_courses": matched_courses,
                    "cpls": cpls,
                    "skkni_units": skkni_units,
                }

            ranked = sorted(
                profession_scores.values(),
                key=lambda item: (
                    -item["percentage"],
                    -item["_raw_numerator"],
                ),
            )
            for rank, profession in enumerate(ranked, start=1):
                cursor.execute(
                    "INSERT INTO hasil_rekomendasi_spk "
                    "(id_mahasiswa, kode_okupasi, skore_totalwsm, "
                    "persentase_kecocokan, peringkat) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (
                        student_id,
                        profession["code"],
                        Decimal(str(profession["wsm"])),
                        Decimal(str(profession["percentage"])),
                        rank,
                    ),
                )

            profiles = []
            for profession in ranked:
                profiles.append({
                    "code": profession["code"],
                    "name": profession["name"],
                    "description": profession["description"],
                    "color": profession["color"],
                    "match": profession["percentage"],
                    "wsm": profession["wsm"],
                    "matched_courses": profession["matched_courses"],
                    "cpls": profession["cpls"],
                    "skkni_units": profession["skkni_units"],
                    "skills": [
                        {
                            "name": course["code"],
                            "score": round(course["similarity"] * 100),
                            "weight": course["weight"],
                        }
                        for course in profession["matched_courses"][:6]
                    ],
                })
            cursor.execute(
                "DELETE FROM riwayat_pencocokan WHERE id_mahasiswa = %s",
                (student_id,),
            )
            cursor.execute(
                "INSERT INTO riwayat_pencocokan "
                "(id_mahasiswa, nama_berkas, courses_json, profiles_json) "
                "VALUES (%s, %s, %s, %s)",
                (
                    student_id,
                    filename.replace("\x00", "")[:255] or "transkrip.pdf",
                    json.dumps(extracted, ensure_ascii=False),
                    json.dumps(profiles, ensure_ascii=False),
                ),
            )
            history_id = cursor.lastrowid
            connection.commit()
            return {
                "student_id": student_id,
                "history_id": history_id,
                "courses": extracted,
                "profiles": profiles,
                "top_profile": profiles[0] if profiles else None,
            }
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    @staticmethod
    def _build_nlp_details(
        mapping_rows: list[dict[str, Any]],
        occupation_code: str,
        course_codes: set[str],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        cpls_by_code: dict[str, dict[str, Any]] = {}
        units_by_code: dict[str, dict[str, Any]] = {}

        for mapping in mapping_rows:
            if (
                mapping["kode_okupasi"] != occupation_code
                or mapping["kode_mk"] not in course_codes
            ):
                continue

            similarity = float(mapping["similarity_score"])
            course_name = mapping["course_name"]
            cpl_code = mapping["kode_cpl"]
            cpl = None
            if cpl_code:
                cpl = cpls_by_code.setdefault(
                    cpl_code,
                    {
                        "code": cpl_code,
                        "description": mapping["cpl_description"] or "",
                        "courses": [],
                    },
                )
                if course_name not in cpl["courses"]:
                    cpl["courses"].append(course_name)

            unit_code = mapping["kode_unit_skkni"]
            if not unit_code:
                continue
            unit = units_by_code.setdefault(
                unit_code,
                {
                    "code": unit_code,
                    "title": mapping["skkni_title"] or "",
                    "description": mapping["skkni_description"] or "",
                    "relevance": similarity,
                    "courses": [],
                    "cpls": [],
                },
            )
            unit["relevance"] = max(unit["relevance"], similarity)
            if course_name not in unit["courses"]:
                unit["courses"].append(course_name)
            if cpl and all(related_cpl["code"] != cpl_code for related_cpl in unit["cpls"]):
                unit["cpls"].append({
                    "code": cpl["code"],
                    "description": cpl["description"],
                })

        return (
            sorted(cpls_by_code.values(), key=lambda item: item["code"]),
            sorted(units_by_code.values(), key=lambda item: (-item["relevance"], item["code"])),
        )

    def list_matching_history(self, nim: str) -> list[dict[str, Any]]:
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT id_mahasiswa FROM data_mahasiswa WHERE nim = %s",
                (nim,),
            )
            student = cursor.fetchone()
            if student is None:
                return []
            self._archive_current_analysis_if_needed(cursor, student["id_mahasiswa"])
            connection.commit()
            cursor.execute(
                "SELECT h.id_riwayat AS id, h.nama_berkas AS filename, "
                "h.courses_json, h.profiles_json, h.created_at "
                "FROM riwayat_pencocokan h "
                "JOIN data_mahasiswa dm ON dm.id_mahasiswa = h.id_mahasiswa "
                "WHERE dm.nim = %s "
                "ORDER BY h.created_at DESC, h.id_riwayat DESC",
                (nim,),
            )
            history = []
            for record in cursor.fetchall():
                courses = record.pop("courses_json")
                profiles = record.pop("profiles_json")
                record["courses"] = json.loads(courses) if isinstance(courses, str) else courses
                record["profiles"] = json.loads(profiles) if isinstance(profiles, str) else profiles
                if any(
                    "cpls" not in profile or "skkni_units" not in profile
                    for profile in record["profiles"]
                ):
                    cursor.execute(
                        "SELECT kode_okupasi, nama_okupasi FROM profesi_okupasi"
                    )
                    occupation_codes = {
                        row["nama_okupasi"]: row["kode_okupasi"]
                        for row in cursor.fetchall()
                    }
                    cursor.execute(
                        "SELECT m.kode_mk, m.kode_okupasi, m.similarity_score, "
                        "m.kode_cpl, c.deskripsi_cpl AS cpl_description, "
                        "m.kode_unit_skkni, s.judul_unit AS skkni_title, "
                        "s.deskripsi_skkni AS skkni_description, "
                        "mk.nama_mk AS course_name "
                        "FROM aturan_pemetaan_nlp m "
                        "JOIN mata_kuliah mk ON mk.kode_mk = m.kode_mk "
                        "LEFT JOIN cpl c ON c.kode_cpl = m.kode_cpl "
                        "LEFT JOIN skkni s ON s.kode_unit_skkni = m.kode_unit_skkni"
                        " WHERE (s.status_uk IS NULL OR LOWER(TRIM(s.status_uk)) != 'dicabut')"
                    )
                    mapping_rows = list(cursor.fetchall())
                    transcript_course_codes = {
                        course["code"] for course in record["courses"] if course.get("code")
                    }
                    for profile in record["profiles"]:
                        if "cpls" in profile and "skkni_units" in profile:
                            continue
                        occupation_code = profile.get("code") or occupation_codes.get(
                            profile.get("name")
                        )
                        matched_course_codes = {
                            course["code"]
                            for course in profile.get("matched_courses", [])
                            if course.get("code")
                        }
                        if not matched_course_codes:
                            matched_course_codes = transcript_course_codes
                        if occupation_code:
                            profile["code"] = occupation_code
                            profile["cpls"], profile["skkni_units"] = self._build_nlp_details(
                                mapping_rows,
                                occupation_code,
                                matched_course_codes,
                            )
                        else:
                            profile["cpls"] = []
                            profile["skkni_units"] = []
                record["top_profile"] = record["profiles"][0] if record["profiles"] else None
                history.append(record)
            return history
        finally:
            cursor.close()
            connection.close()

    def _archive_current_analysis_if_needed(self, cursor: Any, student_id: int) -> None:
        cursor.execute(
            "SELECT COUNT(*) AS history_count FROM riwayat_pencocokan "
            "WHERE id_mahasiswa = %s",
            (student_id,),
        )
        if cursor.fetchone()["history_count"]:
            return

        cursor.execute(
            "SELECT t.kode_mk AS code, "
            "COALESCE(mk.nama_mk, t.kode_mk) AS name, "
            "t.nilai_huruf AS grade, t.nilai_angka AS grade_point, "
            "t.sks AS credit "
            "FROM transkrip_nilai_ekstraksi t "
            "LEFT JOIN mata_kuliah mk ON mk.kode_mk = t.kode_mk "
            "WHERE t.id_mahasiswa = %s ORDER BY t.kode_mk",
            (student_id,),
        )
        courses = []
        for course in cursor.fetchall():
            grade_point = float(course["grade_point"] or 0)
            credit = float(course["credit"] or 0)
            courses.append({
                "code": course["code"],
                "name": course["name"],
                "credit": credit,
                "grade": course["grade"] or "",
                "grade_point": grade_point,
                "weight": credit * grade_point,
            })
        if not courses:
            return

        cursor.execute(
            "SELECT h.kode_okupasi AS code, "
            "COALESCE(po.nama_okupasi, h.kode_okupasi) AS name, "
            "h.persentase_kecocokan AS match_percentage, "
            "h.skore_totalwsm AS wsm "
            "FROM hasil_rekomendasi_spk h "
            "LEFT JOIN profesi_okupasi po "
            "ON po.kode_okupasi = h.kode_okupasi "
            "WHERE h.id_mahasiswa = %s ORDER BY h.peringkat",
            (student_id,),
        )
        profiles = [
            {
                "code": profile["code"],
                "name": profile["name"],
                "description": "Hasil pencocokan sebelum riwayat otomatis tersedia.",
                "color": "#0284c7",
                "match": float(profile["match_percentage"] or 0),
                "wsm": float(profile["wsm"] or 0),
                "matched_courses": [],
                "skills": [],
            }
            for profile in cursor.fetchall()
        ]
        cursor.execute(
            "INSERT INTO riwayat_pencocokan "
            "(id_mahasiswa, nama_berkas, courses_json, profiles_json, created_at) "
            "VALUES (%s, %s, %s, %s, NULL)",
            (
                student_id,
                "Data sebelum riwayat tersedia",
                json.dumps(courses, ensure_ascii=False),
                json.dumps(profiles, ensure_ascii=False),
            ),
        )

    def clear_matching_history(self, nim: str) -> int:
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT id_mahasiswa FROM data_mahasiswa WHERE nim = %s",
                (nim,),
            )
            student = cursor.fetchone()
            if student is None:
                raise ValueError("NIM mahasiswa tidak ditemukan.")
            student_id = student[0]
            cursor.execute(
                "DELETE FROM riwayat_pencocokan WHERE id_mahasiswa = %s",
                (student_id,),
            )
            deleted_history = cursor.rowcount
            cursor.execute(
                "DELETE FROM transkrip_nilai_ekstraksi WHERE id_mahasiswa = %s",
                (student_id,),
            )
            cursor.execute(
                "DELETE FROM hasil_rekomendasi_spk WHERE id_mahasiswa = %s",
                (student_id,),
            )
            cursor.execute(
                "UPDATE data_mahasiswa SET file_transkrip_pdf = NULL "
                "WHERE id_mahasiswa = %s",
                (student_id,),
            )
            connection.commit()
            return deleted_history
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def create(self, name: str, values: dict[str, Any]) -> dict[str, Any]:
        if name == "students":
            return self._create_student(values)
        if name == "occupations":
            return self._create_occupation(values)
        if name == "function_occupations":
            return self._create_profession_occupation(values)
        if name == "courses":
            return self._create_course(values)

        config = TABLE_CONFIG[name]
        columns = config["columns"]
        fields = config["fields"]
        connection = self._connect()
        try:
            cursor = connection.cursor()
            placeholders = ", ".join(["%s"] * len(columns))
            cursor.execute(
                f"INSERT INTO `{config['table']}` "
                f"({', '.join(f'`{column}`' for column in columns)}) "
                f"VALUES ({placeholders})",
                tuple(values[field] for field in fields),
            )
            key = values[fields[0]]
            connection.commit()
            return self._get_record(name, key)
        finally:
            cursor.close()
            connection.close()

    def update(self, name: str, item_id: int | str, values: dict[str, Any]) -> dict[str, Any] | None:
        if name == "students":
            return self._update_student(int(item_id), values)
        if name == "occupations":
            return self._update_occupation(str(item_id), values)
        if name == "function_occupations":
            return self._update_profession_occupation(str(item_id), values)
        if name == "courses":
            return self._update_course(str(item_id), values)

        config = TABLE_CONFIG[name]
        connection = self._connect()
        try:
            cursor = connection.cursor()
            assignments = ", ".join(
                f"`{column}` = %s"
                for column in config["columns"]
            )
            cursor.execute(
                f"UPDATE `{config['table']}` SET {assignments} "
                f"WHERE `{config['pk']}` = %s",
                tuple(values[field] for field in config["fields"]) + (item_id,),
            )
            if cursor.rowcount == 0:
                connection.rollback()
                return None
            connection.commit()
            key = values[config["fields"][0]]
            return self._get_record(name, key)
        finally:
            cursor.close()
            connection.close()

    def delete(self, name: str, item_id: int | str) -> bool:
        if name == "students":
            return self._delete_student(int(item_id))
        if name == "occupations":
            return self._delete_occupation(str(item_id))
        if name == "function_occupations":
            return self._delete_profession_occupation(str(item_id))
        if name == "courses":
            return self._delete_course(str(item_id))

        config = TABLE_CONFIG[name]
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.execute(
                f"DELETE FROM `{config['table']}` WHERE `{config['pk']}` = %s",
                (item_id,),
            )
            deleted = cursor.rowcount > 0
            connection.commit()
            return deleted
        finally:
            cursor.close()
            connection.close()

    def _get_record(self, name: str, key: str) -> dict[str, Any]:
        records = self.list(name)
        return next(
            (record for record in records if record["id"] == key),
            None,
        )

    def _list_occupations(self) -> list[dict[str, Any]]:
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT p.kode_okupasi AS id, p.kode_okupasi AS code, "
                "p.nama_okupasi AS name "
                "FROM okupasi_skkni os "
                "JOIN profesi_okupasi p ON p.kode_okupasi = os.kode_okupasi "
                "GROUP BY p.kode_okupasi, p.nama_okupasi "
                "ORDER BY p.kode_okupasi"
            )
            records = list(cursor.fetchall())
            for record in records:
                cursor.execute(
                    "SELECT s.kode_unit_skkni, s.judul_unit, s.status_uk "
                    "FROM okupasi_skkni os "
                    "JOIN skkni s ON s.kode_unit_skkni = os.kode_unit_skkni "
                    "WHERE os.kode_okupasi = %s "
                    "ORDER BY s.kode_unit_skkni",
                    (record["code"],),
                )
                skkni = list(cursor.fetchall())
                record["skkni_codes"] = [row["kode_unit_skkni"] for row in skkni]
                record["skkni_code"] = ", ".join(record["skkni_codes"])
                record["skkni_title"] = ", ".join(row["judul_unit"] for row in skkni)
                record["status_uk"] = ", ".join(
                    dict.fromkeys(row["status_uk"] for row in skkni if row["status_uk"])
                )
            return records
        finally:
            cursor.close()
            connection.close()

    def _create_occupation(self, values: dict[str, Any]) -> dict[str, Any]:
        connection = self._connect()
        try:
            cursor = connection.cursor()
            skkni_codes = self._normalize_skkni_codes(values)
            if not skkni_codes:
                raise ValueError("Pilih minimal satu kode unit SKKNI.")
            cursor.executemany(
                "INSERT INTO okupasi_skkni (kode_okupasi, kode_unit_skkni) "
                "VALUES (%s, %s)",
                [(values["code"], code) for code in skkni_codes],
            )
            connection.commit()
            return self._find_occupation(values["code"])
        finally:
            cursor.close()
            connection.close()

    def _update_occupation(self, item_id: str, values: dict[str, Any]) -> dict[str, Any] | None:
        connection = self._connect()
        try:
            cursor = connection.cursor()
            skkni_codes = self._normalize_skkni_codes(values)
            if not skkni_codes:
                raise ValueError("Pilih minimal satu kode unit SKKNI.")
            cursor.execute(
                "SELECT kode_okupasi FROM profesi_okupasi WHERE kode_okupasi = %s",
                (item_id,),
            )
            if cursor.fetchone() is None:
                connection.rollback()
                return None
            cursor.execute(
                "DELETE FROM okupasi_skkni WHERE kode_okupasi = %s",
                (item_id,),
            )
            cursor.executemany(
                "INSERT INTO okupasi_skkni (kode_okupasi, kode_unit_skkni) "
                "VALUES (%s, %s)",
                [(values["code"], code) for code in skkni_codes],
            )
            connection.commit()
            return self._find_occupation(values["code"])
        finally:
            cursor.close()
            connection.close()

    def _delete_occupation(self, item_id: str) -> bool:
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "DELETE FROM okupasi_skkni WHERE kode_okupasi = %s",
                (item_id,),
            )
            deleted = cursor.rowcount > 0
            connection.commit()
            return deleted
        finally:
            cursor.close()
            connection.close()

    def _find_occupation(self, occupation_code: str) -> dict[str, Any] | None:
        return next(
            (record for record in self._list_occupations() if record["id"] == occupation_code),
            None,
        )

    def _normalize_skkni_codes(self, values: dict[str, Any]) -> list[str]:
        skkni_codes = values.get("skkni_codes")
        if not isinstance(skkni_codes, list):
            skkni_codes = []
        if not skkni_codes and values.get("skkni_code"):
            skkni_codes = [
                code.strip()
                for code in str(values["skkni_code"]).split(",")
                if code.strip()
            ]
        return list(dict.fromkeys(
            str(code).strip()
            for code in skkni_codes
            if str(code).strip()
        ))

    def _list_profession_occupations(self) -> list[dict[str, Any]]:
        records = self._list_occupations()
        mapped_codes = {record["code"] for record in records}
        mapped_by_code = {record["code"]: record for record in records}
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT kode_okupasi AS id, kode_okupasi AS code, "
                "nama_okupasi AS name FROM profesi_okupasi "
                "ORDER BY kode_okupasi"
            )
            masters = list(cursor.fetchall())
            for record in masters:
                if record["code"] in mapped_by_code:
                    record["skkni_codes"] = mapped_by_code[record["code"]]["skkni_codes"]
                else:
                    record["skkni_codes"] = []
                    record["skkni_code"] = ""
            return masters
        finally:
            cursor.close()
            connection.close()

    def _create_profession_occupation(self, values: dict[str, Any]) -> dict[str, Any]:
        skkni_codes = self._normalize_skkni_codes(values)
        if not skkni_codes:
            raise ValueError("Pilih minimal satu kode unit SKKNI.")
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "INSERT INTO profesi_okupasi (kode_okupasi, nama_okupasi) "
                "VALUES (%s, %s) "
                "ON DUPLICATE KEY UPDATE nama_okupasi = VALUES(nama_okupasi)",
                (values["code"], values["name"]),
            )
            cursor.execute(
                "DELETE FROM okupasi_skkni WHERE kode_okupasi = %s",
                (values["code"],),
            )
            cursor.executemany(
                "INSERT INTO okupasi_skkni (kode_okupasi, kode_unit_skkni) "
                "VALUES (%s, %s)",
                [(values["code"], code) for code in skkni_codes],
            )
            connection.commit()
            return self._find_occupation(values["code"]) or {
                "id": values["code"],
                "code": values["code"],
                "name": values["name"],
                "skkni_codes": skkni_codes,
            }
        finally:
            cursor.close()
            connection.close()

    def _update_profession_occupation(
        self,
        item_id: str,
        values: dict[str, Any],
    ) -> dict[str, Any] | None:
        skkni_codes = self._normalize_skkni_codes(values)
        if not skkni_codes:
            raise ValueError("Pilih minimal satu kode unit SKKNI.")
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT kode_okupasi FROM profesi_okupasi WHERE kode_okupasi = %s",
                (item_id,),
            )
            if cursor.fetchone() is None:
                return None
            cursor.execute(
                "DELETE FROM okupasi_skkni WHERE kode_okupasi = %s",
                (item_id,),
            )
            cursor.execute(
                "UPDATE profesi_okupasi SET kode_okupasi = %s, nama_okupasi = %s "
                "WHERE kode_okupasi = %s",
                (values["code"], values["name"], item_id),
            )
            cursor.executemany(
                "INSERT INTO okupasi_skkni (kode_okupasi, kode_unit_skkni) "
                "VALUES (%s, %s)",
                [(values["code"], code) for code in skkni_codes],
            )
            connection.commit()
            return self._find_occupation(values["code"])
        finally:
            cursor.close()
            connection.close()

    def _delete_profession_occupation(self, item_id: str) -> bool:
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "DELETE FROM okupasi_skkni WHERE kode_okupasi = %s",
                (item_id,),
            )
            cursor.execute(
                "DELETE FROM profesi_okupasi WHERE kode_okupasi = %s",
                (item_id,),
            )
            deleted = cursor.rowcount > 0
            connection.commit()
            return deleted
        finally:
            cursor.close()
            connection.close()

    def _list_courses(self) -> list[dict[str, Any]]:
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT mk.kode_mk AS id, mk.kode_mk AS code, mk.nama_mk AS name, "
                "COALESCE(GROUP_CONCAT(mc.kode_cpl ORDER BY mc.kode_cpl SEPARATOR ', '), '') AS cpl_code "
                "FROM mata_kuliah mk "
                "LEFT JOIN mk_cpl mc ON mc.kode_mk = mk.kode_mk "
                "GROUP BY mk.kode_mk, mk.nama_mk "
                "ORDER BY mk.kode_mk"
            )
            records = list(cursor.fetchall())
            for record in records:
                record["cpl_codes"] = [
                    code.strip()
                    for code in str(record["cpl_code"]).split(",")
                    if code.strip()
                ]
            return records
        finally:
            cursor.close()
            connection.close()

    def _create_course(self, values: dict[str, Any]) -> dict[str, Any]:
        cpl_codes = self._normalize_cpl_codes(values)
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "INSERT INTO mata_kuliah (kode_mk, nama_mk) VALUES (%s, %s)",
                (values["code"], values["name"]),
            )
            cursor.executemany(
                "INSERT INTO mk_cpl (kode_mk, kode_cpl) VALUES (%s, %s)",
                [(values["code"], cpl_code) for cpl_code in cpl_codes],
            )
            connection.commit()
            return next(
                (record for record in self._list_courses() if record["id"] == values["code"]),
                None,
            )
        finally:
            cursor.close()
            connection.close()

    def _update_course(self, item_id: str, values: dict[str, Any]) -> dict[str, Any] | None:
        cpl_codes = self._normalize_cpl_codes(values)
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.execute("SELECT kode_mk FROM mata_kuliah WHERE kode_mk = %s", (item_id,))
            if cursor.fetchone() is None:
                connection.rollback()
                return None
            cursor.execute("DELETE FROM mk_cpl WHERE kode_mk = %s", (item_id,))
            cursor.execute(
                "UPDATE mata_kuliah SET kode_mk = %s, nama_mk = %s "
                "WHERE kode_mk = %s",
                (values["code"], values["name"], item_id),
            )
            cursor.executemany(
                "INSERT INTO mk_cpl (kode_mk, kode_cpl) VALUES (%s, %s)",
                [(values["code"], cpl_code) for cpl_code in cpl_codes],
            )
            connection.commit()
            return next(
                (record for record in self._list_courses() if record["id"] == values["code"]),
                None,
            )
        finally:
            cursor.close()
            connection.close()

    def _delete_course(self, item_id: str) -> bool:
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.execute("DELETE FROM mk_cpl WHERE kode_mk = %s", (item_id,))
            cursor.execute("DELETE FROM mata_kuliah WHERE kode_mk = %s", (item_id,))
            deleted = cursor.rowcount > 0
            connection.commit()
            return deleted
        finally:
            cursor.close()
            connection.close()

    def _normalize_cpl_codes(self, values: dict[str, Any]) -> list[str]:
        cpl_codes = values.get("cpl_codes")
        if not isinstance(cpl_codes, list):
            cpl_codes = []
        if not cpl_codes and values.get("cpl_code"):
            cpl_codes = [values["cpl_code"]]
        return list(dict.fromkeys(str(code).strip() for code in cpl_codes if str(code).strip()))

    def _list_students(self) -> list[dict[str, Any]]:
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT dm.id_mahasiswa AS id, dm.nim AS nim, "
                "dm.nama_lengkap AS name, dm.angkatan AS cohort, "
                "CASE WHEN COALESCE(OCTET_LENGTH(dm.file_transkrip_pdf), 0) > 0 "
                "OR EXISTS (SELECT 1 FROM transkrip_nilai_ekstraksi t "
                "WHERE t.id_mahasiswa = dm.id_mahasiswa) "
                "THEN 1 ELSE 0 END AS transcript_uploaded, "
                "po.nama_okupasi AS profession "
                "FROM data_mahasiswa dm "
                "LEFT JOIN hasil_rekomendasi_spk h "
                "ON h.id_mahasiswa = dm.id_mahasiswa "
                "AND h.peringkat = 1 "
                "LEFT JOIN profesi_okupasi po "
                "ON po.kode_okupasi = h.kode_okupasi "
                "ORDER BY dm.id_mahasiswa"
            )
            return list(cursor.fetchall())
        finally:
            cursor.close()
            connection.close()

    def student_details(self, student_id: int) -> dict[str, Any] | None:
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT id_mahasiswa AS id, nim, nama_lengkap AS name, "
                "angkatan AS cohort, file_transkrip_pdf "
                "FROM data_mahasiswa WHERE id_mahasiswa = %s",
                (student_id,),
            )
            student = cursor.fetchone()
            if student is None:
                return None

            cursor.execute(
                "SELECT t.kode_mk AS code, "
                "COALESCE(mk.nama_mk, t.kode_mk) AS name, "
                "t.nilai_huruf AS grade, "
                "t.nilai_angka AS grade_point, t.sks AS credit "
                "FROM transkrip_nilai_ekstraksi t "
                "LEFT JOIN mata_kuliah mk ON mk.kode_mk = t.kode_mk "
                "WHERE t.id_mahasiswa = %s ORDER BY t.kode_mk",
                (student_id,),
            )
            courses = list(cursor.fetchall())

            cursor.execute(
                "SELECT h.kode_okupasi AS code, "
                "COALESCE(po.nama_okupasi, h.kode_okupasi) AS name, "
                "h.persentase_kecocokan AS match_percentage, "
                "h.skore_totalwsm AS score "
                "FROM hasil_rekomendasi_spk h "
                "LEFT JOIN profesi_okupasi po "
                "ON po.kode_okupasi = h.kode_okupasi "
                "WHERE h.id_mahasiswa = %s AND h.peringkat = 1 "
                "ORDER BY h.id_hasil DESC LIMIT 1",
                (student_id,),
            )
            top_profession = cursor.fetchone()
            uploaded_file_exists = bool(student.pop("file_transkrip_pdf"))
            has_extracted_courses = bool(courses)

            if has_extracted_courses:
                transcript_status = "processed"
            elif uploaded_file_exists:
                transcript_status = "uploaded"
            else:
                transcript_status = "not_uploaded"

            return {
                "student": student,
                "transcript": {
                    "status": transcript_status,
                    "course_count": len(courses),
                    "courses": courses,
                },
                "top_profession": (
                    {
                        **top_profession,
                        "match_percentage": float(top_profession["match_percentage"]),
                        "score": float(top_profession["score"]),
                    }
                    if top_profession
                    else None
                ),
            }
        finally:
            cursor.close()
            connection.close()

    def list_accounts(self) -> list[dict[str, Any]]:
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT u.id_user AS id, u.username, u.role, "
                "dm.nim AS student_nim, dm.nama_lengkap AS student_name "
                "FROM `user` u "
                "LEFT JOIN data_mahasiswa dm ON dm.id_user = u.id_user "
                "ORDER BY CASE WHEN u.role = 'admin' THEN 0 ELSE 1 END, u.username"
            )
            return list(cursor.fetchall())
        finally:
            cursor.close()
            connection.close()

    def create_admin_account(self, username: str, password: str) -> dict[str, Any]:
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT id_user FROM `user` WHERE username = %s",
                (username,),
            )
            if cursor.fetchone():
                raise ValueError("Username sudah digunakan.")
            cursor.execute(
                "INSERT INTO `user` (username, password, role) "
                "VALUES (%s, %s, 'admin')",
                (username, hash_password(password)),
            )
            account_id = cursor.lastrowid
            connection.commit()
            cursor.execute(
                "SELECT u.id_user AS id, u.username, u.role, "
                "dm.nim AS student_nim, dm.nama_lengkap AS student_name "
                "FROM `user` u "
                "LEFT JOIN data_mahasiswa dm ON dm.id_user = u.id_user "
                "WHERE u.id_user = %s",
                (account_id,),
            )
            return cursor.fetchone()
        except mysql.connector.IntegrityError as error:
            connection.rollback()
            raise ValueError("Username sudah digunakan.") from error
        finally:
            cursor.close()
            connection.close()

    def update_account(
        self,
        account_id: int,
        values: dict[str, str],
    ) -> dict[str, Any] | None:
        if not values:
            raise ValueError("Isi username atau password baru.")
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT role FROM `user` WHERE id_user = %s",
                (account_id,),
            )
            account = cursor.fetchone()
            if account is None:
                return None

            if "username" in values:
                if account["role"] != "admin":
                    raise ValueError(
                        "Username akun mahasiswa mengikuti NIM. Ubah melalui Kelola Data Mahasiswa."
                    )
                cursor.execute(
                    "SELECT id_user FROM `user` "
                    "WHERE username = %s AND id_user != %s",
                    (values["username"], account_id),
                )
                if cursor.fetchone():
                    raise ValueError("Username sudah digunakan.")
                cursor.execute(
                    "UPDATE `user` SET username = %s WHERE id_user = %s",
                    (values["username"], account_id),
                )

            if "password" in values:
                cursor.execute(
                    "UPDATE `user` SET password = %s WHERE id_user = %s",
                    (hash_password(values["password"]), account_id),
                )

            connection.commit()
            cursor.execute(
                "SELECT u.id_user AS id, u.username, u.role, "
                "dm.nim AS student_nim, dm.nama_lengkap AS student_name "
                "FROM `user` u "
                "LEFT JOIN data_mahasiswa dm ON dm.id_user = u.id_user "
                "WHERE u.id_user = %s",
                (account_id,),
            )
            return cursor.fetchone()
        except mysql.connector.IntegrityError as error:
            connection.rollback()
            raise ValueError("Username sudah digunakan.") from error
        finally:
            cursor.close()
            connection.close()

    def change_student_password(
        self,
        nim: str,
        current_password: str,
        new_password: str,
    ) -> bool:
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT u.id_user, u.password "
                "FROM `user` u "
                "JOIN data_mahasiswa dm ON dm.id_user = u.id_user "
                "WHERE dm.nim = %s AND u.role = 'mahasiswa'",
                (nim,),
            )
            account = cursor.fetchone()
            if account is None:
                raise ValueError("Akun mahasiswa tidak ditemukan.")
            if not verify_password(current_password, str(account["password"])):
                return False

            cursor.execute(
                "UPDATE `user` SET password = %s WHERE id_user = %s",
                (hash_password(new_password), account["id_user"]),
            )
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def delete_account(self, account_id: int) -> bool:
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT role FROM `user` WHERE id_user = %s",
                (account_id,),
            )
            account = cursor.fetchone()
            if account is None:
                return False
            if account["role"] != "admin":
                raise ValueError(
                    "Akun mahasiswa dikelola melalui fitur Kelola Data Mahasiswa."
                )

            cursor.execute(
                "SELECT COUNT(*) AS total FROM `user` WHERE role = 'admin'"
            )
            if cursor.fetchone()["total"] <= 1:
                raise ValueError("Akun admin terakhir tidak dapat dihapus.")

            cursor.execute(
                "DELETE FROM `user` WHERE id_user = %s",
                (account_id,),
            )
            deleted = cursor.rowcount > 0
            connection.commit()
            return deleted
        finally:
            cursor.close()
            connection.close()

    def _create_student(self, values: dict[str, Any]) -> dict[str, Any]:
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "INSERT INTO user (username, password, role) "
                "VALUES (%s, %s, 'mahasiswa')",
                (values["nim"], hash_password(values["nim"])),
            )
            user_id = cursor.lastrowid
            cursor.execute(
                "INSERT INTO data_mahasiswa "
                "(id_user, nim, nama_lengkap, angkatan, file_transkrip_pdf) "
                "VALUES (%s, %s, %s, %s, NULL)",
                (
                    user_id,
                    values["nim"],
                    values["name"],
                    values["cohort"],
                ),
            )
            connection.commit()
            student_id = cursor.lastrowid
            return next(
                (
                    record
                    for record in self._list_students()
                    if record["id"] == student_id
                ),
                None,
            )
        finally:
            cursor.close()
            connection.close()

    def _update_student(self, item_id: int, values: dict[str, Any]) -> dict[str, Any] | None:
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT id_user FROM data_mahasiswa WHERE id_mahasiswa = %s",
                (item_id,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            cursor.execute(
                "UPDATE data_mahasiswa SET nim = %s, nama_lengkap = %s, "
                "angkatan = %s WHERE id_mahasiswa = %s",
                (values["nim"], values["name"], values["cohort"], item_id),
            )
            cursor.execute(
                "UPDATE user SET username = %s WHERE id_user = %s",
                (values["nim"], row[0]),
            )
            connection.commit()
            return next(
                (record for record in self._list_students() if record["id"] == item_id),
                None,
            )
        finally:
            cursor.close()
            connection.close()

    def _delete_student(self, item_id: int) -> bool:
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT id_user FROM data_mahasiswa WHERE id_mahasiswa = %s",
                (item_id,),
            )
            row = cursor.fetchone()
            if not row:
                return False
            cursor.execute(
                "DELETE FROM data_mahasiswa WHERE id_mahasiswa = %s",
                (item_id,),
            )
            cursor.execute(
                "DELETE FROM user WHERE id_user = %s",
                (row[0],),
            )
            connection.commit()
            return True
        finally:
            cursor.close()
            connection.close()

    def import_students(self, rows: list[tuple[str, str]]) -> dict[str, int]:
        connection = self._connect()
        imported = 0
        skipped = 0
        invalid = 0
        duplicate = 0
        try:
            cursor = connection.cursor()
            for nim, name in rows:
                nim = re.sub(r"\D", "", str(nim).strip())
                name = name.strip()
                if len(nim) < 4 or not nim.isdigit():
                    skipped += 1
                    invalid += 1
                    continue

                angkatan_text = nim[:4]
                angkatan = int(angkatan_text)
                if angkatan < 2000 or angkatan > 2100:
                    skipped += 1
                    invalid += 1
                    continue

                cursor.execute(
                    "SELECT id_user FROM `user` WHERE username = %s",
                    (nim,),
                )
                if cursor.fetchone():
                    skipped += 1
                    duplicate += 1
                    continue

                cursor.execute(
                    "SELECT id_mahasiswa FROM data_mahasiswa WHERE nim = %s",
                    (nim,),
                )
                if cursor.fetchone():
                    skipped += 1
                    duplicate += 1
                    continue

                cursor.execute(
                    "INSERT INTO `user` (username, password, role) "
                    "VALUES (%s, %s, 'mahasiswa')",
                    (nim, hash_password(nim)),
                )
                user_id = cursor.lastrowid
                cursor.execute(
                    "INSERT INTO data_mahasiswa "
                    "(id_user, nim, nama_lengkap, angkatan, file_transkrip_pdf) "
                    "VALUES (%s, %s, %s, %s, NULL)",
                    (user_id, nim, name, angkatan),
                )
                imported += 1
            connection.commit()
            return {
                "imported": imported,
                "skipped": skipped,
                "invalid": invalid,
                "duplicate": duplicate,
            }
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()


    def import_courses(self, rows: list[tuple[str, str, list[str]]]) -> dict[str, int]:
        connection = self._connect()
        imported = 0
        duplicate = 0
        invalid = 0
        try:
            cursor = connection.cursor()
            for code, name, cpl_codes in rows:
                code = code.strip()
                name = name.strip()
                cpl_codes = list(dict.fromkeys(
                    cpl_code.strip()
                    for cpl_code in cpl_codes
                    if cpl_code.strip()
                ))
                if len(code) < 2 or len(name) < 2 or not cpl_codes:
                    invalid += 1
                    continue

                cursor.execute(
                    "SELECT kode_mk FROM mata_kuliah WHERE kode_mk = %s",
                    (code,),
                )
                if cursor.fetchone():
                    duplicate += 1
                    continue

                placeholders = ", ".join(["%s"] * len(cpl_codes))
                cursor.execute(
                    f"SELECT kode_cpl FROM cpl WHERE kode_cpl IN ({placeholders})",
                    tuple(cpl_codes),
                )
                existing_cpl_codes = {row[0] for row in cursor.fetchall()}
                if any(cpl_code not in existing_cpl_codes for cpl_code in cpl_codes):
                    invalid += 1
                    continue

                cursor.execute(
                    "INSERT INTO mata_kuliah (kode_mk, nama_mk) VALUES (%s, %s)",
                    (code, name),
                )
                cursor.executemany(
                    "INSERT INTO mk_cpl (kode_mk, kode_cpl) VALUES (%s, %s)",
                    [(code, cpl_code) for cpl_code in cpl_codes],
                )
                imported += 1
            connection.commit()
            return {
                "imported": imported,
                "duplicate": duplicate,
                "invalid": invalid,
                "skipped": duplicate + invalid,
            }
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def import_function_occupations(self, rows: list[tuple[str, str]]) -> dict[str, int]:
        connection = self._connect()
        imported = 0
        duplicate = 0
        invalid = 0
        try:
            cursor = connection.cursor()
            for code, name in rows:
                code = code.strip()
                name = name.strip()
                if len(code) < 2 or len(name) < 2:
                    invalid += 1
                    continue
                cursor.execute(
                    "SELECT kode_okupasi FROM profesi_okupasi WHERE kode_okupasi = %s",
                    (code,),
                )
                if cursor.fetchone():
                    duplicate += 1
                    continue
                cursor.execute(
                    "INSERT INTO profesi_okupasi (kode_okupasi, nama_okupasi) "
                    "VALUES (%s, %s)",
                    (code, name),
                )
                imported += 1
            connection.commit()
            return {
                "imported": imported,
                "duplicate": duplicate,
                "invalid": invalid,
                "skipped": duplicate + invalid,
            }
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def import_occupation_mappings(
        self,
        rows: list[tuple[str, str, list[str]]],
    ) -> dict[str, int]:
        connection = self._connect()
        imported = 0
        duplicate = 0
        invalid = 0
        try:
            cursor = connection.cursor()
            for code, name, skkni_codes in rows:
                code = code.strip()
                name = name.strip()
                skkni_codes = list(dict.fromkeys(
                    skkni_code.strip()
                    for skkni_code in skkni_codes
                    if skkni_code.strip()
                ))
                if len(code) < 2 or len(name) < 2 or not skkni_codes:
                    invalid += 1
                    continue
                cursor.execute(
                    "INSERT INTO profesi_okupasi (kode_okupasi, nama_okupasi) "
                    "VALUES (%s, %s) "
                    "ON DUPLICATE KEY UPDATE nama_okupasi = VALUES(nama_okupasi)",
                    (code, name),
                )
                placeholders = ", ".join(["%s"] * len(skkni_codes))
                cursor.execute(
                    f"SELECT kode_unit_skkni FROM skkni "
                    f"WHERE kode_unit_skkni IN ({placeholders})",
                    tuple(skkni_codes),
                )
                existing_codes = {row[0] for row in cursor.fetchall()}
                if any(skkni_code not in existing_codes for skkni_code in skkni_codes):
                    invalid += 1
                    continue
                cursor.execute(
                    "DELETE FROM okupasi_skkni WHERE kode_okupasi = %s",
                    (code,),
                )
                cursor.executemany(
                    "INSERT INTO okupasi_skkni (kode_okupasi, kode_unit_skkni) "
                    "VALUES (%s, %s)",
                    [(code, skkni_code) for skkni_code in skkni_codes],
                )
                imported += 1
            connection.commit()
            return {
                "imported": imported,
                "duplicate": duplicate,
                "invalid": invalid,
                "skipped": duplicate + invalid,
            }
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def import_skkni(self, rows: list[tuple[str, str, str | None, str | None]]) -> dict[str, int]:
        connection = self._connect()
        imported = 0
        duplicate = 0
        invalid = 0
        try:
            cursor = connection.cursor()
            for code, title, description, status_uk in rows:
                code = code.strip()
                title = title.strip()
                description = description.strip() if description else None
                status_uk = status_uk.strip() if status_uk else None
                if len(code) < 2 or len(title) < 2:
                    invalid += 1
                    continue
                cursor.execute(
                    "INSERT INTO skkni "
                    "(kode_unit_skkni, judul_unit, deskripsi_skkni, status_uk) "
                    "VALUES (%s, %s, %s, %s) "
                    "ON DUPLICATE KEY UPDATE "
                    "judul_unit = VALUES(judul_unit), "
                    "deskripsi_skkni = VALUES(deskripsi_skkni), "
                    "status_uk = VALUES(status_uk)",
                    (code, title, description, status_uk),
                )
                imported += 1
            connection.commit()
            return {
                "imported": imported,
                "duplicate": duplicate,
                "invalid": invalid,
                "skipped": duplicate + invalid,
            }
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def import_cpls(self, rows: list[tuple[str, str, str]]) -> dict[str, int]:
        connection = self._connect()
        imported = 0
        duplicate = 0
        invalid = 0
        try:
            cursor = connection.cursor()
            for code, description, reference in rows:
                code = code.strip()
                description = description.strip()
                reference = reference.strip()
                if not code or len(description) < 2 or not reference:
                    invalid += 1
                    continue
                cursor.execute(
                    "SELECT kode_cpl FROM cpl WHERE kode_cpl = %s",
                    (code,),
                )
                if cursor.fetchone():
                    duplicate += 1
                    continue
                cursor.execute(
                    "INSERT INTO cpl (kode_cpl, deskripsi_cpl, referensi) "
                    "VALUES (%s, %s, %s)",
                    (code, description, reference),
                )
                imported += 1
            connection.commit()
            return {
                "imported": imported,
                "duplicate": duplicate,
                "invalid": invalid,
                "skipped": duplicate + invalid,
            }
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()


    def generate_nlp_mapping(self) -> dict[str, int]:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        threshold = 0.10
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)

            cursor.execute(
                "SELECT mk.kode_mk, mk.nama_mk, c.kode_cpl, c.deskripsi_cpl "
                "FROM mata_kuliah mk "
                "JOIN mk_cpl mc ON mc.kode_mk = mk.kode_mk "
                "JOIN cpl c ON c.kode_cpl = mc.kode_cpl "
                "ORDER BY mk.kode_mk, c.kode_cpl"
            )
            course_cpl_rows = list(cursor.fetchall())
            if not course_cpl_rows:
                return {"imported": 0, "pairs": 0, "skipped": 0}

            courses: dict[str, dict[str, Any]] = {}
            for row in course_cpl_rows:
                course = courses.setdefault(
                    row["kode_mk"],
                    {
                        "code": row["kode_mk"],
                        "name": row["nama_mk"],
                        "cpls": {},
                        "text": str(row["nama_mk"] or ""),
                    },
                )
                course["cpls"][row["kode_cpl"]] = str(row["deskripsi_cpl"] or "")

            cursor.execute(
                "SELECT s.kode_unit_skkni, s.judul_unit, s.deskripsi_skkni, s.status_uk "
                "FROM skkni s "
                "WHERE s.status_uk IS NULL OR LOWER(TRIM(s.status_uk)) != 'dicabut' "
                "ORDER BY s.kode_unit_skkni"
            )
            skkni_rows = list(cursor.fetchall())
            if not skkni_rows:
                return {"imported": 0, "pairs": 0, "skipped": 0}

            cursor.execute(
                "SELECT DISTINCT os.kode_unit_skkni, os.kode_okupasi, p.nama_okupasi "
                "FROM okupasi_skkni os "
                "JOIN profesi_okupasi p ON p.kode_okupasi = os.kode_okupasi "
                "JOIN skkni s ON s.kode_unit_skkni = os.kode_unit_skkni "
                "WHERE s.status_uk IS NULL OR LOWER(TRIM(s.status_uk)) != 'dicabut' "
                "ORDER BY os.kode_okupasi, os.kode_unit_skkni"
            )
            occupation_rows = list(cursor.fetchall())

            course_documents: list[str] = []
            course_units: list[tuple[str, str, str]] = []
            for course_code, course in courses.items():
                for cpl_code, cpl_description in course["cpls"].items():
                    document = f"{course['name']} {cpl_description}".strip()
                    course["text"] = document
                    course_documents.append(document)
                    course_units.append((course_code, course["name"], cpl_code))

            skkni_documents = [
                preprocess_text(
                    f"{row['judul_unit'] or ''} {row['deskripsi_skkni'] or ''}".strip()
                )
                for row in skkni_rows
            ]
            course_documents = [preprocess_text(document) for document in course_documents]
            vectorizer = TfidfVectorizer(lowercase=False)
            corpus = course_documents + skkni_documents
            vectorizer.fit(corpus)
            course_matrix = vectorizer.transform(course_documents)
            skkni_matrix = vectorizer.transform(skkni_documents)
            similarity_matrix = cosine_similarity(course_matrix, skkni_matrix)

            occupation_by_skkni: dict[str, list[dict[str, str]]] = {}
            for row in occupation_rows:
                occupation_by_skkni.setdefault(row["kode_unit_skkni"], []).append({
                    "code": row["kode_okupasi"],
                    "name": row["nama_okupasi"],
                })

            mappings: dict[tuple[str, str, str, str], float] = {}
            course_profession_pairs: set[tuple[str, str]] = set()
            pair_count = 0
            for course_index, (course_code, course_name, cpl_code) in enumerate(course_units):
                for skkni_index, skkni_row in enumerate(skkni_rows):
                    score = round(float(similarity_matrix[course_index, skkni_index]), 4)
                    if score < threshold:
                        continue
                    for occupation in occupation_by_skkni.get(skkni_row["kode_unit_skkni"], []):
                        pair_count += 1
                        key = (
                            course_code,
                            occupation["code"],
                            cpl_code,
                            skkni_row["kode_unit_skkni"],
                        )
                        mappings.setdefault(key, score)
                        course_profession_pairs.add((occupation["code"], course_code))

            cursor.execute("DELETE FROM aturan_pemetaan_nlp")
            inserted = 0
            for (course_code, occupation_code, cpl_code, skkni_code), score in sorted(mappings.items()):
                cursor.execute(
                    "INSERT INTO aturan_pemetaan_nlp "
                    "(kode_mk, kode_okupasi, kode_cpl, kode_unit_skkni, similarity_score) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (
                        course_code,
                        occupation_code,
                        cpl_code,
                        skkni_code,
                        Decimal(str(score)),
                    ),
                )
                inserted += 1
            connection.commit()
            return {
                "imported": inserted,
                "pairs": len(course_profession_pairs),
                "skipped": pair_count - inserted if pair_count > inserted else 0,
            }
        except Exception:
            connection.rollback()
            raise
        finally:
            cursor.close()
            connection.close()

    def list_nlp_mapping(self) -> list[dict[str, Any]]:
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "SELECT m.kode_okupasi, p.nama_okupasi, m.kode_mk, mk.nama_mk, "
                "m.kode_cpl, m.kode_unit_skkni, "
                "MAX(m.similarity_score) AS similarity_score "
                "FROM aturan_pemetaan_nlp m "
                "JOIN profesi_okupasi p ON p.kode_okupasi = m.kode_okupasi "
                "JOIN mata_kuliah mk ON mk.kode_mk = m.kode_mk "
                "JOIN skkni s ON s.kode_unit_skkni = m.kode_unit_skkni "
                "WHERE s.status_uk IS NULL OR LOWER(TRIM(s.status_uk)) != 'dicabut' "
                "GROUP BY m.kode_okupasi, p.nama_okupasi, m.kode_mk, mk.nama_mk, "
                "m.kode_cpl, m.kode_unit_skkni "
                "ORDER BY p.nama_okupasi, m.kode_mk, m.kode_cpl, m.kode_unit_skkni"
            )
            return list(cursor.fetchall())
        finally:
            cursor.close()
            connection.close()

    def clear_nlp_mapping(self) -> int:
        connection = self._connect()
        try:
            cursor = connection.cursor()
            cursor.execute("DELETE FROM aturan_pemetaan_nlp")
            deleted = cursor.rowcount
            connection.commit()
            return deleted
        finally:
            cursor.close()
            connection.close()

    def authenticate(self, identifier: str, password: str, role: str) -> dict[str, Any] | None:
        connection = self._connect()
        try:
            cursor = connection.cursor(dictionary=True)
            if role == "admin":
                cursor.execute(
                    "SELECT id_user, username, password, role "
                    "FROM `user` WHERE username = %s AND role = 'admin'",
                    (identifier,),
                )
            else:
                cursor.execute(
                    "SELECT u.id_user, u.username, u.password, u.role, "
                    "dm.nama_lengkap AS student_name "
                    "FROM `user` u "
                    "JOIN data_mahasiswa dm ON dm.id_user = u.id_user "
                    "WHERE dm.nim = %s AND u.role = 'mahasiswa'",
                    (identifier,),
                )
            user = cursor.fetchone()
            if not user or not verify_password(password, str(user["password"])):
                return None
            return {
                "id": user["id_user"],
                "identifier": user["username"],
                "role": user["role"],
                "display_name": user.get("student_name") or user["username"],
            }
        finally:
            cursor.close()
            connection.close()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        if not password_hash.startswith("$2"):
            return False
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def database_error(error: Exception) -> str:
    return f"Database tidak dapat diakses: {error}"
