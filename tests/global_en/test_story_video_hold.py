"""Video cutscenes are skipped by holding the screen after a few unrecognised frames."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tasks.dungeon.episode_push import Episode


class VideoHoldTests(unittest.TestCase):
    def make(self):
        task = Episode.__new__(Episode)
        held = []
        task.device = SimpleNamespace(long_click=lambda button, duration: held.append((button.name, duration)))
        return task, held

    def test_waits_then_holds_then_throttles(self):
        task, held = self.make()
        with patch('tasks.dungeon.episode_push.time.time') as clock:
            clock.return_value = 100.0
            self.assertFalse(task._hold_to_skip_video())    # first unknown frame only starts the timer
            clock.return_value = 102.0
            self.assertFalse(task._hold_to_skip_video())    # still within the grace period
            clock.return_value = 103.5
            self.assertTrue(task._hold_to_skip_video())     # held
            clock.return_value = 105.0
            self.assertFalse(task._hold_to_skip_video())    # a hold is already under way
            clock.return_value = 112.0
            self.assertTrue(task._hold_to_skip_video())     # retried for the next video part
        self.assertEqual(len(held), 2)
        self.assertEqual(held[0][0], 'STORY_VIDEO_HOLD')
        self.assertGreaterEqual(min(held[0][1]), 4)


if __name__ == '__main__':
    unittest.main()
