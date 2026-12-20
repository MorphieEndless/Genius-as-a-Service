# 安全与隐私

- 在放入 Secret 前审查仓库及依赖，特别是 `.github/workflows/` 和 `collect.py`。同步上游更新时也要检查。能修改工作流的人能使用仓库的 Secrets。若公开 CI 不符合你的工作区要求，使用独立只读额度接口。
- Codex 令牌能够代表你执行 Codex 任务。优先使用有明确期限、权限范围只含 Codex 的专用令牌。不要使用个人日常登录缓存。若发生泄露，先到签发方撤销，再更新 Secret，检查相关运行记录并处理泄露的日志。
- 徽章工作流仅使用默认分支上的定时与手动触发。采集任务只有仓库读取权限，只有查询步骤获得数据源凭据。发布任务使用独立运行器，获得仓库内容写入权限，只接收整数百分比或 unknown。对外部 PR 的离线测试不引用业务 Secrets。请勿将采集或发布改为 pull_request_target 触发。
- 自建接口只接受 HTTPS，不跟随重定向。QUOTA_TOKEN 应当只允许查询额度。无需把 Codex 令牌交给第三方接口。
- 公开产物包括当前百分比、状态、仓库名、复活截止时间、提交历史和工作流运行时间。可据此推测工作时段。若不希望公开这些信息，请勿开启。
- 发现安全问题请通过仓库的私密安全报告渠道联系维护者。请勿在公开 Issue 或 PR 中发送密钥。

[GitHub Actions 安全实践](https://docs.github.com/en/actions/reference/security/secure-use) · [Codex 访问令牌](https://learn.chatgpt.com/docs/enterprise/access-tokens)
