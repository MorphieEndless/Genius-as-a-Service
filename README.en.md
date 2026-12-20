# Genius-as-a-Service

**How much genius do I have left?** Put your remaining Codex quota in a GitHub README.

[中文](README.md) · [MIT](LICENSE)

![Online](examples/online.svg) ![Low](examples/low.svg) ![Critical](examples/crash.svg)<br>
![Out](examples/offline.svg) ![Back](examples/revived.svg) ![Unavailable](examples/unknown.svg)

1. Fork this repository publicly. Review the workflows and Python code, then enable Actions in your fork.
2. In **Settings → Secrets and variables → Actions**, configure one source below.
3. Select **Actions → Genius-as-a-Service → Run workflow** on the default branch. Copy the Markdown from the run summary into any README.

**Codex source.** Set `CODEX_ACCESS_TOKEN` to a dedicated expiring [Codex access token](https://chatgpt.com/admin/access-tokens). The [documented feature](https://learn.chatgpt.com/docs/enterprise/access-tokens) requires an eligible Business or Enterprise workspace and permission to create tokens. Anyone with the token can run Codex as you. Use it only if you trust the runner, the code and everyone with write access, and your workspace allows it. Never upload a login cache, cookie or refresh token. An OpenAI Platform API key will not work.

**Read-only alternative.** Set `QUOTA_URL` to your own HTTPS endpoint returning `{"remaining":73}` or the Codex rate-limit result object. Optionally set `QUOTA_TOKEN` for Bearer authentication. No redirects are followed. Use this option if you cannot entrust a Codex token to public CI. The endpoint must already exist.

The smaller remaining percentage wins. A failed query shows an unknown signal. A recovery from zero to above 20% shows the revival badge for about 15 minutes. GitHub schedules checks every five minutes, subject to delays and image caching. Public schedules may be disabled after 60 days of inactivity.

The publisher uses the built-in GitHub token to update only the dedicated `gaas-status` branch when the badge changes. Percentages, status history and timestamps are public. To stop sharing, disable the workflow, remove the secrets and revoke the token.

Run the offline suite with Python 3.11+ and Git using `python3 -m unittest discover -s tests -v`.
