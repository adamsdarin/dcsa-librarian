from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from library_custodian.runner import (
    EXIT_FINDINGS,
    EXIT_LIBRARY_PROBLEM,
    EXIT_NO_FINDINGS,
    EXIT_SOURCE_ERROR,
    render_text_summary,
    run_scheduled_job,
    source_health,
)
from library_custodian.schedule import (
    Job,
    cron_expression,
    due_today,
    expand_days,
    load_schedule,
    period_key,
    render,
    satisfies_expectation,
    to_utc,
)


PAGE_URL = "https://www.dcsa.mil/resources/"


def job(**overrides: object) -> Job:
    base = {
        "id": "j",
        "description": "",
        "action": "discover",
        "local_times": ("09:00",),
        "days_of_month": "1",
        "sources": (),
        "once_per_period": None,
        "expect": None,
        "rationale": "",
    }
    base.update(overrides)
    return Job(**base)  # type: ignore[arg-type]


class ConversionTests(unittest.TestCase):
    def test_eastern_morning_converts_to_utc_afternoon(self) -> None:
        self.assertEqual(to_utc("09:00", -5), (14, 0, 0))
        self.assertEqual(to_utc("12:00", -5), (17, 0, 0))
        self.assertEqual(to_utc("15:00", -5), (20, 0, 0))

    def test_conversion_reports_a_day_shift(self) -> None:
        self.assertEqual(to_utc("21:00", -5), (2, 0, 1))

    def test_declared_jobs_render_the_expected_crons(self) -> None:
        schedule = load_schedule(Path("config/schedule.json"))
        rendered = {j.id: cron_expression(j, schedule.utc_offset_hours) for j in schedule.jobs}
        self.assertEqual(rendered["monthly-scan"], "0 14 1 * *")
        self.assertEqual(rendered["monthly-integrity"], "30 14 1 * *")
        self.assertEqual(rendered["voi-release-watch"], "0 14,17,20 28-31,1-3 * *")

    def test_the_integrity_job_audits_rather_than_scans(self) -> None:
        schedule = load_schedule(Path("config/schedule.json"))
        self.assertEqual(schedule.job("monthly-integrity").action, "doctor")
        self.assertEqual(schedule.job("monthly-scan").action, "discover")

    def test_an_unknown_action_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "s.json"
            path.write_text(
                json.dumps({"jobs": [{"id": "j", "action": "delete-everything", "local_times": ["09:00"]}]}),
                encoding="utf-8",
            )
            with self.assertRaises(ValueError) as caught:
                load_schedule(path)
        self.assertIn("unsupported action", str(caught.exception))

    def test_day_crossing_conversion_is_refused_not_silently_wrong(self) -> None:
        with self.assertRaises(ValueError) as caught:
            cron_expression(job(local_times=("21:00",), days_of_month="1"), -5)
        self.assertIn("crosses midnight", str(caught.exception))

    def test_mixed_minutes_cannot_share_one_expression(self) -> None:
        with self.assertRaises(ValueError):
            cron_expression(job(local_times=("09:00", "09:30")), -5)


class SchtasksRenderingTests(unittest.TestCase):
    def test_ranges_expand_because_schtasks_cannot_read_them(self) -> None:
        self.assertEqual(expand_days("28-31,1-3"), "28,29,30,31,1,2,3")

    def test_single_day_passes_through(self) -> None:
        self.assertEqual(expand_days("1"), "1")

    def test_out_of_range_day_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            expand_days("30-33")

    def test_rendered_tasks_carry_expanded_days(self) -> None:
        schedule = load_schedule(Path("config/schedule.json"))
        output = render("schtasks", schedule, "run-scan.cmd")
        self.assertIn("/d 28,29,30,31,1,2,3", output)
        self.assertNotIn("28-31", output)

    def test_github_actions_is_not_an_available_runner(self) -> None:
        # DCSA blocks hosted CI runners; a CI adapter would fail every run
        # while still looking like monitoring
        schedule = load_schedule(Path("config/schedule.json"))
        with self.assertRaises(ValueError):
            render("github-actions", schedule, "x")


class TextReportTests(unittest.TestCase):
    def _summary(self, **overrides: object) -> dict:
        base = {
            "job_id": "watch",
            "period": "2026-03",
            "ran_at": "2026-03-31T14:00:00+00:00",
            "sources_scanned": ["dcsa-nisp-tools"],
            "sources_errored": [],
            "manifest_checked": True,
            "findings": {"changed": [], "new_urls": [], "candidates": []},
        }
        base.update(overrides)
        return base

    def test_an_unreachable_source_is_never_reported_as_clean(self) -> None:
        text = render_text_summary(self._summary(sources_errored=["dcsa-nisp-tools"]), EXIT_SOURCE_ERROR)
        self.assertIn("INCOMPLETE", text)
        self.assertIn("did NOT clear those sources", text)
        self.assertNotIn("No changes detected", text)

    def test_findings_are_listed_with_their_urls(self) -> None:
        text = render_text_summary(
            self._summary(findings={"changed": ["https://x/a.pdf"], "new_urls": [], "candidates": ["https://x/a.pdf"]}),
            EXIT_FINDINGS,
        )
        self.assertIn("1 item(s) need review", text)
        self.assertIn("https://x/a.pdf", text)

    def test_a_clean_scan_says_so_plainly(self) -> None:
        self.assertIn("No changes detected", render_text_summary(self._summary(), EXIT_NO_FINDINGS))


class PeriodTests(unittest.TestCase):
    def _key(self, iso: str) -> str | None:
        return period_key(job(once_per_period="month"), datetime.fromisoformat(iso).replace(tzinfo=timezone.utc))

    def test_month_end_and_early_next_month_share_a_period(self) -> None:
        # 28-31 March and 1-3 April are both hunting the March issue
        self.assertEqual(self._key("2026-03-31T14:00:00"), "2026-03")
        self.assertEqual(self._key("2026-04-02T14:00:00"), "2026-03")

    def test_mid_month_belongs_to_its_own_period(self) -> None:
        self.assertEqual(self._key("2026-04-15T14:00:00"), "2026-04")

    def test_period_rolls_back_across_the_year_boundary(self) -> None:
        self.assertEqual(self._key("2026-01-02T14:00:00"), "2025-12")

    def test_jobs_without_a_period_have_no_key(self) -> None:
        self.assertIsNone(period_key(job(), datetime.now(timezone.utc)))


class DueTodayTests(unittest.TestCase):
    def test_ranges_and_lists(self) -> None:
        watch = job(days_of_month="28-31,1-3")
        self.assertTrue(due_today(watch, datetime(2026, 3, 30).date()))
        self.assertTrue(due_today(watch, datetime(2026, 4, 2).date()))
        self.assertFalse(due_today(watch, datetime(2026, 4, 15).date()))


class ExpectationTests(unittest.TestCase):
    def test_percent_encoding_does_not_defeat_the_match(self) -> None:
        self.assertTrue(
            satisfies_expectation("https://x/Portals/128/260331%20VOI%20Newsletter.pdf", "voi newsletter")
        )

    def test_an_unrelated_document_does_not_satisfy(self) -> None:
        self.assertFalse(satisfies_expectation("https://x/docs/new-job-aid.pdf", "voi newsletter"))

    def test_no_expectation_means_any_finding_satisfies(self) -> None:
        self.assertTrue(satisfies_expectation("https://x/anything.pdf", None))

    def test_every_naming_convention_dcsa_has_used_is_matched(self) -> None:
        # observed live on the NISP Tools page, 2026-09-07: this publication has
        # been renamed at least four times, and one issue is a Bulletin rather
        # than a Newsletter. An expectation of "voi newsletter" would have missed
        # it and left the release window open.
        declared = load_schedule(Path("config/schedule.json")).job("voi-release-watch").expect
        for name in (
            "VOI_January_2016.pdf",
            "Voice-of-Industry_June2023.pdf",
            "260831%20VOI%20Newsletter.pdf",
            "251031%20VOI%20Bulletin.pdf",
            "VOI_Special_Bulletin_11Sept23.pdf",
        ):
            with self.subTest(name=name):
                self.assertTrue(satisfies_expectation(f"https://www.dcsa.mil/Portals/128/Documents/CTP/tools/{name}", declared))

    def test_the_expectation_still_excludes_unrelated_documents(self) -> None:
        declared = load_schedule(Path("config/schedule.json")).job("voi-release-watch").expect
        self.assertFalse(satisfies_expectation("https://www.dcsa.mil/Portals/128/x/FCL_Orientation_Handbook.pdf", declared))


class StubFetcher:
    links: list[str] = ["/docs/known.pdf"]
    fail = False

    def __init__(self, **_kwargs: object) -> None:
        pass

    def get(self, url: str) -> tuple[bytes, dict[str, str]]:
        if type(self).fail:
            raise OSError("source unreachable")
        anchors = "".join(f'<a href="{href}">doc</a>' for href in type(self).links)
        return anchors.encode(), {"content_type": "text/html", "final_url": url, "etag": "", "last_modified": "", "content_length": ""}

    def head(self, url: str) -> dict[str, str]:
        return {"content_type": "application/pdf", "etag": "v1", "last_modified": "", "content_length": "", "final_url": url}


class ScheduledRunTests(unittest.TestCase):
    def _fixture(self, root: Path, expect: str | None = None) -> tuple[Path, Path]:
        registry = root / "registry.json"
        registry.write_text(
            json.dumps(
                {
                    "settings": {"delay_seconds": 0},
                    "sources": [{"id": "dcsa-test", "enabled": True, "url": PAGE_URL, "allowed_domains": ["dcsa.mil"], "max_depth": 0, "max_pages": 1}],
                }
            ),
            encoding="utf-8",
        )
        schedule = root / "schedule.json"
        schedule.write_text(
            json.dumps(
                {
                    "timezone": "America/New_York",
                    "utc_offset_hours": -5,
                    "jobs": [
                        {
                            "id": "watch",
                            "description": "",
                            "local_times": ["09:00", "12:00", "15:00"],
                            "days_of_month": "28-31,1-3",
                            "sources": ["dcsa-test"],
                            "once_per_period": "month",
                            "expect": expect,
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        return registry, schedule

    def _run(self, root: Path, registry: Path, schedule: Path, when: str) -> tuple[dict, int]:
        return run_scheduled_job(
            job_id="watch",
            schedule_path=schedule,
            library_root=None,
            registry_path=registry,
            state_dir=root / "state",
            quarantine_dir=root / "quarantine",
            now=datetime.fromisoformat(when).replace(tzinfo=timezone.utc),
        )

    def test_issue_period_uses_declared_local_date_at_utc_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry, schedule = self._fixture(root, expect="voi")
            with mock.patch("library_custodian.discovery.Fetcher", StubFetcher):
                StubFetcher.links = ["/docs/known.pdf"]
                StubFetcher.fail = False
                before, _ = self._run(root, registry, schedule, "2026-04-04T02:00:00")
                after, _ = self._run(root, registry, schedule, "2026-04-04T05:00:00")
            self.assertEqual(before["period"], "2026-03")
            self.assertEqual(after["period"], "2026-04")

    def test_window_closes_once_the_issue_is_found_and_reopens_next_period(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry, schedule = self._fixture(root)
            with mock.patch("library_custodian.discovery.Fetcher", StubFetcher):
                StubFetcher.links = ["/docs/known.pdf"]
                StubFetcher.fail = False

                # first poll of the window only establishes a baseline
                first, code = self._run(root, registry, schedule, "2026-03-30T14:00:00")
                self.assertEqual(code, EXIT_NO_FINDINGS)
                self.assertIsNone(first["period_marker"])
                self.assertEqual(first["period"], "2026-03")

                # the issue lands: a new URL appears on the page
                StubFetcher.links = ["/docs/known.pdf", "/docs/260331-voi.pdf"]
                second, code = self._run(root, registry, schedule, "2026-03-31T14:00:00")
                self.assertEqual(code, EXIT_FINDINGS)
                self.assertIn("https://www.dcsa.mil/docs/260331-voi.pdf", second["findings"]["new_urls"])
                self.assertIsNotNone(second["period_marker"])

                # remaining polls in the window have nothing left to do,
                # including the ones that fall in early April
                third, code = self._run(root, registry, schedule, "2026-04-02T14:00:00")
                self.assertEqual(code, EXIT_NO_FINDINGS)
                self.assertEqual(third["skipped"], "period_already_satisfied")

                # the next month's window is a fresh period and polls again
                fourth, code = self._run(root, registry, schedule, "2026-04-29T14:00:00")
                self.assertNotIn("skipped", fourth)
                self.assertEqual(fourth["period"], "2026-04")

    def test_an_unrelated_document_does_not_close_the_window(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry, schedule = self._fixture(root, expect="voi newsletter")
            with mock.patch("library_custodian.discovery.Fetcher", StubFetcher):
                StubFetcher.fail = False
                StubFetcher.links = ["/docs/known.pdf"]
                self._run(root, registry, schedule, "2026-03-29T14:00:00")

                # DCSA posts something unrelated mid-window
                StubFetcher.links = ["/docs/known.pdf", "/docs/new-job-aid.pdf"]
                unrelated, code = self._run(root, registry, schedule, "2026-03-30T14:00:00")
                self.assertEqual(code, EXIT_FINDINGS)
                self.assertEqual(unrelated["satisfying_findings"], [])
                self.assertIsNone(unrelated["period_marker"], "an unrelated document must not end the polling")

                # the awaited issue lands on the 31st and is still caught
                StubFetcher.links = ["/docs/known.pdf", "/docs/new-job-aid.pdf", "/docs/260331%20VOI%20Newsletter.pdf"]
                awaited, code = self._run(root, registry, schedule, "2026-03-31T14:00:00")
                self.assertEqual(code, EXIT_FINDINGS)
                self.assertEqual(len(awaited["satisfying_findings"]), 1)
                self.assertIsNone(awaited["period_marker"], 'Filename match requires actual issue-period review before polling may stop')

    def test_a_failed_source_leaves_the_window_open(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry, schedule = self._fixture(root)
            with mock.patch("library_custodian.discovery.Fetcher", StubFetcher):
                StubFetcher.links = ["/docs/known.pdf"]
                StubFetcher.fail = True
                summary, code = self._run(root, registry, schedule, "2026-03-30T14:00:00")

            self.assertEqual(code, EXIT_SOURCE_ERROR)
            self.assertEqual(summary["sources_errored"], ["dcsa-test"])
            # an incomplete scan must not suppress the remaining polls
            self.assertIsNone(summary["period_marker"])

    def _opt_out_of_probing(self, registry: Path) -> None:
        data = json.loads(registry.read_text(encoding="utf-8"))
        data["sources"][0]["verify_known"] = False
        registry.write_text(json.dumps(data), encoding="utf-8")

    def test_a_source_opted_out_of_probing_is_not_failed_for_it(self) -> None:
        # Trusted Workforce files sit on a host whose robots.txt refuses the
        # Librarian, so the registry turns probing off; its listing still reads.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry, schedule = self._fixture(root)
            self._opt_out_of_probing(registry)
            with mock.patch("library_custodian.discovery.Fetcher", StubFetcher):
                StubFetcher.links = ["/docs/known.pdf"]
                StubFetcher.fail = False
                self._run(root, registry, schedule, "2026-03-29T14:00:00")
                summary, code = self._run(root, registry, schedule, "2026-03-30T14:00:00")

            self.assertEqual(code, EXIT_NO_FINDINGS)
            self.assertEqual(summary["sources_errored"], [])
            self.assertEqual(summary["sources_not_probed"], ["dcsa-test"])
            text = render_text_summary(summary, code)
            self.assertIn("not probed", text)
            self.assertIn("dcsa-test", text)

    def test_a_source_opted_out_of_probing_still_reports_a_new_document(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry, schedule = self._fixture(root)
            self._opt_out_of_probing(registry)
            with mock.patch("library_custodian.discovery.Fetcher", StubFetcher):
                StubFetcher.links = ["/docs/known.pdf"]
                StubFetcher.fail = False
                self._run(root, registry, schedule, "2026-03-29T14:00:00")
                StubFetcher.links = ["/docs/known.pdf", "/docs/new-report.pdf"]
                summary, code = self._run(root, registry, schedule, "2026-03-30T14:00:00")

            self.assertEqual(code, EXIT_FINDINGS)
            self.assertIn("https://www.dcsa.mil/docs/new-report.pdf", summary["findings"]["new_urls"])

    def test_a_probed_source_whose_files_cannot_be_verified_still_fails(self) -> None:
        class NoFingerprintFetcher(StubFetcher):
            def head(self, url: str) -> dict[str, str]:
                return {"content_type": "application/pdf", "etag": "", "last_modified": "", "content_length": "", "final_url": url}

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry, schedule = self._fixture(root)
            with mock.patch("library_custodian.discovery.Fetcher", NoFingerprintFetcher):
                NoFingerprintFetcher.links = ["/docs/known.pdf"]
                NoFingerprintFetcher.fail = False
                self._run(root, registry, schedule, "2026-03-29T14:00:00")
                summary, code = self._run(root, registry, schedule, "2026-03-30T14:00:00")

            self.assertEqual(code, EXIT_SOURCE_ERROR)
            self.assertEqual(summary["sources_errored"], ["dcsa-test"])
            self.assertEqual(summary["sources_not_probed"], [])

    def test_an_excluded_document_does_not_fail_its_source_after_the_baseline(self) -> None:
        # DCSA's footer links an excluded strategy PDF on every page, and a dead
        # link may be excluded too: neither is probed, so neither can be verified.
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            registry, schedule = self._fixture(root)
            exclusions = root / "exclusions.json"
            exclusions.write_text(json.dumps({"exclusions": [
                {"url": "https://www.dcsa.mil/docs/excluded.pdf", "reason": "test", "decided_by": "test"}
            ]}), encoding="utf-8")

            def run(when: str) -> tuple[dict, int]:
                return run_scheduled_job(
                    job_id="watch", schedule_path=schedule, library_root=None, registry_path=registry,
                    state_dir=root / "state", quarantine_dir=root / "quarantine", exclusions_path=exclusions,
                    now=datetime.fromisoformat(when).replace(tzinfo=timezone.utc),
                )

            with mock.patch("library_custodian.discovery.Fetcher", StubFetcher):
                StubFetcher.links = ["/docs/known.pdf", "/docs/excluded.pdf"]
                StubFetcher.fail = False
                run("2026-03-29T14:00:00")
                summary, code = run("2026-03-30T14:00:00")

            self.assertEqual(code, EXIT_NO_FINDINGS)
            self.assertEqual(summary["sources_errored"], [])


class SourceHealthTests(unittest.TestCase):
    """Which sources fail a scan (owner, 2026-12-07: fix the errors that stop the pipeline)."""

    def _source(self, **fields) -> dict:
        return {"source_id": "opm-chcoc-memos", "status": "ok", "pages_scanned": 1, "documents_seen": 0,
                "out_of_scope": 0, "unverified_documents": [], "verification_errors": [], **fields}

    def test_a_page_listing_only_out_of_scope_documents_is_complete(self) -> None:
        # OPM's CHCO Council page, 2026-12-07: ten memos, none on a watched subject
        errored, _ = source_health([self._source(out_of_scope=10)])
        self.assertEqual(errored, [])

    def test_a_page_listing_nothing_at_all_still_fails(self) -> None:
        errored, _ = source_health([self._source()])
        self.assertEqual(errored, ["opm-chcoc-memos"])

    def test_no_page_read_still_fails(self) -> None:
        errored, _ = source_health([self._source(pages_scanned=0, out_of_scope=10)])
        self.assertEqual(errored, ["opm-chcoc-memos"])

    def test_a_probe_error_still_fails(self) -> None:
        errored, _ = source_health([self._source(documents_seen=3, verification_errors=[{"url": "u", "error": "404"}])])
        self.assertEqual(errored, ["opm-chcoc-memos"])


class DoctorJobTests(unittest.TestCase):
    def _schedule(self, root: Path) -> Path:
        path = root / "schedule.json"
        path.write_text(
            json.dumps(
                {
                    "utc_offset_hours": -5,
                    "jobs": [{"id": "integrity", "action": "doctor", "local_times": ["09:30"], "days_of_month": "1"}],
                }
            ),
            encoding="utf-8",
        )
        return path

    def test_a_broken_library_is_reported_with_its_own_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            library = root / "library"
            library.mkdir()  # no entry point: the audit must fail
            summary, code = run_scheduled_job(
                job_id="integrity",
                schedule_path=self._schedule(root),
                library_root=library,
                registry_path=root / "unused.json",
                state_dir=root / "state",
                quarantine_dir=root / "q",
            )
            self.assertEqual(code, EXIT_LIBRARY_PROBLEM)
            self.assertFalse(summary["library_ready"])
            self.assertIn("PROBLEMS FOUND", Path(summary["report_path"]).read_text(encoding="utf-8"))

    def test_a_doctor_job_without_a_library_is_not_a_clean_result(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            summary, code = run_scheduled_job(
                job_id="integrity",
                schedule_path=self._schedule(root),
                library_root=None,
                registry_path=root / "unused.json",
                state_dir=root / "state",
                quarantine_dir=root / "q",
            )
            self.assertEqual(code, EXIT_SOURCE_ERROR)
            text = Path(summary["report_path"]).read_text(encoding="utf-8")
            self.assertIn("COULD NOT RUN", text)
            self.assertIn("not a clean bill of health", text)


class QuarantinePruneBeforeScanTests(unittest.TestCase):
    """A downloading run clears what the library already holds before it adds its own."""

    REPORT = {"run_id": "r1", "manifest_checked": True, "counts": {},
              "sources": [{"source_id": "dcsa-test", "status": "ok", "pages_scanned": 1, "documents_seen": 1}]}

    def _run(self, root: Path, download: bool, library: Path | None):
        schedule = root / "schedule.json"
        schedule.write_text(json.dumps({"timezone": "America/New_York", "utc_offset_hours": -5, "jobs": [
            {"id": "watch", "description": "", "local_times": ["09:00"], "days_of_month": "1-31",
             "sources": ["dcsa-test"], "once_per_period": "month", "expect": None}]}), encoding="utf-8")
        registry = root / "registry.json"
        registry.write_text("{}", encoding="utf-8")
        with mock.patch("library_custodian.runner.discover", return_value=self.REPORT), \
                mock.patch("library_custodian.runner.quarantine_retention.before_scan",
                           return_value={"removed_files": 3}) as prune:
            summary, _ = run_scheduled_job(job_id="watch", schedule_path=schedule, library_root=library,
                                           registry_path=registry, state_dir=root / "state",
                                           quarantine_dir=root / "quarantine", download=download,
                                           skip_if_satisfied=False)
        return summary, prune

    def test_a_downloading_run_prunes_first_and_reports_it(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            summary, prune = self._run(root, True, root / "library")
            prune.assert_called_once_with(root / "quarantine", root / "library")
            self.assertEqual(summary["quarantine_prune"], {"removed_files": 3})

    def test_a_read_only_scan_or_one_without_the_library_prunes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for download, library in ((False, root / "library"), (True, None)):
                summary, prune = self._run(root, download, library)
                prune.assert_not_called()
                self.assertNotIn("quarantine_prune", summary)


class MissingTimeZoneDataTests(unittest.TestCase):
    def test_missing_tzdata_is_named_instead_of_a_traceback(self) -> None:
        import contextlib
        import io
        from zoneinfo import ZoneInfoNotFoundError

        from library_custodian import cli

        stderr = io.StringIO()
        error = ZoneInfoNotFoundError("No time zone found with key America/New_York")
        with mock.patch.object(cli, "run_scheduled_job", side_effect=error), contextlib.redirect_stderr(stderr):
            code = cli.main(["scheduled-scan", "--job", "monthly-scan"])
        self.assertEqual(code, EXIT_SOURCE_ERROR)
        self.assertIn("tzdata", stderr.getvalue())
        self.assertIn("pip install", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
