"""The kill switch: what it stops, that it lasts, and who may release it."""

import contextlib
import io
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

from gems import kill_switch
from gems.kill_switch import SELL_EVERYTHING, STOP_BUYING, KillSwitch

from tests.test_execution import Base, D
from tests.test_risk_engine import NOW, idea


def quietly(arguments, switch, typed="", terminal=True):
    with mock.patch("sys.stdin.isatty", return_value=terminal), \
            mock.patch("builtins.input", return_value=typed), \
            contextlib.redirect_stdout(io.StringIO()):
        return kill_switch.main(arguments, switch)


class Switch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "kill_switch.txt"
        self.switch = KillSwitch(self.path)

    def test_stays_on_after_a_restart(self):
        self.assertIsNone(self.switch.state())
        self.switch.engage()
        self.assertEqual(KillSwitch(self.path).state(), STOP_BUYING)

    def test_sell_everything_is_never_weakened(self):
        self.switch.engage(sell_everything=True)
        self.switch.engage()
        self.assertEqual(KillSwitch(self.path).state(), SELL_EVERYTHING)

    def test_a_damaged_file_counts_as_on(self):
        for content in (b"", b"off", b"\xff\xfe\x00"):
            with self.subTest(content):
                self.path.write_bytes(content)
                self.assertEqual(self.switch.state(), STOP_BUYING)

    def test_only_the_exact_word_releases(self):
        self.switch.engage()
        for typed in ("", "release", "yes", "RELEASE "):
            self.assertFalse(self.switch.release(typed))
        self.assertEqual(self.switch.state(), STOP_BUYING)
        self.assertTrue(self.switch.release("RELEASE"))
        self.assertIsNone(self.switch.state())

    def full_disk(self):
        return mock.patch.object(Path, "write_text", side_effect=OSError("disk full"))

    def test_it_still_counts_as_on_in_this_program_when_its_file_cannot_be_written(self):
        with self.full_disk():
            with self.assertRaises(OSError):
                self.switch.engage()
            self.assertEqual(self.switch.state(), STOP_BUYING)
            with self.assertRaises(OSError):
                self.switch.engage(sell_everything=True)
            self.assertEqual(self.switch.state(), SELL_EVERYTHING)
            self.assertEqual(self.switch.state(), SELL_EVERYTHING)  # and it does not wear off
        self.assertTrue(self.switch.release("RELEASE"))
        self.assertIsNone(self.switch.state())

    def test_sell_everything_wins_when_it_cannot_be_written_over_an_older_stop_buying(self):
        self.switch.engage()  # the file says "stop buying"
        with self.full_disk():
            with self.assertRaises(OSError):
                self.switch.engage(sell_everything=True)
        self.assertEqual(self.switch.state(), SELL_EVERYTHING)  # not the older answer in the file
        self.assertEqual(KillSwitch(self.path).state(), STOP_BUYING)  # a restart only has the file

    def test_a_failed_stop_buying_write_does_not_turn_into_sell_everything(self):
        self.switch.engage()  # the file says "stop buying"
        with self.full_disk():
            with self.assertRaises(OSError):
                self.switch.engage()
        self.assertEqual(self.switch.state(), STOP_BUYING)

    def test_a_failed_write_never_makes_the_state_weaker_than_the_file(self):
        self.switch.engage(sell_everything=True)  # the file says "sell everything"
        with self.full_disk():
            with self.assertRaises(OSError):
                self.switch.engage()  # a weaker request that cannot be written
        self.assertEqual(self.switch.state(), SELL_EVERYTHING)

    def test_a_later_write_that_works_replaces_the_in_memory_state(self):
        with self.full_disk():
            with self.assertRaises(OSError):
                self.switch.engage(sell_everything=True)
        self.switch.engage()  # the disk is back; "sell everything" is never weakened
        self.assertEqual(self.switch.state(), SELL_EVERYTHING)
        self.assertEqual(KillSwitch(self.path).state(), SELL_EVERYTHING)

    def test_once_the_file_is_written_the_owner_can_release_it_from_another_terminal(self):
        with self.full_disk():
            with self.assertRaises(OSError):
                self.switch.engage()
        self.switch.engage()  # the disk is back
        self.assertTrue(KillSwitch(self.path).release("RELEASE"))  # the owner, elsewhere
        self.assertIsNone(self.switch.state())  # not stuck on from the failed write

    def test_a_file_that_cannot_be_read_counts_as_on_and_never_as_less_than_it_was(self):
        with mock.patch.object(Path, "read_text", side_effect=PermissionError("no")):
            self.assertEqual(self.switch.state(), STOP_BUYING)
            with self.full_disk():
                with self.assertRaises(OSError):
                    self.switch.engage(sell_everything=True)
            self.assertEqual(self.switch.state(), SELL_EVERYTHING)

    def test_command_refuses_to_release_without_a_terminal(self):
        self.switch.engage()
        self.assertEqual(quietly(["release"], self.switch, "RELEASE", terminal=False), 1)
        self.assertEqual(self.switch.state(), STOP_BUYING)

    def test_commands(self):
        self.assertEqual(quietly(["on"], self.switch), 0)
        self.assertEqual(self.switch.state(), STOP_BUYING)
        self.assertEqual(quietly(["release"], self.switch, "no"), 1)
        self.assertEqual(quietly(["release"], self.switch, "RELEASE"), 0)
        self.assertIsNone(self.switch.state())
        self.assertEqual(quietly(["sell-all"], self.switch), 0)
        self.assertEqual(self.switch.state(), SELL_EVERYTHING)
        self.assertEqual(quietly(["off"], self.switch), 2)


class Trading(Base):
    def test_no_new_buying(self):
        self.run_.switch.engage()
        self.assertFalse(self.submit().approved)
        self.assertEqual(self.broker.orders, {})

    def test_unfilled_buy_is_cancelled(self):
        self.submit()
        self.run_.switch.engage()
        self.price("100.00")  # cancelled before this price can fill it
        self.assertEqual(self.buys()[0].status, "cancelled")
        self.assertEqual(self.held(), 0)

    def test_stop_buying_keeps_the_stop_on_shares_already_held(self):
        self.submit()
        self.price("100.00")
        self.run_.switch.engage()
        self.run_.sync(NOW + timedelta(seconds=2))
        self.assertEqual((self.held(), self.stopped_shares()), (166, 166))

    def test_sell_everything_sells(self):
        self.submit()
        self.price("100.00")
        self.run_.switch.engage(sell_everything=True)
        self.price("101.00", 2)
        self.price("101.00", 3)
        self.assertSold("stop everything", "100166.00")

    def test_a_drop_noticed_while_disconnected_turns_it_on(self):
        self.run_.peak_equity = D(200000)  # made up: far above what is left
        self.broker.connected = False
        self.assertTrue(self.submit().stop_everything)
        self.assertEqual(self.run_.switch.state(), SELL_EVERYTHING)

    def test_8_pct_drop_turns_it_on_until_released(self):
        self.submit()
        self.price("100.00")
        self.price("50.00", 2)
        self.assertEqual(self.run_.switch.state(), SELL_EVERYTHING)
        later = idea(idea_id="MADE-UP-0002", symbol="OTHER",
                     created_at="2027-01-04T10:01:00+05:30")
        self.assertFalse(self.submit(later, now=NOW + timedelta(seconds=3)).approved)


if __name__ == "__main__":
    unittest.main()
