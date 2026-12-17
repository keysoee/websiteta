import io
import unittest

from fastapi import HTTPException

from app.main import (
    MAX_TRANSCRIPT_BYTES,
    analyze_transcript,
    read_transcript_pdf,
)


class MockUploadFile:
    content_type = "application/pdf"
    filename = "transcript.pdf"

    def __init__(self, content):
        self.content = io.BytesIO(content)
        self.read_sizes = []

    async def read(self, size=-1):
        self.read_sizes.append(size)
        return self.content.read(size)


class TranscriptUploadTests(unittest.IsolatedAsyncioTestCase):
    async def test_analyze_requires_student_session(self):
        file = MockUploadFile(b"%PDF")

        with self.assertRaises(HTTPException) as raised:
            await analyze_transcript(file=file, nim="202300001", authorization=None)

        self.assertEqual(raised.exception.status_code, 401)
        self.assertEqual(file.read_sizes, [])

    async def test_pdf_upload_is_read_only_up_to_the_limit_plus_one(self):
        file = MockUploadFile(b"x" * (MAX_TRANSCRIPT_BYTES + 1))

        with self.assertRaises(HTTPException) as raised:
            await read_transcript_pdf(file)

        self.assertEqual(raised.exception.status_code, 413)
        self.assertEqual(file.read_sizes, [MAX_TRANSCRIPT_BYTES + 1])


if __name__ == "__main__":
    unittest.main()
