# GitHub Maintenance Engine

An isolated, dependency-free repository health toolkit for GitHub Actions and local use.

## Quick start

Requires Python 3.10+.

```sh
python3 scripts/audit.py .
python3 -m unittest discover -s tests -v
```

The audit detects malformed JSON, unresolved conflict markers, and broken relative Markdown links. It skips symbolic links, generated/vendor directories and binary files. It does not modify files.

## Automation

- CI on pushes and pull requests; daily audit and manual dispatch.
- Scheduled/manual failures open one deduplicated maintenance issue with the failing run link. Successful runs produce a job summary, not commits or comments.
- Dependabot checks GitHub Actions dependencies weekly and proposes genuine updates. Review PRs and CI before merging.
- All operations are confined to this repository. No personal access token or external repository credentials are required.
- To pause, disable the Repository health workflow under Actions. Disable Dependabot separately if needed.

Automated work is attributed to automation. No empty commits, synthetic conversations, or contribution-count targets are generated.

## Ownership

Design and development: [M. Amin Askari](https://AminAskariX.ir) | [GitHub](https://github.com/AminAskariX)

**PERSIAN ROOTS. DIGITAL FUTURE.**

<div dir="rtl">ریشه‌های ایرانی، آینده دیجیتال.</div>
