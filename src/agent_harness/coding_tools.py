"""Model-facing tool schemas for spec 004 coding tasks (contracts/coding-tools.md)."""

READ_FILE = {
    "name": "read_file",
    "description": "Read numbered lines from a file the task allows you to read.",
    "parameters": {
        "type": "object",
        "properties": {"path": {"type": "string"}, "start_line": {"type": "integer", "minimum": 1},
                       "line_count": {"type": "integer", "minimum": 1, "maximum": 80}},
        "required": ["path", "start_line", "line_count"], "additionalProperties": False,
    },
}
WRITE_FILE = {
    "name": "write_file",
    "description": "Write the whole content of a file the task allows you to write. Replaces the file.",
    "parameters": {
        "type": "object",
        "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
        "required": ["path", "content"], "additionalProperties": False,
    },
}
REPLACE_TEXT = {
    "name": "replace_text",
    "description": ("Replace one exact snippet in a file you may write. old_text must appear exactly once. "
                    "Use it for small fixes instead of rewriting the whole file."),
    "parameters": {
        "type": "object",
        "properties": {"path": {"type": "string"}, "old_text": {"type": "string"},
                       "new_text": {"type": "string"}},
        "required": ["path", "old_text", "new_text"], "additionalProperties": False,
    },
}
RUN_TESTS = {
    "name": "run_tests",
    "description": "Run the task's tests and get the result. Takes no arguments.",
    "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
}
CHECK_TESTS = {
    "name": "check_tests",
    "description": ("Check how strong your tests are. Makes small changes to the code your tests call, one at a "
                    "time, and reports the changes your tests did not notice. Takes no arguments. Run it after "
                    "run_tests passes."),
    "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
}
CODING_TOOLS = [{"type": "function", "function": tool} for tool in (READ_FILE, WRITE_FILE, RUN_TESTS)]
EDIT_TOOL = {"type": "function", "function": REPLACE_TEXT}
CHECK_TOOL = {"type": "function", "function": CHECK_TESTS}
# Every coding tool, offered in this run or not. The trace names a call to one that is turned off.
CODING_TOOL_NAMES = frozenset(tool["name"] for tool in (READ_FILE, WRITE_FILE, REPLACE_TEXT, RUN_TESTS, CHECK_TESTS))
