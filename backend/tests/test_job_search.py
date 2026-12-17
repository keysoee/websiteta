import unittest

from app.main import fetch_findwork_search, job_search_terms, normalize_findwork_job


class JobSearchTests(unittest.TestCase):
    def test_data_analyst_profile_searches_related_job_titles(self):
        terms = job_search_terms("ANALIS DATA (DATA ANALYST)")

        self.assertIn("Data Analyst", terms)
        self.assertIn("Business Intelligence Analyst", terms)
        self.assertIn("Data Scientist", terms)

    def test_other_profession_profiles_expand_to_related_titles(self):
        profiles = (
            "Business Analyst",
            "System Analyst",
            "Frontend Developer",
            "Backend Developer",
            "Software Quality Assurance",
        )

        for profile in profiles:
            with self.subTest(profile=profile):
                self.assertGreater(len(job_search_terms(profile)), 1)

    def test_related_titles_rank_above_unrelated_titles(self):
        profile = "ANALIS DATA (DATA ANALYST)"
        terms = job_search_terms(profile)
        related = normalize_findwork_job(
            {"role": "Business Intelligence Analyst"},
            profile,
            terms,
        )
        unrelated = normalize_findwork_job(
            {"role": "Graphic Designer"},
            profile,
            terms,
        )

        self.assertGreater(related["relevance"], unrelated["relevance"])


class FindworkRequestTests(unittest.IsolatedAsyncioTestCase):
    async def test_search_uses_one_page_per_related_term(self):
        class Response:
            def raise_for_status(self):
                pass

            def json(self):
                return {
                    "results": [{"role": "Data Analyst"}],
                    "next": "https://findwork.dev/api/jobs/?page=2",
                }

        class Client:
            def __init__(self):
                self.requests = []

            async def get(self, url, **kwargs):
                self.requests.append((url, kwargs))
                return Response()

        client = Client()
        profile = "ANALIS DATA (DATA ANALYST)"
        terms = job_search_terms(profile)
        jobs = await fetch_findwork_search(
            client,
            "https://findwork.dev/api/jobs/",
            "test-token",
            profile,
            terms,
            terms[0],
        )

        self.assertEqual(len(client.requests), 1)
        self.assertEqual(client.requests[0][1]["params"], {"search": terms[0], "page": 1})
        self.assertEqual(jobs[0]["title"], "Data Analyst")


if __name__ == "__main__":
    unittest.main()
