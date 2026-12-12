import unittest
import csv
import tempfile
from pathlib import Path
from unittest.mock import patch

from job_watcher import (
    build_tasks,
    fetch,
    is_fresher_likely,
    is_software_dev,
    load_mapped_sources,
    required_experience_years,
    wd,
)


class JobClassificationTests(unittest.TestCase):
    def test_fetch_keeps_job_description_for_experience_check(self):
        source = lambda _: [("Associate Software Engineer", "job-url", "India", "3 years experience")]
        _, _, jobs, error = fetch((source, "example", "Example Co"))
        self.assertIsNone(error)
        self.assertEqual(jobs[0][3], "3 years experience")

    def test_mapped_sources_are_added_once_with_company_names(self):
        mapped = load_mapped_sources()
        tasks = build_tasks()
        self.assertTrue(mapped)
        task_keys = [(task[0], task[1]) for task in tasks]
        for fetcher, board_id, company in mapped:
            with self.subTest(company=company):
                self.assertEqual(task_keys.count((fetcher, board_id)), 1)
                task = tasks[task_keys.index((fetcher, board_id))]
                self.assertEqual(task[2], company)

    def test_mapping_rejects_unsupported_platform(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mapped.csv"
            with path.open("w", encoding="utf-8", newline="") as output:
                writer = csv.writer(output)
                writer.writerow(("Company_Name", "ATS_Platform", "Board_ID"))
                writer.writerow(("Example Co", "Unknown ATS", "example"))
            with self.assertRaisesRegex(ValueError, "unsupported ATS platform"):
                load_mapped_sources(path)

    def test_workday_searches_engineer_developer_and_software_jobs_once(self):
        searches = []
        posting = {
            "title": "Software Developer Intern",
            "externalPath": "/job/1",
            "locationsText": "India",
            "bulletFields": [],
        }

        def fake_post(url, body):
            searches.append(body["searchText"])
            return {"jobPostings": [posting]}

        with patch("job_watcher.post", side_effect=fake_post):
            jobs = list(wd("example|wd1|careers"))

        self.assertEqual(searches, ["engineer", "engineer", "engineer", "developer", "software"])
        self.assertEqual(len(jobs), 1)

    def test_software_dev_filter_includes_related_technical_roles(self):
        for title in (
            "DevOps Engineer",
            "AI/ML Engineer",
            "Forward Deployed Engineer",
            "Web Scraper",
            "Cloud Platform Engineer",
            "Data Engineer",
            "Machine Learning Scientist",
        ):
            with self.subTest(title=title):
                self.assertTrue(is_software_dev(title))

    def test_software_dev_filter_excludes_nontechnical_or_senior_roles(self):
        for title in (
            "Mechanical Engineer",
            "Senior DevOps Engineer",
            "Finance Manager",
            "AI Product Analyst",
        ):
            with self.subTest(title=title):
                self.assertFalse(is_software_dev(title))

    def test_fresher_likely_rejects_explicit_multi_year_requirements(self):
        for description in (
            "Minimum 3 years of experience required.",
            "2-4 years of relevant experience.",
            "At least 2 years' experience in software development.",
        ):
            with self.subTest(description=description):
                self.assertFalse(is_fresher_likely("Associate Software Engineer", description))

    def test_fresher_likely_keeps_entry_roles_with_zero_to_one_years(self):
        self.assertTrue(is_fresher_likely("Associate Software Engineer", "0-1 years of experience."))
        self.assertTrue(is_fresher_likely("Software Engineer", "This is an entry-level role."))

    def test_preferred_experience_is_not_treated_as_a_requirement(self):
        description = "Entry-level role; 3 years of experience preferred."
        self.assertEqual(required_experience_years(description), 0)
        self.assertTrue(is_fresher_likely("Software Engineer", description))


if __name__ == "__main__":
    unittest.main()
