# Genius-as-a-Service

**编码水平取决于当天模型智商。今天能不能发版，还得看血条。**

[English](README.en.md) · [安全说明](SECURITY.md) · [MIT](LICENSE)

![正在开发](examples/online.svg) ![残血编程](examples/low.svg) ![正在坠机](examples/crash.svg)<br>
![已陨落](examples/offline.svg) ![原地复活](examples/revived.svg) ![信号中断](examples/unknown.svg)

把 Codex 剩余额度做成 GitHub README 徽章。上面是静态样例。你的 Fork 通过 GitHub Actions 每 5 分钟尝试查询一次，把实际徽章写入自己的 `gaas-status` 分支。只在内容有变化时提交。主分支不会被机器人刷屏。

## Fork 后怎么用

1. **Fork** 到自己的 GitHub 账号，保持仓库公开。只复制默认分支即可。先检查 [工作流](.github/workflows/genius.yml) 和 [采集代码](collect.py)，再在自己的 Fork 里打开 **Actions**，按页面提示启用工作流。
2. 打开 **Settings → Secrets and variables → Actions → New repository secret**。按下表选择一种来源。不要填写两种来源，也不要把密钥写进 YAML。
3. 打开 **Actions → Genius-as-a-Service → Run workflow**，选择默认分支，运行一次。完成后打开这次运行的 **Summary**，复制 Markdown 到个人主页或任意项目的 README。此后可以关机。

| 数据来源 | 需要填写的 Repository Secrets | 适用条件 |
| --- | --- | --- |
| Codex 直接查询 | `CODEX_ACCESS_TOKEN` | 已获准创建 Codex 访问令牌，且工作区允许在此可信运行环境使用 |
| 已有的只读额度接口 | `QUOTA_URL`，有鉴权时再填 `QUOTA_TOKEN` | 有自己的 HTTPS 额度接口，或希望避免让公开工作流接触 Codex 凭据 |

不需要 GitHub PAT、Gist、Shields.io 或 GitHub Pages。GitHub 自动提供的 `GITHUB_TOKEN` 负责向当前仓库发布图片。

### 获取 Codex 令牌

[打开 ChatGPT 的 Access tokens](https://chatgpt.com/admin/access-tokens)，选择 Create，给徽章单独建一个有期限的令牌。若能选择权限范围，只选 Codex。将令牌原样填入 `CODEX_ACCESS_TOKEN`。到期后更换 Secret，重新运行一次。

[官方说明](https://learn.chatgpt.com/docs/enterprise/access-tokens)列出的支持范围为 Business 和 Enterprise，还需管理员允许。个人账号、没有此权限的成员或无法信任公开 CI 的用户可选只读接口。普通 OpenAI API Key 无法替代这个令牌。**请勿粘贴浏览器 Cookie、登录缓存 auth.json 或刷新令牌。**

> 令牌能以创建者身份使用 Codex。只在你信任工作流、仓库写入者和运行环境，并得到工作区授权时使用。公开的不只是即时百分比，提交时间和历史额度也会公开。详情见 [SECURITY.md](SECURITY.md)。

### 对接自己的只读接口

`QUOTA_URL` 必须是 HTTPS GET 地址。若配置 `QUOTA_TOKEN`，客户端会发送 `Authorization: Bearer <QUOTA_TOKEN>`。接口应只授权读取额度，直接返回以下 JSON 之一，不要重定向。

```json
{"remaining": 73}
```

```json
{"rateLimits":{"primary":{"usedPercent":12},"secondary":{"usedPercent":88}}}
```

第一种是整数剩余百分比，第二种是 Codex App Server 的查询结果对象，上例算得 12%。也支持 `rateLimitsByLimitId.codex`。响应上限 64 KiB。此模式需要已有服务，项目不会替你托管接口。在已有的可信机器上，`python3 collect.py --local` 可以用该机的 Codex CLI 登录输出第一种 JSON，便于对接。若接口缓存上次结果，请自行设置过期时间。

## 血条怎么算

直接查询使用 [Codex App Server](https://learn.chatgpt.com/docs/app-server) 的 `account/rateLimits/read`。不会发起模型对话。取 Codex 主、次窗口中剩余百分比较低的一个。如果只返回一个窗口，就用那个值。例如 5 小时余 88%、周额度余 12%，血条显示 12%。不计额外点数，也不判断封号或服务是否可用。

| 条件 | 显示 |
| --- | --- |
| 21% 到 100% | 正在开发 |
| 6% 到 20% | 残血编程 |
| 1% 到 5% | 正在坠机 |
| 0% | 已陨落 |
| 上一轮是 0%，这次超过 20% | 原地复活，约 15 分钟后恢复正常 |
| 查询失败或没有有效窗口 | 信号中断，工作流标为失败，方便排查 |

## 常见问题

- **不知道图片地址？** 替换下面的用户名和仓库名，仓库改名后也要更新。首次成功运行才会创建分支。

  ```markdown
  ![天才程序员](https://raw.githubusercontent.com/OWNER/Genius-as-a-Service/refs/heads/gaas-status/badge.svg)
  ```

- **怎么没准时更新？** UTC 每小时的 02、07、12 分等时刻触发。GitHub 高峰期可能延迟或跳过，README 图片也有缓存。公开仓库 60 天没有活动时定时任务可能被停用，请到 Actions 重新启用。[GitHub 定时任务说明](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)
- **运行成功但没有图片？** 检查 Summary。没有配置来源时会跳过发布。若已有同名分支存放其他文件，发布会拒绝覆盖。
- **推送 403？** 检查仓库或组织是否允许 Actions 对 `gaas-status` 写入，以及该分支是否被规则保护。无需给采集任务写权限。
- **一直是旧值？** 查看最近的 Actions 日志。安装 CLI、仓库写入或调度失败时，旧图会保留。不要在 Issue 里贴凭据或未经检查的完整日志。
- **想停用？** 在 Actions 里禁用 Genius-as-a-Service，删除对应 Secrets 并撤销专用令牌。按需删除徽章链接和 `gaas-status` 分支。以前公开的记录可能已被缓存或复制。

## 本地开发

Python 3.11+ 和 Git 即可离线测试。运行测试不会访问 GitHub 或 Codex。直接查询模式的 CLI 版本固定在工作流里。

```bash
python3 -m unittest discover -s tests -v
python3 publish.py --examples
```

修改配色或文案后重新生成 examples 下的样例。提交 PR 前请检查改动中没有真实凭据和个人额度记录。
