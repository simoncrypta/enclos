"""Run with python3 tests/cli.py ./enclos as a non-root user on Linux."""

from pathlib import Path
import sys

sys.dont_write_bytecode = True

import copy_cases
import publication
from helpers import checkout


tests = (
    copy_cases.copies_only_main_ignored_files,
    copy_cases.skips_excluded_folders_and_worktrees,
    copy_cases.preserves_existing_paths_and_does_not_follow_links,
    copy_cases.refuses_wrong_directory_or_extra_arguments,
    copy_cases.skips_files_that_disappear_after_listing,
    copy_cases.forwards_git_warnings_on_success,
    copy_cases.reports_git_failure,
    copy_cases.reports_unreadable_file_without_leaving_a_partial_copy,
    publication.interrupted_copy_leaves_a_private_orphan_and_reruns_safely,
    publication.competing_copies_publish_only_a_complete_tree,
    publication.merges_when_a_destination_appears_during_copy,
    publication.failed_publish_cleans_read_only_subtrees,
    publication.merges_after_staging_an_execute_only_subdirectory,
    copy_cases.copies_a_read_only_directory,
)


def run(binary, cases):
    binary = Path(binary).resolve()
    for test in cases:
        with checkout() as (src, dst):
            test(binary, src, dst)
            print("ok", test.__name__)


if __name__ == "__main__":
    run(sys.argv[1], tests)
