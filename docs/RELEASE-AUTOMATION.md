# Automatic source release policy

The reusable workflow creates Git tags and GitHub Releases for opted-in original repositories under AminAskariX. Each caller uses its own short-lived GITHUB_TOKEN; no PAT, cross-repository writes, target checkout, dependency installation or external action. Pin callers to an immutable engine commit. Forks, archived/disabled/template repositories and non-default branches are excluded by API metadata. No release notes use raw commit messages, diffs, paths or private data; notes contain category counts and links within the same repository.

Initial versions are explicitly reviewed against existing tags, README, and project maturity. Alpha/beta/RC snapshots are not stable or installable builds. Stable tags require successful checks at the exact SHA; failed or pending checks block all releases. Existing tags and releases are never changed. Only feat/fix/perf/security/breaking commits trigger version changes after baseline; docs-only or automation commits do not. Unknown messages do not trigger a release. RC candidates increment the RC counter. The source track does not alter application manifests, license rules, package registries, payment systems or deployment. Existing package release pipelines are independent; do not enable a competing publisher for the same tag.

Daily/manual calls batch changes; use dry_run=true to preview. To pause, disable the caller workflow in its repository. No personal contribution statistics are targeted. GitHub Actions availability and quotas apply. Native GitHub-generated source archives do not constitute verified build artifacts.

Author: M. Amin Askari | https://AminAskariX.ir
