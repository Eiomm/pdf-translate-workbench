# PDF Translate Workbench

一个只在本机运行的 macOS PDF 翻译工作台。它调用本机的 `pdf2zh`（PDFMathTranslate），并使用 SiliconFlow 进行翻译。网页服务只监听 `127.0.0.1`，不会对局域网公开。

## 你将需要什么

开始前请准备：

- 一台 macOS 电脑和 Terminal（终端）
- Git（用于下载项目；macOS 通常已提供）
- [uv](https://docs.astral.sh/uv/)（管理 Python 和项目依赖）
- [SiliconFlow](https://cloud.siliconflow.cn/) 账户及 API Key

不需要预先手动安装 Python：`uv` 会根据项目要求自动选择或下载兼容的 Python（本项目要求 Python 3.11 或更新版本）。

## 从零安装

### 1. 安装 uv

如果已安装 Homebrew，在终端执行：

```zsh
brew install uv
```

如果没有 Homebrew，使用 uv 官方安装脚本：

```zsh
curl -LsSf https://astral.sh/uv/install.sh | sh
```

安装完成后关闭并重新打开终端，再确认：

```zsh
uv --version
```

终端应输出一个版本号。

### 2. 下载项目

在希望保存项目的位置执行：

```zsh
git clone https://github.com/Eiomm/pdf-translate-workbench.git
cd pdf-translate-workbench
```

如果你已经下载了项目，只需进入项目目录：

```zsh
cd /你的项目路径/pdf-translate-workbench
```

### 3. 安装工作台依赖

在项目目录执行：

```zsh
uv sync
```

该命令会创建 `.venv` 虚拟环境，并安装运行网页工作台所需的全部依赖。首次运行可能需要几分钟。

### 4. 安装 PDFMathTranslate 命令行工具

本工作台依赖 `pdf2zh`，请执行：

```zsh
uv tool install pdf2zh
```

安装后验证：

```zsh
pdf2zh --version
```

预期会看到类似 `pdf2zh v1.9.11` 的输出。

如果出现 `command not found: pdf2zh`，让 uv 把工具目录加入 shell 配置，然后重新打开终端：

```zsh
uv tool update-shell
```

### 5. 创建 SiliconFlow API Key

1. 打开 [SiliconFlow 控制台](https://cloud.siliconflow.cn/)，登录或注册账户。
2. 在控制台创建一个新的 API Key。
3. 复制该 Key；请把它当作密码保管，不要提交到 Git 仓库或发送到公开聊天中。

工作台首次保存时会将 Key 写入 macOS 钥匙串。它不会保存到项目文件、SQLite 历史记录、浏览器页面或 `pdf2zh` 命令行参数中。

## 启动与首次翻译

### 推荐：双击启动

在 Finder 中打开项目文件夹，双击 `launch.command`。首次双击若被 macOS 拦截，请右键点击该文件，选择“打开”。

### 终端启动

也可以在项目目录执行：

```zsh
./launch.command
```

浏览器会自动打开本地工作台（通常是 <http://127.0.0.1:8765>）。如果 8765 已被其他程序占用，启动器会自动选择可用端口；重复双击 `launch.command` 只会打开已经运行的工作台，不会再启动一个重复服务。

首次进入网页后：

1. 在侧栏打开“API 配置”，点击“新建配置”。
2. 为配置命名（例如“个人 SiliconFlow”），粘贴 SiliconFlow API Key 后保存。
3. 点击“测试连接”；成功后可将该配置设为当前配置。可以创建多个配置并随时切换。
4. 返回“翻译工作台”，选择或拖入一个 PDF 文件。
5. 选择源语言与目标语言；默认是“自动检测 → 简体中文”。
6. 点击“高级设置”标签：模型字段既可直接输入任意模型 ID，也可点击“刷新模型”加载当前配置可用的候选模型；还可设置页码范围和并发数。
7. 点击“开始翻译”。
8. 在“历史记录”或首页“进行中的任务”中查看状态和进度。任务会显示明确的百分比；解析 PDF 时从 `1%` 开始，能够从 `pdf2zh` 日志识别页码后自动更新。完成后可打开结果目录。

运行期间请保留启动器的终端窗口。关闭该终端窗口或按 `Control + C` 会自动停止工作台、结束翻译子进程并释放端口。

## 文件保存位置

| 内容 | 默认位置 |
| --- | --- |
| 翻译后的 PDF | `~/Documents/PDF Translations` |
| 已上传的源 PDF、任务历史数据库 | `~/Library/Application Support/PDF Translate` |
| SiliconFlow API Key | macOS 钥匙串（每个命名 API 配置使用独立 Keychain 条目） |

历史记录中“删除”只删除任务元数据，不会删除已经生成的翻译 PDF。

## 更新项目

如果是通过 Git 克隆的项目，在项目目录执行：

```zsh
git pull
uv sync
```

更新 `pdf2zh`：

```zsh
uv tool upgrade pdf2zh
```

## 常见问题

### `pdf2zh` 找不到

依次执行：

```zsh
uv tool install pdf2zh
uv tool update-shell
pdf2zh --version
```

然后重新打开终端再启动工作台。

### 浏览器没有打开或端口被占用

重新双击 `launch.command` 即可：如果工作台已经运行，启动器会直接打开现有页面；如果默认端口被其他程序占用，启动器会自动选择另一个本地端口。若要完整重启，请先关闭原来的工作台终端窗口，等待进程结束后再双击启动。

### 模型列表没有显示或连接测试失败

确认已在“API 配置”中保存并激活一个配置，且网络可以访问 SiliconFlow。点击“测试连接”可检查 API Key 与网络；模型列表由后端按配置缓存 10 分钟。即使目录刷新失败，仍可以在模型字段中手动输入模型 ID。

### 想移除 API Key

在“API 配置”中选中对应配置，点击“删除配置”。这会删除该配置的 Keychain 密钥与非敏感元数据。
