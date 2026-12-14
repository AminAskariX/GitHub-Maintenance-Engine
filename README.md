# GitHub Maintenance Engine

An isolated, dependency-free repository health toolkit for GitHub Actions and local use.

## Quick start

Requires Python 3.10+.

```sh
python3 scripts/audit.py .
python3 scripts/audit.py . --format json
python3 -m unittest discover -s tests -v
```

The audit detects malformed or non-standard JSON (including duplicate keys), invalid Python syntax, unresolved conflict markers, and broken relative Markdown links. It skips symbolic links, generated/vendor directories and binary files. It does not modify files.

The JSON output is a versioned machine-readable report with `status`, `finding_count`, and `findings`. Both output modes exit with 0 for a clean audit or 1 for findings. This can be integrated into other CI systems without parsing human-readable output.

## Automation

- CI on pushes and pull requests; daily audit and manual dispatch.
- Scheduled/manual failures open one deduplicated maintenance issue with the failing run link. Successful runs produce a job summary, not commits or comments.
- Dependabot checks GitHub Actions dependencies weekly and proposes genuine updates. Review PRs and CI before merging.
- All operations are confined to this repository. No personal access token or external repository credentials are required.
- To pause, disable the Repository health workflow under Actions. Disable Dependabot separately if needed.

Automated work is attributed to automation. No empty commits, synthetic conversations, or contribution-count targets are generated.

## Public portfolio analytics

The daily collector creates an actual historical snapshot of public repository metadata for AminAskariX: stars, forks, primary languages, repository type, archived status, last push and combined open issue/PR count. It excludes this collector and private repositories, and never modifies any other repository. It does not retrieve individual contributors, releases or separate PR counts.

- One UTC-dated snapshot per day, in `reports/YYYY/MM/DD.json`, with a responsive dashboard and latest JSON in `docs/`.
- The collector runs at 03:35 UTC daily and can be dispatched manually. Failed API reads do not create a snapshot. Repeated runs on the same UTC day do not create duplicate commits.
- To publish the dashboard, choose GitHub Actions under repository Settings → Pages, then set the Actions repository variable `PUBLISH_DASHBOARD` to `true`. Run Public portfolio analytics manually. Without this optional setting, the report and HTML still archive normally.
- The built-in repository token is used; generated commits are transparently attributed to github-actions[bot], not a personal identity. Personal contribution graph credit is not guaranteed by this automation.
- To stop collection, disable the Public portfolio analytics workflow.

## Ownership

Design and development: [M. Amin Askari](https://AminAskariX.ir) | [GitHub](https://github.com/AminAskariX)

**PERSIAN ROOTS. DIGITAL FUTURE.**

<div dir="rtl">ریشه‌های ایرانی، آینده دیجیتال.</div>
