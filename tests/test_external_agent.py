import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import coding_tasks
import external_agent
import external_agents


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

    def test_codex_prompt_runs_jest_without_workers(self):
        for task in coding_tasks.TASKS.values():
            for windows in (True, False):
                prompt = external_agent.prompt_for(task, "codex", windows=windows)
                self.assertIn("npx jest --runInBand " + " ".join(task.test_paths), prompt)
                self.assertEqual("Set-Content -Encoding utf8" in prompt, windows)

    def test_claude_code_prompt_is_the_one_its_runs_were_scored_on(self):
        for task in coding_tasks.TASKS.values():
            prompt = external_agent.prompt_for(task, "claude-code", windows=True)
            self.assertEqual(prompt, external_agent.prompt_for(task))
            self.assertNotIn("--runInBand", prompt)
            self.assertNotIn("PowerShell", prompt)

    def test_codex_setup_keeps_the_sandbox_and_omits_the_broken_patch_tool(self):
        with TemporaryDirectory() as folder, \
                patch.object(external_agents, "codex_instructions", return_value={"base_instructions": "x"}):
            home = Path(folder) / "home"
            external_agents.codex_command(None, "m", home, Path(folder) / "copy")
            model = json.loads((home / "model.json").read_text(encoding="utf-8"))["models"][0]
            config = (home / "config.toml").read_text(encoding="utf-8")
        self.assertNotIn("apply_patch_tool_type", model)
        self.assertIn('sandbox_mode = "workspace-write"', config)
        self.assertIn('sandbox = "unelevated"', config)

    def test_codex_commands_are_counted_from_its_progress_log(self):
        log = "user\ntask\n\nexec\npowershell a\n\nexec\npowershell b\ncodex\ndone\n"
        self.assertEqual(external_agent._summary("codex", "done\n", log), {"tool_runs": 2})

    def test_every_task_has_a_grader(self):
        self.assertEqual(set(external_agent.GRADERS), set(coding_tasks.TASKS))

    def test_grade_refuses_a_folder_that_was_not_exported(self):
        with TemporaryDirectory() as folder:
            copy = Path(folder) / "copy"
            copy.mkdir()
            with self.assertRaises(SystemExit):
                external_agent.main(["grade", "--website", folder, "--copy", str(copy), "--agent", "x",
                                     "--model", "y", "--work-root", str(Path(folder) / "work")])
