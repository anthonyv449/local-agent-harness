"""Spec 004 compatibility CLI. Only these trusted tasks receive hidden graders."""
from coding_grader import books_store, resume_store
from coding_tasks import TASKS

from agent_harness import coding

GRADERS = {"books-store-test": books_store, "resume-store-test": resume_store}


def parse_args(argv=None):
    return coding.parse_args(argv, tasks=TASKS)


def main(argv=None) -> int:
    args = parse_args(argv)
    task = TASKS[args.task]
    return coding.execute(args, task, GRADERS[task.id])


if __name__ == "__main__":
    raise SystemExit(main())
