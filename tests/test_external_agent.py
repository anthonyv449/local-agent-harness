from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import coding_tasks
import external_agent


class ExternalAgentTests(TestCase):
    def test_prompt_gives_the_same_facts_as_the_harness(self):
        for task in coding_tasks.TASKS.values():
            prompt = external_agent.prompt_for(task)
            self.assertTrue(prompt.startswith(task.text))
            self.assertIn("You may change only: " + ", ".join(task.writable), prompt)
            self.assertIn("npx jest " + " ".join(task.test_paths), prompt)
            for path in task.readable:
                self.assertIn(path, prompt)
            self.assertNotIn("coding_grader", prompt)

    def test_every_task_has_a_grader(self):
        self.assertEqual(set(external_agent.GRADERS), set(coding_tasks.TASKS))

    def test_grade_refuses_a_folder_that_was_not_exported(self):
        with TemporaryDirectory() as folder:
            copy = Path(folder) / "copy"
            copy.mkdir()
            with self.assertRaises(SystemExit):
                external_agent.main(["grade", "--website", folder, "--copy", str(copy), "--agent", "x",
                                     "--model", "y", "--work-root", str(Path(folder) / "work")])
