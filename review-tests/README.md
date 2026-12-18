# Storygames browser QA — review 3 only

This branch combines the five draft quest pages for integration testing; it is not a merge candidate. No live site deployment or publication is configured. The workflow uses GitHub's hosted Chromium runner, does not sign in as a student, blocks external requests, and stores test screenshots and JSON results as temporary workflow artifacts. Direct scene setup is used to reach all 20 quest scenes, after which real browser input drives interaction. Browser, screen reader, and physical device checks remain outstanding until successful test evidence is available. The five individual draft PRs remain the source of review changes.

To review the test summary, open Actions → Review 3 browser QA (no deployment) and select the run for this branch. A failed check is not a release approval.
