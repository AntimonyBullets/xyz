import unittest

from job_watcher import fetch, is_fresher_likely, is_software_dev, required_experience_years


class JobClassificationTests(unittest.TestCase):
    def test_fetch_keeps_job_description_for_experience_check(self):
        source = lambda _: [("Associate Software Engineer", "job-url", "India", "3 years experience")]
        _, jobs, error = fetch((source, "example"))
        self.assertIsNone(error)
        self.assertEqual(jobs[0][3], "3 years experience")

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
