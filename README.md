# 龙湖古寨评论采集工具

面向龙湖古寨公开评论的本地采集、情感分析和词云洞察工具。它把浏览器采集、评论去重、好中差评分析、中文语义短语提取、词云和 Excel 报告放在一个 Windows 桌面应用中。

> 仅用于学习和研究。请遵守目标平台规则、法律法规与数据使用边界，不要进行大规模采集或将其用于商业用途。

## 下载与使用

Windows x64 用户可在 [Releases](https://github.com/tataqioko/longhu-review-insight/releases/latest) 下载 `longhu-review-insight-1.0.0-x64-setup.exe`。

双击安装后即可使用，无需自行安装 Python、Node.js、Chrome、Playwright 或 WebView2。安装包内置：

- Python 3.11 私有后端与全部分析依赖
- Playwright Chromium 浏览器与签名所需 Node.js
- 中文语义模型 `BAAI/bge-small-zh-v1.5`
- WebView2 离线安装程序，适用于没有 WebView2 的 Windows 电脑

运行时数据、登录资料、浏览器用户目录和分析结果均保存在：

```text
%LOCALAPPDATA%\com.longhuguzhai.crawler\
```

它们不会写入安装目录，也不会上传到本仓库。首次采集仍需要网络连接和用户自行完成平台登录。

## 功能

- 支持抖音、小红书、快手、B 站、微博、贴吧、知乎的公开内容采集入口
- 内置 Chromium，不依赖用户电脑已有浏览器
- 对相同评论 ID 和重复长评论去重，避免重复数据放大词频
- SnowNLP 与本地中文语义模型联合的好评、中评、差评分析
- 子句级词云，避免转折句中的负面内容进入好评词云
- 从评论原文提取代表性评价短语，例如“停车难”“环境差”“东西贵”
- 手工排除表情、词语或短语；筛选设置会持久化，且不删除原始评论
- 生成好评、中评、差评、全部评论四张词云，以及 Excel 与文本报告
- 结果页面支持滚动、图片预览和重新分析已有数据

## 源码开发

环境要求：Windows x64、Node.js 20+、pnpm、Rust MSVC 工具链、Python 3.11+、uv。

```powershell
pnpm install
pnpm build:runtime
pnpm tauri dev
```

`pnpm build:runtime` 会下载并准备 Chromium、Node.js、BGE 中文模型，并使用 PyInstaller 冻结 Python 后端。该目录已被 Git 忽略，避免把大体积二进制提交到源码仓库。

完整安装包构建：

```powershell
pnpm build:installer
```

构建门禁会依次执行 Python 分析测试、Vue 类型检查、Rust 格式与 Clippy、Rust 单元测试、冻结后端健康检查、Chromium/Node/模型资源检查；全部通过后才生成 NSIS 安装包与 `SHA256SUMS.txt`。

## 目录结构

```text
.
├─ src/                    Vue 前端
├─ src-tauri/              Tauri / Rust 主进程与打包配置
├─ python-sidecar/         冻结后端入口与 PyInstaller 配置
├─ scripts/                私有运行时与安装包构建脚本
└─ mediacrawler/           为本工具保留的 MediaCrawler 运行源码
```

## 验证

```powershell
# Python 分析回归
cd mediacrawler
uv run pytest tests/test_analyze_comments.py -q

# 回到仓库根目录后执行前端与 Rust 检查
cd ..
pnpm lint
cargo test --manifest-path src-tauri/Cargo.toml
```

## 许可证与致谢

本项目包含并修改了 [MediaCrawler](https://github.com/NanmiCoder/MediaCrawler) 的运行源码，受仓库根目录 [LICENSE](LICENSE) 中的“非商业学习使用许可证 1.1”约束。请保留原作者版权和许可证声明。

感谢 MediaCrawler、Tauri、Playwright、FastEmbed、`BAAI/bge-small-zh-v1.5` 及其维护者提供的开源能力。
