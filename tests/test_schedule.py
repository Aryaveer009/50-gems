"""The weekday-morning start. Nothing is installed: folders and commands are stand-ins."""

import contextlib
import io
import plistlib
import tempfile
import unittest
from datetime import date, timedelta, timezone
from pathlib import Path

from gems import schedule
from gems.bars import INDIA
from gems.one_collector import only_one

MONDAY = date(2027, 1, 4)


class Plan(unittest.TestCase):
    def test_in_india_it_starts_at_nine_on_weekdays(self):
        times = schedule.start_times(MONDAY, INDIA)
        self.assertEqual(times, [{"Weekday": day, "Hour": 9, "Minute": 0} for day in (1, 2, 3, 4, 5)])
        for offset in range(1, 7):  # switched on midweek or at a weekend: still Monday to Friday
            self.assertEqual(schedule.start_times(MONDAY + timedelta(days=offset), INDIA), times)

    def test_elsewhere_it_is_still_nine_in_india(self):
        london = timezone(timedelta(0))
        self.assertEqual(schedule.start_times(MONDAY, london)[0], {"Weekday": 1, "Hour": 3, "Minute": 30})
        far_west = timezone(timedelta(hours=-8))  # India's Monday morning is Sunday evening here
        times = schedule.start_times(MONDAY, far_west)
        self.assertEqual((times[0], times[-1]), ({"Weekday": 0, "Hour": 19, "Minute": 30},
                                                 {"Weekday": 4, "Hour": 19, "Minute": 30}))

    def test_the_job_runs_the_day_runner_from_the_project(self):
        project = Path("/a b/project")  # written each computer's own way, so tests pass on Windows
        job = plistlib.loads(schedule.job(project, MONDAY, INDIA))
        self.assertEqual(job["Label"], "in.gems.collect")
        self.assertEqual(job["ProgramArguments"], [str(project / ".venv" / "bin" / "python"),
                                                   str(project / "src" / "gems" / "collect_day.py")])
        self.assertEqual(job["WorkingDirectory"], str(project))
        self.assertEqual(job["StandardOutPath"], str(project / "data" / "scheduled.log"))
        self.assertNotIn("RunAtLoad", job)  # turning it on does not start a run by itself
        self.assertEqual(len(job["StartCalendarInterval"]), 5)


class Commands(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root = Path(folder.name)
        self.project, self.agents = root / "project", root / "LaunchAgents"
        (self.project / ".venv" / "bin").mkdir(parents=True)
        (self.project / ".venv" / "bin" / "python").write_text("")
        self.ran, self.fail = [], False

    def run_command(self, *words, platform="darwin"):
        def run(command):
            self.ran.append(command)
            return 1 if self.fail and "bootstrap" in command else 0

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = schedule.main(list(words), self.project, self.agents, run=run, platform=platform,
                                 today=MONDAY, zone=INDIA, user=501, sleep=lambda seconds: None)
        return code, out.getvalue()

    def plist(self):
        return self.agents / "in.gems.collect.plist"

    def test_nothing_happens_without_a_word(self):
        code, text = self.run_command()
        self.assertEqual((code, self.ran), (2, []))
        self.assertFalse(self.agents.exists())
        self.assertIn("on", text)

    def test_on_writes_the_job_and_loads_it(self):
        code, text = self.run_command("on")
        self.assertEqual(code, 0)
        self.assertTrue(self.plist().exists())
        self.assertEqual(self.ran[-1], ["launchctl", "bootstrap", "gui/501", str(self.plist())])
        self.assertIn("09:00", text)
        self.assertIn("lid open", text)

    def test_off_unloads_and_removes_it(self):
        self.run_command("on")
        self.ran.clear()
        code, _ = self.run_command("off")
        self.assertEqual((code, self.ran), (0, [["launchctl", "bootout", "gui/501/in.gems.collect"]]))
        self.assertFalse(self.plist().exists())
        self.assertEqual(self.run_command("off")[0], 0)  # off twice is fine

    def test_if_the_mac_refuses_nothing_is_left_behind(self):
        self.fail = True
        code, text = self.run_command("on")
        self.assertEqual(code, 1)
        self.assertFalse(self.plist().exists())
        self.assertIn("could not", text)

    def test_a_second_on_that_fails_keeps_the_older_start(self):
        self.run_command("on")
        older = self.plist().read_bytes()
        answers = [5, 5, 5, 0]  # the new one is refused three times, then the older one loads

        def run(command):
            return answers.pop(0) if "bootstrap" in command else 0

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = schedule.main(["on"], self.project, self.agents, run=run, platform="darwin",
                                 today=MONDAY, zone=INDIA, user=501, sleep=lambda seconds: None)
        self.assertEqual((code, self.plist().read_bytes(), answers), (1, older, []))
        self.assertIn("still on", out.getvalue())

    def test_if_neither_loads_it_says_it_is_off(self):
        self.run_command("on")
        self.fail = True
        code, text = self.run_command("on")
        self.assertEqual((code, self.plist().exists()), (1, False))
        self.assertIn("is off", text)

    def test_a_running_collection_is_not_stopped_unless_forced(self):
        self.run_command("on")
        (self.project / "data").mkdir(exist_ok=True)
        with only_one(self.project / "data"):
            self.ran.clear()
            for word in ("off", "on"):
                code, text = self.run_command(word)
                self.assertEqual((code, self.ran, self.plist().exists()), (1, [], True))
                self.assertIn(f"{word} force", text)
            self.assertEqual(self.run_command("off", "force")[0], 0)
        self.assertFalse(self.plist().exists())

    def test_status_says_whether_it_is_on(self):
        self.assertIn("is off", self.run_command("status")[1])
        self.run_command("on")
        self.assertIn("is on", self.run_command("status")[1])

    def test_it_only_acts_on_a_mac(self):
        code, text = self.run_command("on", platform="win32")
        self.assertEqual((code, self.ran, self.plist().exists()), (1, [], False))
        self.assertIn("Mac", text)

    def test_it_needs_the_project_set_up(self):
        (self.project / ".venv" / "bin" / "python").unlink()
        code, text = self.run_command("on")
        self.assertEqual((code, self.ran), (1, []))
        self.assertIn(".venv", text)


if __name__ == "__main__":
    unittest.main()
