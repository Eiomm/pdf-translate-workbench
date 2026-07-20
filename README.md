# PDF Translate Workbench

一个仅在本机运行的 macOS PDF 翻译工作台。它调用已安装的 `pdf2zh`，并使用 SiliconFlow 作为翻译服务。

## 使用方法

1. 双击 `launch.command`；浏览器会打开 `http://127.0.0.1:8765`。
2. 点击“设置 API Key”，粘贴 SiliconFlow API Key。密钥只保存到 macOS 钥匙串，界面、历史数据库和命令行都不会保留它。
3. 在“翻译”页选择 PDF，按需选择语言和高级设置，然后开始翻译。
4. 模型下拉框会自动读取 SiliconFlow 当前可用模型；读取失败时会保留默认模型。
5. 在“历史记录”页查看页级进度、重试失败任务、打开结果目录，或删除历史记录。

翻译文件默认位于 `~/Documents/PDF Translations`。上传的源文件与任务元数据保存在 `~/Library/Application Support/PDF Translate`。

## 前置条件

- macOS
- 已安装并可执行 `pdf2zh`（本机默认会自动发现它）
- SiliconFlow API Key

首次开发/更新依赖时，在本目录运行：

```zsh
uv sync --extra dev
```

要移除已保存的 API Key，请在设置对话框中点击“移除密钥”。本地服务始终只绑定 `127.0.0.1`，不会对局域网公开。
