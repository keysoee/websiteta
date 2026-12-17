import io
import os
import re
import secrets
import time
from datetime import datetime
from typing import Any

import httpx
import pdfplumber
from fastapi import FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from mysql.connector import Error
from openpyxl import load_workbook
from pydantic import BaseModel, Field

from app.database import Database, database_error

app = FastAPI(title="SkillMatch API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "FRONTEND_ORIGIN",
        "http://localhost:5173,http://localhost:5174,http://127.0.0.1:5173,http://127.0.0.1:5174",
    ).split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

COURSE_ALIASES = {
    "pengantar sistem informasi": "Analisis Sistem",
    "sistem informasi": "Analisis Sistem",
    "analisis dan perancangan sistem": "Analisis Sistem",
    "analisa dan perancangan sistem": "Analisis Sistem",
    "statistika": "Statistika",
    "statistik": "Statistika",
    "statistic": "Statistika",
    "matematika": "Statistika",
    "basis data": "Basis Data",
    "sistem basis data": "Basis Data",
    "database": "Basis Data",
    "pemrograman": "Pemrograman",
    "programming": "Pemrograman",
    "pemrograman komputer": "Pemrograman",
    "pemrograman web": "Pemrograman",
    "pemrograman berorientasi objek": "Pemrograman",
    "algoritma": "Pemrograman",
    "struktur data": "Pemrograman",
    "analisis data": "Analisis Data",
    "analisa data": "Analisis Data",
    "data analysis": "Analisis Data",
    "analisis sistem": "Analisis Sistem",
    "analisa sistem": "Analisis Sistem",
    "system analysis": "Analisis Sistem",
    "manajemen proyek": "Manajemen Proyek",
    "project management": "Manajemen Proyek",
    "rekayasa perangkat lunak": "Rekayasa Perangkat Lunak",
    "pengujian perangkat lunak": "Rekayasa Perangkat Lunak",
    "rekayasa software": "Rekayasa Perangkat Lunak",
    "software engineering": "Rekayasa Perangkat Lunak",
    "jaringan komputer": "Jaringan Komputer",
    "jaringan": "Jaringan Komputer",
    "computer network": "Jaringan Komputer",
    "interaksi manusia komputer": "Interaksi Manusia Komputer",
    "interaksi manusia dan komputer": "Interaksi Manusia Komputer",
}

TRANSCRIPT_MARKERS = ("transkrip", "mata kuliah", "semester", "ipk", "nim", "nilai", "indeks prestasi")
MAX_TRANSCRIPT_BYTES = 10 * 1024 * 1024
GRADE_POINTS = {
    "A": 4.0, "A-": 3.7, "B+": 3.3, "B": 3.0, "B-": 2.7,
    "C+": 2.3, "C": 2.0, "C-": 1.7, "D": 1.0, "E": 0.0,
}
GRADE_LABELS_BY_POINTS = {
    f"{points:.2f}": grade for grade, points in GRADE_POINTS.items()
}

class MasterDataPayload(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    skkni: str = Field(min_length=2, max_length=120)
    semester: int = Field(ge=1, le=8)

class CoursePayload(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=2, max_length=120)
    cpl_codes: list[str] = Field(default_factory=list)
    cpl_code: str | None = None

class CplPayload(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    description: str = Field(min_length=2, max_length=500)
    reference: str = Field(min_length=2, max_length=160)

class SkkniPayload(BaseModel):
    code: str = Field(min_length=2, max_length=40)
    title: str = Field(min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=500)
    status_uk: str | None = Field(default=None, max_length=30)

class FunctionOccupationPayload(BaseModel):
    code: str = Field(min_length=2, max_length=30)
    name: str = Field(min_length=2, max_length=120)
    skkni_codes: list[str] = Field(default_factory=list)

class StudentPayload(BaseModel):
    nim: str = Field(min_length=5, max_length=30)
    name: str = Field(min_length=2, max_length=120)
    cohort: int = Field(ge=2023, le=2025)
    profession: str | None = Field(default=None, min_length=2, max_length=120)

class AdminAccountCreatePayload(BaseModel):
    username: str = Field(min_length=3, max_length=50)
    password: str = Field(min_length=8, max_length=128)

class AccountUpdatePayload(BaseModel):
    username: str | None = Field(default=None, min_length=3, max_length=50)
    password: str | None = Field(default=None, min_length=8, max_length=128)


class LoginPayload(BaseModel):
    identifier: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)
    role: str = Field(pattern="^(admin|mahasiswa|user)$")

class StudentPasswordChangePayload(BaseModel):
    nim: str = Field(min_length=5, max_length=30)
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


MASTER_DATA = [
    {"id": 1, "name": "Analisis Sistem", "skkni": "Analisis dan Perancangan Sistem", "semester": 4},
    {"id": 2, "name": "Basis Data", "skkni": "Pengelolaan Basis Data", "semester": 3},
    {"id": 3, "name": "Pemrograman Web", "skkni": "Pemrograman Aplikasi Web", "semester": 3},
]

COURSES = [
    {"id": 1, "code": "SIF-301", "name": "Analisis Sistem", "cpl_code": "CPL-03"},
    {"id": 2, "code": "SIF-302", "name": "Basis Data", "cpl_code": "CPL-04"},
    {"id": 3, "code": "SIF-305", "name": "Pemrograman Web", "cpl_code": "CPL-05"},
]
CPL_DATA = [
    {"id": 1, "code": "CPL-03", "description": "Mampu menganalisis kebutuhan dan merancang solusi sistem informasi.", "reference": "Kurikulum SIF 2023"},
]
SKKNI_DATA = [
    {"id": 1, "code": "J.620100.004.02", "title": "Merancang Basis Data", "description": "Menyusun rancangan basis data sesuai kebutuhan organisasi."},
]
OCCUPATIONS = [
    {"id": 1, "code": "OK-01", "name": "System Analyst", "skkni_code": "J.620100.004.02", "skkni_title": "Merancang Basis Data", "status_uk": "Berlaku"},
]
FUNCTION_OCCUPATIONS = [
    {"id": 1, "code": "OK-01", "name": "System Analyst"},
    {"id": 2, "code": "OK-02", "name": "Backend Developer"},
]
STUDENTS = [
    {"id": 1, "nim": "2023081046", "name": "Mahasiswa Contoh", "cohort": 2023, "profession": "Backend Developer"},
]

database = Database()
LOGIN_SESSION_TTL_SECONDS = 12 * 60 * 60
LOGIN_SESSIONS: dict[str, dict[str, Any]] = {}


def create_login_session(user: dict[str, Any], identifier: str) -> str:
    now = time.monotonic()
    expired_tokens = [
        token
        for token, session in LOGIN_SESSIONS.items()
        if session["expires_at"] <= now
    ]
    for token in expired_tokens:
        del LOGIN_SESSIONS[token]

    token = secrets.token_urlsafe(32)
    LOGIN_SESSIONS[token] = {
        "identifier": identifier,
        "role": user["role"],
        "expires_at": now + LOGIN_SESSION_TTL_SECONDS,
    }
    return token


def require_student_session(authorization: str | None, nim: str) -> None:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Silakan login untuk mengakses riwayat.")
    token = authorization.removeprefix("Bearer ")
    session = LOGIN_SESSIONS.get(token)
    if session is None or session["expires_at"] <= time.monotonic():
        LOGIN_SESSIONS.pop(token, None)
        raise HTTPException(status_code=401, detail="Sesi login berakhir. Silakan login kembali.")
    if session["role"] != "mahasiswa" or session["identifier"] != nim:
        raise HTTPException(status_code=403, detail="Riwayat hanya dapat diakses oleh pemilik akun.")


@app.on_event("startup")
async def initialize_database() -> None:
    try:
        database.initialize()
    except (Error, RuntimeError, ValueError) as error:
        raise RuntimeError(database_error(error) if isinstance(error, Error) else str(error)) from error


def database_call(operation: Any) -> Any:
    try:
        return operation()
    except Error as error:
        raise HTTPException(status_code=503, detail=database_error(error)) from error


def account_call(operation: Any) -> Any:
    try:
        return database_call(operation)
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error


def validate_account_password(password: str) -> None:
    if len(password.encode("utf-8")) > 72:
        raise HTTPException(
            status_code=422,
            detail="Password tidak boleh lebih dari 72 byte UTF-8.",
        )


def next_id(items: list[dict[str, Any]]) -> int:
    return max((entry["id"] for entry in items), default=0) + 1

async def crud_list(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return items

async def crud_create(items: list[dict[str, Any]], payload: Any) -> dict[str, Any]:
    item = {"id": next_id(items), **payload.model_dump()}
    items.append(item)
    return item

async def crud_update(items: list[dict[str, Any]], item_id: int, payload: Any, label: str) -> dict[str, Any]:
    item = next((entry for entry in items if entry["id"] == item_id), None)
    if item is None:
        raise HTTPException(status_code=404, detail=f"Data {label} tidak ditemukan.")
    item.update(payload.model_dump())
    return item

async def crud_delete(items: list[dict[str, Any]], item_id: int, label: str) -> None:
    item = next((entry for entry in items if entry["id"] == item_id), None)
    if item is None:
        raise HTTPException(status_code=404, detail=f"Data {label} tidak ditemukan.")
    items.remove(item)


def extract_courses(pdf_bytes: bytes) -> list[dict[str, Any]]:
    text = ""
    course_rows: list[tuple[str, int, str]] = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        normalized_text = re.sub(r"\s+", " ", text.lower())
        marker_count = sum(marker in normalized_text for marker in TRANSCRIPT_MARKERS)
        if marker_count < 2:
            raise ValueError("PDF bukan transkrip nilai yang dikenali.")

        for page in pdf.pages:
            for table in page.extract_tables():
                for row in table:
                    if not row or len(row) < 9:
                        continue
                    if len(row) >= 11:
                        sides = [
                            (row[1], row[4], row[5]),
                            (row[8], row[9], row[10]),
                        ]
                    else:
                        sides = [
                            (row[1], row[2], row[3]),
                            (row[6], row[7], row[8]),
                        ]
                    for name, credit_text, grade_text in sides:
                        name = re.sub(r"\s+", " ", str(name or "").strip())
                        grade = re.sub(r"\s+", "", str(grade_text or "").strip()).upper()
                        credit_match = re.search(r"\d+", str(credit_text or ""))
                        if not name or grade not in GRADE_POINTS or not credit_match:
                            continue
                        if name.lower().startswith(("no", "mata kuliah", "course")):
                            continue
                        course_rows.append((name, int(credit_match.group()), grade))

    course_lookup = database.list_course_names()
    courses: list[dict[str, Any]] = []
    unique: dict[str, dict[str, Any]] = {}
    for name, credit, grade in course_rows:
        normalized_name = re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()
        matched = database.match_course_name(normalized_name, course_lookup)
        if matched is None:
            continue
        grade_point = GRADE_POINTS[grade]
        unique[matched["code"]] = {
            "code": matched["code"],
            "name": matched["name"],
            "credit": credit,
            "grade": grade,
            "grade_point": grade_point,
            "weight": grade_point,
        }
    courses = list(unique.values())
    return courses


async def read_transcript_pdf(file: UploadFile) -> bytes:
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=415, detail="File harus berformat PDF.")
    contents = await file.read(MAX_TRANSCRIPT_BYTES + 1)
    if len(contents) > MAX_TRANSCRIPT_BYTES:
        raise HTTPException(status_code=413, detail="Ukuran file PDF maksimal 10 MB.")
    if not contents:
        raise HTTPException(status_code=400, detail="File PDF kosong.")
    return contents






JOB_CACHE: dict[str, tuple[float, list[dict[str, Any]]]] = {}
JOB_CACHE_TTL_SECONDS = 300
FINDWORK_TOKEN_ERROR = "API lowongan belum aktif: atur FINDWORK_API_TOKEN dengan token Findwork yang valid."
JOB_PROFILE_SEARCH_TERMS = (
    (("data analyst", "analis data", "bi analyst"), ("Data Analyst", "Business Intelligence Analyst", "Data Scientist")),
    (("data scientist", "data science"), ("Data Scientist", "Machine Learning Engineer", "Data Analyst")),
    (("business analyst", "analis bisnis", "bisnis analis"), ("Business Analyst", "Product Analyst", "Business Intelligence Analyst")),
    (("system analyst", "systems analyst", "sistem analis", "analis sistem", "analisis sistem"), ("Systems Analyst", "Business Systems Analyst", "IT Analyst")),
    (("frontend developer", "front end developer", "pengembang frontend"), ("Frontend Developer", "Front End Developer", "React Developer", "Web Developer")),
    (("backend developer", "back end developer", "pengembang backend"), ("Backend Developer", "Back End Developer", "API Developer", "Software Engineer")),
    (("software quality assurance", "quality assurance", "software qa", "qa engineer", "software tester"), ("Software QA Engineer", "Quality Assurance Engineer", "Software Tester", "Test Automation Engineer")),
)


def job_search_terms(profile: str) -> tuple[str, ...]:
    normalized_profile = " ".join(re.findall(r"[a-z0-9]+", profile.lower()))
    for aliases, terms in JOB_PROFILE_SEARCH_TERMS:
        if any(alias in normalized_profile for alias in aliases):
            return terms
    return (profile.strip(),)


def normalize_findwork_job(
    job: dict[str, Any],
    profile: str,
    search_terms: tuple[str, ...],
) -> dict[str, Any]:
    title = str(job.get("role") or "Lowongan tanpa judul")
    keywords = job.get("keywords") or []
    searchable = " ".join([title, str(job.get("text") or ""), *[str(keyword) for keyword in keywords]]).lower()
    profile_terms = {
        term
        for search_term in (profile, *search_terms)
        for term in re.findall(r"[a-z0-9]+", search_term.lower())
        if len(term) > 2
    }
    title_text = title.lower()
    title_matches = sum(term in title_text for term in profile_terms)
    matched_terms = sum(term in searchable for term in profile_terms)
    matched_phrases = sum(term.lower() in title_text for term in search_terms)
    relevance = title_matches * 3 + matched_terms + matched_phrases * 4
    match = round(65 + (relevance / (len(profile_terms) * 4) * 30 if profile_terms else 0))
    location = str(job.get("location") or "").strip()
    if job.get("remote") and "remote" not in location.lower():
        location = f"{location} · Remote" if location else "Remote"
    return {
        "title": title,
        "company": str(job.get("company_name") or "Perusahaan"),
        "location": location or "Lokasi tidak dicantumkan",
        "type": str(job.get("employment_type") or "Tidak dicantumkan"),
        "posted": str(job.get("date_posted") or ""),
        "match": min(match, 98),
        "url": str(job.get("url") or ""),
        "remote": bool(job.get("remote")),
        "relevance": relevance,
    }


async def fetch_findwork_search(
    client: httpx.AsyncClient,
    api_url: str,
    api_token: str,
    profile: str,
    search_terms: tuple[str, ...],
    search_term: str,
) -> list[dict[str, Any]]:
    response = await client.get(
        api_url,
        params={"search": search_term, "page": 1},
        headers={"Authorization": f"Token {api_token}"},
    )
    response.raise_for_status()
    payload = response.json()
    raw_jobs = payload.get("results", []) if isinstance(payload, dict) else payload
    if not isinstance(raw_jobs, list):
        raise ValueError("Format respons Findwork tidak valid.")
    return [
        normalize_findwork_job(job, profile, search_terms)
        for job in raw_jobs
        if isinstance(job, dict)
    ]


def job_date(job: dict[str, Any]) -> float:
    try:
        return datetime.fromisoformat(job["posted"].replace("Z", "+00:00")).timestamp()
    except (KeyError, ValueError):
        return 0


def filter_and_sort_jobs(
    jobs: list[dict[str, Any]],
    location: str | None,
    remote: bool | None,
    employment_type: str | None,
) -> list[dict[str, Any]]:
    filtered = jobs
    if location:
        location_term = location.lower().strip()
        filtered = [
            job for job in filtered
            if location_term in job["location"].lower()
            or (location_term == "indonesia" and ("indonesia" in job["location"].lower() or job["remote"]))
        ]
    if remote is not None:
        filtered = [job for job in filtered if job["remote"] is remote]
    if employment_type:
        type_term = re.sub(r"[-_]+", " ", employment_type.lower().strip())
        filtered = [
            job for job in filtered
            if type_term in re.sub(r"[-_]+", " ", job["type"].lower())
        ]
    return sorted(filtered, key=lambda job: (-job["relevance"], -job_date(job)))


async def fetch_jobs(
    profile: str,
    page: int = 1,
    page_size: int = 12,
    location: str | None = None,
    remote: bool | None = None,
    employment_type: str | None = None,
) -> dict[str, Any]:
    api_url = os.getenv("FINDWORK_API_URL", "https://findwork.dev/api/jobs/")
    api_token = os.getenv("FINDWORK_API_TOKEN", "").strip()
    if not api_token:
        raise HTTPException(status_code=503, detail=FINDWORK_TOKEN_ERROR)
    search_terms = job_search_terms(profile)
    cache_key = f"{api_url}|{profile.lower().strip()}"
    cached = JOB_CACHE.get(cache_key)
    if cached and cached[0] > time.monotonic():
        all_jobs = cached[1]
    else:
        all_jobs = []
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                for search_term in search_terms:
                    all_jobs.extend(await fetch_findwork_search(
                        client,
                        api_url,
                        api_token,
                        profile,
                        search_terms,
                        search_term,
                    ))
            unique_jobs = {}
            for job in all_jobs:
                job_key = job["url"].strip().lower() or "|".join(
                    (job["title"].lower(), job["company"].lower(), job["location"].lower())
                )
                current = unique_jobs.get(job_key)
                if current is None or job["relevance"] > current["relevance"]:
                    unique_jobs[job_key] = job
            all_jobs = list(unique_jobs.values())
            JOB_CACHE[cache_key] = (time.monotonic() + JOB_CACHE_TTL_SECONDS, all_jobs)
        except (httpx.HTTPError, ValueError) as error:
            raise HTTPException(status_code=502, detail=f"Findwork tidak dapat diakses: {error}") from error
    filtered = filter_and_sort_jobs(all_jobs, location, remote, employment_type)
    start = (page - 1) * page_size
    return {"jobs": filtered[start:start + page_size], "page": page, "page_size": page_size, "total": len(filtered), "has_next": start + page_size < len(filtered), "source": "findwork"}


@app.get("/api/health")
async def health() -> dict[str, str]:
    database_call(lambda: database.list("courses"))
    return {"status": "ok", "database": "connected"}


@app.post("/api/auth/login")
async def login(payload: LoginPayload) -> dict[str, Any]:
    role = "admin" if payload.role == "admin" else "mahasiswa"
    user = database_call(
        lambda: database.authenticate(
            payload.identifier.strip(),
            payload.password,
            role,
        )
    )
    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Username/NIM atau password tidak sesuai.",
        )
    return {
        **user,
        "session_token": create_login_session(user, payload.identifier.strip()),
    }


@app.post("/api/student/change-password")
async def change_student_password(
    payload: StudentPasswordChangePayload,
    authorization: str | None = Header(default=None),
) -> dict[str, str]:
    nim = payload.nim.strip()
    require_student_session(authorization, nim)
    validate_account_password(payload.new_password)
    try:
        changed = database_call(
            lambda: database.change_student_password(
                nim,
                payload.current_password,
                payload.new_password,
            )
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    if not changed:
        raise HTTPException(status_code=400, detail="Password saat ini tidak sesuai.")
    return {"message": "Password berhasil diubah."}


@app.get("/api/jobs")
async def list_jobs(
    profile: str = Query(min_length=2, max_length=120),
    page: int = Query(default=1, ge=1, le=100),
    page_size: int = Query(default=12, ge=1, le=30),
    location: str | None = Query(default=None, max_length=80),
    remote: bool | None = None,
    employment_type: str | None = Query(default=None, max_length=80),
) -> dict[str, Any]:
    return await fetch_jobs(profile, page, page_size, location, remote, employment_type)


@app.get("/api/admin/master-data")
async def list_master_data() -> list[dict[str, Any]]:
    return database_call(lambda: database.list("master_data"))


@app.post("/api/admin/master-data", status_code=201)
async def create_master_data(payload: MasterDataPayload) -> dict[str, Any]:
    return database_call(lambda: database.create("master_data", payload.model_dump()))


@app.put("/api/admin/master-data/{item_id}")
async def update_master_data(item_id: int, payload: MasterDataPayload) -> dict[str, Any]:
    item = database_call(lambda: database.update("master_data", item_id, payload.model_dump()))
    if item is None:
        raise HTTPException(status_code=404, detail="Data mata kuliah tidak ditemukan.")
    return item


@app.delete("/api/admin/master-data/{item_id}", status_code=204)
async def delete_master_data(item_id: int) -> None:
    if not database_call(lambda: database.delete("master_data", item_id)):
        raise HTTPException(status_code=404, detail="Data mata kuliah tidak ditemukan.")

@app.get("/api/admin/courses")
async def list_courses() -> list[dict[str, Any]]:
    return database_call(lambda: database.list("courses"))

@app.post("/api/admin/courses", status_code=201)
async def create_course(payload: CoursePayload) -> dict[str, Any]:
    return database_call(lambda: database.create("courses", payload.model_dump()))

@app.put("/api/admin/courses/{item_id}")
async def update_course(item_id: str, payload: CoursePayload) -> dict[str, Any]:
    item = database_call(lambda: database.update("courses", item_id, payload.model_dump()))
    if item is None:
        raise HTTPException(status_code=404, detail="Data mata kuliah tidak ditemukan.")
    return item

@app.delete("/api/admin/courses/{item_id}", status_code=204)
async def delete_course(item_id: str) -> None:
    if not database_call(lambda: database.delete("courses", item_id)):
        raise HTTPException(status_code=404, detail="Data mata kuliah tidak ditemukan.")

@app.get("/api/admin/mapping")
async def list_nlp_mapping() -> list[dict[str, Any]]:
    return database_call(lambda: database.list_nlp_mapping())

@app.post("/api/admin/mapping/generate")
async def generate_nlp_mapping() -> dict[str, int]:
    return database_call(lambda: database.generate_nlp_mapping())

@app.delete("/api/admin/mapping", status_code=200)
async def clear_nlp_mapping() -> dict[str, int]:
    deleted = database_call(lambda: database.clear_nlp_mapping())
    return {"deleted": deleted}

@app.post("/api/admin/courses/import")
async def import_courses(file: UploadFile = File(...)) -> dict[str, int]:
    filename = (file.filename or "").lower()
    if not filename.endswith(".xlsx"):
        raise HTTPException(status_code=415, detail="File harus berformat Excel .xlsx.")

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="File Excel kosong.")

    try:
        workbook = load_workbook(io.BytesIO(contents), read_only=False, data_only=True)
        worksheet = workbook.active
        header_row = None
        code_column = None
        name_column = None
        skkni_column = None
        cpl_column = None

        for row_number in range(1, min(worksheet.max_row, 30) + 1):
            normalized = {
                str(cell.value).strip().lower(): cell.column
                for cell in worksheet[row_number]
                if cell.value is not None
            }
            code_key = next((key for key in normalized if key in {"kode mk", "kode_mk", "kode mata kuliah"}), None)
            cpl_key = next((key for key in normalized if key in {"kode cpl", "kode_cpl", "cpl"}), None)
            if code_key and cpl_key:
                header_row = row_number
                code_column = normalized[code_key]
                cpl_column = normalized[cpl_key]
                name_key = next((key for key in normalized if key in {
                    "nama mk", "nama mata kuliah", "nama_mk", "mata kuliah", "name", "\\"
                }), None)
                name_column = normalized[name_key] if name_key else None
                if name_column is None:
                    headers = [worksheet.cell(row=row_number, column=column).value for column in range(1, worksheet.max_column + 1)]
                    for column, header in enumerate(headers, start=1):
                        if column not in {code_column, cpl_column} and header is not None:
                            name_column = column
                            break
                break

        if header_row is None or code_column is None or cpl_column is None:
            raise ValueError("Kolom Kode MK, Nama MK, dan Kode CPL tidak ditemukan.")
        if name_column is None:
            raise ValueError("Kolom Nama MK tidak ditemukan.")

        rows: list[tuple[str, str, list[str]]] = []
        for row_number in range(header_row + 1, worksheet.max_row + 1):
            code = worksheet.cell(row=row_number, column=code_column).value
            name = worksheet.cell(row=row_number, column=name_column).value
            cpl_text = worksheet.cell(row=row_number, column=cpl_column).value
            if code is None and name is None and cpl_text is None:
                continue
            cpl_codes = [
                cpl_code.strip()
                for cpl_code in re.split(r"[;,]", "" if cpl_text is None else str(cpl_text))
                if cpl_code.strip()
            ]
            rows.append((
                "" if code is None else str(code).strip(),
                "" if name is None else str(name).strip(),
                cpl_codes,
            ))
        workbook.close()
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=422, detail=f"File Excel tidak dapat diproses: {error}") from error

    if not rows:
        raise HTTPException(status_code=422, detail="Tidak ada data Mata Kuliah pada file Excel.")

    return database_call(lambda: database.import_courses(rows))

@app.get("/api/admin/cpl")
async def list_cpl() -> list[dict[str, Any]]:
    return database_call(lambda: database.list("cpl"))

@app.post("/api/admin/cpl", status_code=201)
async def create_cpl(payload: CplPayload) -> dict[str, Any]:
    return database_call(lambda: database.create("cpl", payload.model_dump()))

@app.put("/api/admin/cpl/{item_id}")
async def update_cpl(item_id: str, payload: CplPayload) -> dict[str, Any]:
    item = database_call(lambda: database.update("cpl", item_id, payload.model_dump()))
    if item is None:
        raise HTTPException(status_code=404, detail="Data CPL tidak ditemukan.")
    return item

@app.delete("/api/admin/cpl/{item_id}", status_code=204)
async def delete_cpl(item_id: str) -> None:
    if not database_call(lambda: database.delete("cpl", item_id)):
        raise HTTPException(status_code=404, detail="Data CPL tidak ditemukan.")

@app.post("/api/admin/cpl/import")
async def import_cpl(file: UploadFile = File(...)) -> dict[str, int]:
    filename = (file.filename or "").lower()
    if not filename.endswith(".xlsx"):
        raise HTTPException(status_code=415, detail="File harus berformat Excel .xlsx.")

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="File Excel kosong.")

    try:
        workbook = load_workbook(io.BytesIO(contents), read_only=True, data_only=True)
        worksheet = workbook.active
        header_row = None
        code_column = None
        description_column = None
        status_column = None
        reference_column = None

        for row_number in range(1, min(worksheet.max_row, 30) + 1):
            normalized = {
                str(cell.value).strip().lower(): cell.column
                for cell in worksheet[row_number]
                if cell.value is not None
            }
            code_key = next((key for key in normalized if key in {"kode cpl", "kode_cpl", "cpl"}), None)
            description_key = next((key for key in normalized if key in {"deskripsi cpl", "deskripsi", "deskripsi_cpl"}), None)
            reference_key = next((key for key in normalized if key in {"referensi", "referensi cpl", "reference"}), None)
            if code_key and description_key and reference_key:
                header_row = row_number
                code_column = normalized[code_key]
                description_column = normalized[description_key]
                reference_column = normalized[reference_key]
                break

        if header_row is None:
            raise ValueError("Kolom Kode CPL, Deskripsi CPL, dan Referensi tidak ditemukan.")

        rows: list[tuple[str, str, str]] = []
        for row_number in range(header_row + 1, worksheet.max_row + 1):
            code = worksheet.cell(row=row_number, column=code_column).value
            description = worksheet.cell(row=row_number, column=description_column).value
            reference = worksheet.cell(row=row_number, column=reference_column).value
            if code is None and description is None and reference is None:
                continue
            rows.append((
                "" if code is None else str(code).strip(),
                "" if description is None else str(description).strip(),
                "" if reference is None else str(reference).strip(),
            ))
        workbook.close()
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=422, detail=f"File Excel tidak dapat diproses: {error}") from error

    if not rows:
        raise HTTPException(status_code=422, detail="Tidak ada data CPL pada file Excel.")

    return database_call(lambda: database.import_cpls(rows))

@app.get("/api/admin/skkni")
async def list_skkni() -> list[dict[str, Any]]:
    return database_call(lambda: database.list("skkni"))

@app.post("/api/admin/skkni", status_code=201)
async def create_skkni(payload: SkkniPayload) -> dict[str, Any]:
    return database_call(lambda: database.create("skkni", payload.model_dump()))

@app.post("/api/admin/skkni/import")
async def import_skkni(file: UploadFile = File(...)) -> dict[str, int]:
    filename = (file.filename or "").lower()
    if not filename.endswith(".xlsx"):
        raise HTTPException(status_code=415, detail="File harus berformat Excel .xlsx.")

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="File Excel kosong.")

    try:
        workbook = load_workbook(io.BytesIO(contents), read_only=False, data_only=True)
        worksheet = workbook.active
        header_row = None
        code_column = None
        title_column = None
        description_column = None

        for row_number in range(1, min(worksheet.max_row or 0, 30) + 1):
            normalized = {
                str(cell.value).strip().lower(): cell.column
                for cell in worksheet[row_number]
                if cell.value is not None
            }
            code_key = next((key for key in normalized if key in {
                "kode unit skkni", "kode_unit_skkni", "kode skkni"
            }), None)
            title_key = next((key for key in normalized if key in {
                "judul unit", "judul_unit", "judul"
            }), None)
            description_key = next((key for key in normalized if key in {
                "deskripsi skkni", "deskripsi_skkni", "deskripsi"
            }), None)
            status_key = next((key for key in normalized if key in {
                "status uk", "status_uk", "status"
            }), None)
            if code_key and title_key:
                header_row = row_number
                code_column = normalized[code_key]
                title_column = normalized[title_key]
                description_column = normalized[description_key] if description_key else None
                status_column = normalized[status_key] if status_key else None
                break

        if header_row is None:
            raise ValueError("Kolom Kode Unit SKKNI dan Judul Unit tidak ditemukan.")

        rows: list[tuple[str, str, str | None, str | None]] = []
        for row_number in range(header_row + 1, (worksheet.max_row or 0) + 1):
            code = worksheet.cell(row=row_number, column=code_column).value
            title = worksheet.cell(row=row_number, column=title_column).value
            description = (
                worksheet.cell(row=row_number, column=description_column).value
                if description_column is not None
                else None
            )
            status_uk = (
                worksheet.cell(row=row_number, column=status_column).value
                if status_column is not None
                else None
            )
            if code is None and title is None and description is None and status_uk is None:
                continue
            rows.append((
                "" if code is None else str(code).strip(),
                "" if title is None else str(title).strip(),
                None if description is None or not str(description).strip() else str(description).strip(),
                None if status_uk is None or not str(status_uk).strip() else str(status_uk).strip(),
            ))
        workbook.close()
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=422, detail=f"File Excel tidak dapat diproses: {error}") from error

    if not rows:
        raise HTTPException(status_code=422, detail="Tidak ada data SKKNI pada file Excel.")

    return database_call(lambda: database.import_skkni(rows))

@app.put("/api/admin/skkni/{item_id}")
async def update_skkni(item_id: str, payload: SkkniPayload) -> dict[str, Any]:
    item = database_call(lambda: database.update("skkni", item_id, payload.model_dump()))
    if item is None:
        raise HTTPException(status_code=404, detail="Data SKKNI tidak ditemukan.")
    return item

@app.delete("/api/admin/skkni/{item_id}", status_code=204)
async def delete_skkni(item_id: str) -> None:
    if not database_call(lambda: database.delete("skkni", item_id)):
        raise HTTPException(status_code=404, detail="Data SKKNI tidak ditemukan.")

@app.get("/api/admin/function-occupations")
async def list_function_occupations() -> list[dict[str, Any]]:
    return database_call(lambda: database.list("function_occupations"))

@app.post("/api/admin/function-occupations", status_code=201)
async def create_function_occupation(payload: FunctionOccupationPayload) -> dict[str, Any]:
    return database_call(lambda: database.create("function_occupations", payload.model_dump()))

@app.post("/api/admin/function-occupations/import")
async def import_function_occupations(file: UploadFile = File(...)) -> dict[str, int]:
    filename = (file.filename or "").lower()
    if not filename.endswith(".xlsx"):
        raise HTTPException(status_code=415, detail="File harus berformat Excel .xlsx.")

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="File Excel kosong.")

    try:
        workbook = load_workbook(io.BytesIO(contents), read_only=False, data_only=True)
        worksheet = workbook.active
        header_row = None
        code_column = None
        name_column = None

        for row_number in range(1, min(worksheet.max_row or 0, 30) + 1):
            normalized = {
                str(cell.value).strip().lower(): cell.column
                for cell in worksheet[row_number]
                if cell.value is not None
            }
            code_key = next((key for key in normalized if key in {
                "kode okupasi", "kode_okupasi", "kode profesi"
            }), None)
            name_key = next((key for key in normalized if key in {
                "nama okupasi", "nama_okupasi", "nama profesi", "name"
            }), None)
            skkni_key = next((key for key in normalized if key in {
                "kode unit skkni", "kode_unit_skkni", "kode skkni"
            }), None)
            if code_key and name_key:
                header_row = row_number
                code_column = normalized[code_key]
                name_column = normalized[name_key]
                skkni_column = normalized[skkni_key] if skkni_key else None
                break

        if header_row is None:
            raise ValueError("Kolom Kode Okupasi dan Nama Okupasi tidak ditemukan.")

        rows: list[tuple[str, str, list[str]]] = []
        for row_number in range(header_row + 1, (worksheet.max_row or 0) + 1):
            code = worksheet.cell(row=row_number, column=code_column).value
            name = worksheet.cell(row=row_number, column=name_column).value
            skkni_text = (
                worksheet.cell(row=row_number, column=skkni_column).value
                if skkni_column is not None
                else None
            )
            if code is None and name is None and skkni_text is None:
                continue
            skkni_codes = [
                code.strip()
                for code in re.split(r"[;,]", "" if skkni_text is None else str(skkni_text))
                if code.strip()
            ]
            rows.append((
                "" if code is None else str(code).strip(),
                "" if name is None else str(name).strip(),
                skkni_codes,
            ))
        workbook.close()
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=422, detail=f"File Excel tidak dapat diproses: {error}") from error

    if not rows:
        raise HTTPException(status_code=422, detail="Tidak ada data Okupasi pada file Excel.")

    if skkni_column is not None:
        return database_call(lambda: database.import_occupation_mappings(rows))
    return database_call(lambda: database.import_function_occupations([
        (code, name) for code, name, _ in rows
    ]))

@app.put("/api/admin/function-occupations/{item_id}")
async def update_function_occupation(item_id: str, payload: FunctionOccupationPayload) -> dict[str, Any]:
    item = database_call(lambda: database.update("function_occupations", item_id, payload.model_dump()))
    if item is None:
        raise HTTPException(status_code=404, detail="Data fungsi okupasi tidak ditemukan.")
    return item

@app.delete("/api/admin/function-occupations/{item_id}", status_code=204)
async def delete_function_occupation(item_id: str) -> None:
    if not database_call(lambda: database.delete("function_occupations", item_id)):
        raise HTTPException(status_code=404, detail="Data fungsi okupasi tidak ditemukan.")

@app.get("/api/admin/students")
async def list_students() -> list[dict[str, Any]]:
    return database_call(lambda: database.list("students"))

@app.get("/api/admin/students/{item_id}/details")
async def student_details(item_id: int) -> dict[str, Any]:
    details = database_call(lambda: database.student_details(item_id))
    if details is None:
        raise HTTPException(status_code=404, detail="Data mahasiswa tidak ditemukan.")
    for course in details["transcript"]["courses"]:
        grade_point = float(course.pop("grade_point"))
        course.pop("credit", None)
        if not course.get("grade"):
            course["grade"] = GRADE_LABELS_BY_POINTS.get(
                f"{grade_point:.2f}",
                f"{grade_point:.2f}",
            )
    return details

@app.post("/api/admin/students", status_code=201)
async def create_student(payload: StudentPayload) -> dict[str, Any]:
    return database_call(lambda: database.create("students", payload.model_dump()))

@app.put("/api/admin/students/{item_id}")
async def update_student(item_id: int, payload: StudentPayload) -> dict[str, Any]:
    item = database_call(lambda: database.update("students", item_id, payload.model_dump()))
    if item is None:
        raise HTTPException(status_code=404, detail="Data mahasiswa tidak ditemukan.")
    return item

@app.delete("/api/admin/students/{item_id}", status_code=204)
async def delete_student(item_id: int) -> None:
    if not database_call(lambda: database.delete("students", item_id)):
        raise HTTPException(status_code=404, detail="Data mahasiswa tidak ditemukan.")


@app.get("/api/admin/accounts")
async def list_accounts() -> list[dict[str, Any]]:
    return database_call(lambda: database.list_accounts())


@app.post("/api/admin/accounts", status_code=201)
async def create_admin_account(payload: AdminAccountCreatePayload) -> dict[str, Any]:
    username = payload.username.strip()
    if len(username) < 3:
        raise HTTPException(status_code=422, detail="Username minimal 3 karakter.")
    validate_account_password(payload.password)
    return account_call(
        lambda: database.create_admin_account(username, payload.password)
    )


@app.put("/api/admin/accounts/{account_id}")
async def update_account(
    account_id: int,
    payload: AccountUpdatePayload,
) -> dict[str, Any]:
    values = payload.model_dump(exclude_unset=True, exclude_none=True)
    if "username" in values:
        values["username"] = values["username"].strip()
        if len(values["username"]) < 3:
            raise HTTPException(status_code=422, detail="Username minimal 3 karakter.")
    if not values:
        raise HTTPException(
            status_code=422,
            detail="Isi username atau password baru.",
        )
    if "password" in values:
        validate_account_password(values["password"])
    account = account_call(lambda: database.update_account(account_id, values))
    if account is None:
        raise HTTPException(status_code=404, detail="Akun tidak ditemukan.")
    return account


@app.delete("/api/admin/accounts/{account_id}", status_code=204)
async def delete_admin_account(account_id: int) -> None:
    if not account_call(lambda: database.delete_account(account_id)):
        raise HTTPException(status_code=404, detail="Akun tidak ditemukan.")


@app.post("/api/admin/students/import")
async def import_students(file: UploadFile = File(...)) -> dict[str, int]:
    filename = (file.filename or "").lower()
    if not filename.endswith(".xlsx"):
        raise HTTPException(status_code=415, detail="File harus berformat Excel .xlsx.")

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="File Excel kosong.")

    try:
        workbook = load_workbook(io.BytesIO(contents), read_only=True, data_only=True)
        worksheet = workbook.active
        header_row = None
        nim_column = None
        name_column = None

        for row_number in range(1, min(worksheet.max_row, 30) + 1):
            normalized = {
                str(cell.value).strip().lower(): cell.column
                for cell in worksheet[row_number]
                if cell.value is not None
            }
            nim_key = next((key for key in normalized if key in {"nim", "nomor induk mahasiswa"}), None)
            name_key = next((key for key in normalized if key in {"nama", "nama lengkap", "nama mahasiswa"}), None)
            if nim_key and name_key:
                header_row = row_number
                nim_column = normalized[nim_key]
                name_column = normalized[name_key]
                break

        if header_row is None:
            raise ValueError("Kolom NIM dan Nama tidak ditemukan.")

        rows: list[tuple[str, str]] = []
        for row_number in range(header_row + 1, worksheet.max_row + 1):
            nim = worksheet.cell(row=row_number, column=nim_column).value
            name = worksheet.cell(row=row_number, column=name_column).value
            if nim is None and name is None:
                continue
            if nim is None or name is None:
                continue
            rows.append((str(nim).strip(), str(name).strip()))

        workbook.close()
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(status_code=422, detail=f"File Excel tidak dapat diproses: {error}") from error

    if not rows:
        raise HTTPException(status_code=422, detail="Tidak ada data mahasiswa pada file Excel.")

    try:
        return database_call(lambda: database.import_students(rows))
    except HTTPException:
        raise


@app.post("/api/transcript/preview")
async def preview_transcript(
    file: UploadFile = File(...),
    nim: str = Form(...),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    require_student_session(authorization, nim.strip())
    contents = await read_transcript_pdf(file)
    try:
        courses = extract_courses(contents)
    except Exception as error:
        raise HTTPException(status_code=422, detail=f"PDF tidak dapat diproses: {error}") from error
    if not courses:
        raise HTTPException(status_code=422, detail="Mata kuliah yang dikenali belum ditemukan di PDF.")
    return {
        "filename": file.filename or "transkrip.pdf",
        "courses": courses,
    }


@app.post("/api/analyze")
async def analyze_transcript(
    file: UploadFile = File(...),
    nim: str = Form(...),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    require_student_session(authorization, nim.strip())
    contents = await read_transcript_pdf(file)
    try:
        courses = extract_courses(contents)
    except Exception as error:
        raise HTTPException(status_code=422, detail=f"PDF tidak dapat diproses: {error}") from error
    if not courses:
        raise HTTPException(status_code=422, detail="Mata kuliah yang dikenali belum ditemukan di PDF.")
    if len(courses) < 2:
        raise HTTPException(
            status_code=422,
            detail="Transkrip harus memuat minimal dua mata kuliah yang dikenali.",
        )
    try:
        result = database_call(
            lambda: database.analyze_student_transcript(
                nim.strip(),
                courses,
                file.filename or "transkrip.pdf",
            )
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    profiles = result["profiles"]
    if not profiles:
        raise HTTPException(
            status_code=422,
            detail="Tidak ada pemetaan profesi yang cocok dengan mata kuliah transkrip.",
        )
    try:
        jobs = await fetch_jobs(profiles[0]["name"])
        jobs_error = None
    except HTTPException as error:
        if error.status_code not in (502, 503):
            raise
        jobs = {
            "jobs": [],
            "page": 1,
            "page_size": 12,
            "total": 0,
            "has_next": False,
            "source": "unavailable",
        }
        jobs_error = error.detail
    return {
        "filename": file.filename,
        "history_id": result["history_id"],
        "courses": result["courses"],
        "profiles": profiles,
        "top_profile": profiles[0],
        **jobs,
        **({"jobs_error": jobs_error} if jobs_error else {}),
    }


@app.get("/api/student/matching-history")
async def list_matching_history(
    nim: str = Query(..., min_length=5, max_length=30),
    authorization: str | None = Header(default=None),
) -> list[dict[str, Any]]:
    require_student_session(authorization, nim.strip())
    return database_call(lambda: database.list_matching_history(nim.strip()))


@app.delete("/api/student/matching-history")
async def clear_matching_history(
    nim: str = Query(..., min_length=5, max_length=30),
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    require_student_session(authorization, nim.strip())
    try:
        deleted_history = database_call(
            lambda: database.clear_matching_history(nim.strip())
        )
    except ValueError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return {
        "message": "Riwayat dan hasil pencocokan berhasil dihapus.",
        "deleted_history": deleted_history,
    }
