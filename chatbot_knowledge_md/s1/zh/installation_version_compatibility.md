# 版本兼容性检查

**SDK 版本**：安装在开发电脑或机器人上的 Galbot SDK 软件包版本。

**机器人 GBS 版本**：运行在 Galbot 机器人硬件上的系统固件版本。这两个版本必须兼容才能确保正常运行。

### 快速使用

运行兼容性检查工具验证 SDK 版本与机器人 GBS 版本是否匹配：

```bash
galbot_sdk check-version
```

该工具会自动检测两个版本并指示是否兼容。如果发现不匹配，会提供升级或降级建议。

更多选项请运行 `galbot_sdk check-version --help`。
