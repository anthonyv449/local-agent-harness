"""Coding tasks for spec 004. Grader material lives in benchmarks/coding_grader/, never here."""
from dataclasses import dataclass

WEBSITE_COMMIT = "bc8b54fc321bc1d521a2204c035fa7d72fd3ca91"


@dataclass(frozen=True)
class CodingTask:
    id: str
    commit: str
    text: str
    readable: tuple[str, ...]
    writable: tuple[str, ...]
    test_paths: tuple[str, ...]
    # Operator preparation, run once per base copy. ui-kit's entry point is its uncommitted dist/.
    prepare: tuple[tuple[str, ...], ...] = (("npm", "ci", "--no-audit", "--no-fund"),
                                            ("npm", "run", "build", "--workspace", "ui-kit"))


TASKS = {
    "books-store-test": CodingTask(
        "books-store-test", WEBSITE_COMMIT,
        "Add a Jest test file for the Books store at remotes/books/tests/useBookStore.test.js covering "
        "loadBooks: the request it sends, and what it stores for a 204 response, an error status, a "
        "successful response, and a failed request. Use Jest, and follow the pattern of the existing "
        "store test remotes/home/tests/useImageStore.test.js. Mock fetch rather than calling the network. "
        "Run the tests before answering, and answer with a short summary of what the tests check.",
        readable=(
            "remotes/books/store/useBookStore.js", "remotes/books/index.js",
            "remotes/home/tests/useImageStore.test.js", "jest.config.js", "jest.setup.js",
            "ui-kit/src/hooks/useEnv.js",
        ),
        writable=("remotes/books/tests/useBookStore.test.js",),
        test_paths=("remotes/books/tests",),
    ),
    # Held out: written after the Books runs, shaped like the Books task, and never used for tuning.
    "resume-store-test": CodingTask(
        "resume-store-test", WEBSITE_COMMIT,
        "Add a Jest test file for the Resume store at remotes/resume/tests/fetchResume.test.js covering "
        "fetchResume: the request it sends, and what it stores for a successful response, an error status, "
        "and a failed request, including the loading flag. Use Jest, and follow the pattern of the existing "
        "store test remotes/home/tests/useImageStore.test.js. Mock fetch rather than calling the network. "
        "Run the tests before answering, and answer with a short summary of what the tests check.",
        readable=(
            "remotes/resume/store/useResumeStore.js", "remotes/resume/index.js",
            "remotes/home/tests/useImageStore.test.js", "jest.config.js", "jest.setup.js",
            "ui-kit/src/hooks/useEnv.js",
        ),
        writable=("remotes/resume/tests/fetchResume.test.js",),
        test_paths=("remotes/resume/tests/fetchResume.test.js",),
    ),
}
