# AI Cleaner — Agent 使用指南

> 本文档介绍如何通过 GitHub Copilot Agent Mode 使用 AI 测试流水线的各个 Agent，
> 包括一键自动化流水线和手动逐步调用两种方式。

---

## 目录

1. [Agent 概览](#1-agent-概览)
2. [前置条件](#2-前置条件)
3. [快速上手：一键流水线](#3-快速上手一键流水线pipeline-agent)
4. [手动逐步调用各 Agent](#4-手动逐步调用各-agent)
   - [Step 0：环境检查 (Preflight)](#step-0环境检查-preflight)
   - [Step 1：需求分析 (test-analyst)](#step-1需求分析-test-analyst)
   - [Step 2：架构设计 (test-architect)](#step-2架构设计-test-architect)
   - [Step 3：代码生成 (test-coder)](#step-3代码生成-test-coder)
   - [Step 4：测试执行与修复 (test-runner)](#step-4测试执行与修复-test-runner)
   - [Step 5：知识提取 (test-summarizer)](#step-5知识提取-test-summarizer)
5. [工作流对比](#5-工作流对比)
6. [常用场景示例](#6-常用场景示例)
7. [失败处理与升级路径](#7-失败处理与升级路径)
8. [常见问题](#8-常见问题)

---

## 1. Agent 概览

本项目共有 **6 个专职 Agent**，每个负责测试生命周期中的一个环节：

| Agent 文件 | 职责 | 调用时机 |
|---|---|---|
| `pipeline-agent.md` | **自动化编排器**，依序调用其余 5 个 Agent | 想一键完成整条流水线时 |
| `test-analyst.md` | 解析测试需求，拆解为可验证的原子步骤 | Step 1：有新需求描述时 |
| `test-architect.md` | 通过 MCP 验证定位符，设计 Page Object 方法 | Step 2：需要确认 UI 元素时 |
| `test-coder.md` | 生成符合编码规范的 Python 测试代码 | Step 3：有完整设计方案时 |
| `test-runner.md` | 分类失败原因，自动修复可修复的失败 | Step 4：测试运行失败时 |
| `test-summarizer.md` | 将新发现的规律写回知识库 | Step 5：测试通过后 |

> **核心设计原则**：每个 Agent 读取上一步的产物作为输入，输出写入 `workflow/tmp/`
> 目录，供下一步使用。所有产物文件均在 VS Code 工作区内，可用 `#file:` 引用。

---

## 2. 前置条件

### 2.1 安装依赖（一次性）

```bash
cd appium_automation
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2.2 启动 Appium 服务

```bash
appium --address 127.0.0.1 --port 4723
# 验证：curl http://127.0.0.1:4723/status
```

### 2.3 连接设备

- **iOS 真机**：通过 USB 连接，确认 `xcrun devicectl list devices` 能看到设备
- **Android 真机 / 模拟器**：确认 `adb devices` 能看到设备

### 2.4 配置 MCP（Architect Agent 需要）

在 `.vscode/mcp.json` 中配置 Appium MCP 服务器地址。MCP 工具允许 Architect
直接与运行中的 App 交互，验证 UI 定位符，无需用户手动截图。

### 2.5 运行环境检查

```bash
bash workflow/scripts/preflight.sh
```

所有 **error** 必须修复后才能继续；**warning** 可以忽略但要注意。

---

## 3. 快速上手：一键流水线（pipeline-agent）

### 使用方式

1. 在 VS Code 打开 **Copilot Chat**（`Cmd+Shift+I`）
2. 切换到 **Agent** 标签页（不是 Chat 或 Edit）
3. 粘贴以下内容并发送：

```
#file:workflow/agents/pipeline-agent.md

I want to add: [测试用例描述，可以是中文需求、验收标准或截图说明]
Case ID: TC-042
Platform: iOS
```

就这一步。Agent 会自动执行从 Step 0 到 Step 5 的全部工作。

### 示例

```
#file:workflow/agents/pipeline-agent.md

I want to add: 用户点击首页「Compress」卡片，进入视频压缩页面，
验证页面标题正确显示「Compress」，且列表中能看到至少一个视频项目。

Case ID: TC-043
Platform: iOS
```

### Pipeline 自动执行的步骤

```
Step 0  运行 preflight.sh --json，有 error 则停止并报告
   ↓
Step 1  读取 test-analyst.md，分析需求
        → 写入 workflow/tmp/tc_043_requirement.md
   ↓
Step 2  读取 test-architect.md，通过 MCP 验证所有定位符
        → 写入 workflow/tmp/tc_043_design.md
   ↓
Step 3  读取 test-coder.md，生成 Page Object 和测试文件
        → 编辑 pages/ios/{feature}_page.py
        → 编辑 tests/ios/test_{feature}.py
        → 运行语法检查和 lint 检查
   ↓
Step 4  运行 test-quick.sh（最多 5 次迭代）
        → 失败时读取 test-runner.md，自动分类并修复
        → 写入 workflow/tmp/tc_043_run_report.md
   ↓
Step 5  读取 test-summarizer.md，提取新规律
        → 更新 .github/copilot-instructions.md
        → 更新 workflow/docs/coding-rules.md
        → 更新 workflow/skills/*.md（如有新模板）
   ↓
Step 6  询问是否清理临时文件
```

### 何时使用一键流水线

✅ 需求描述清晰，知道要测什么  
✅ 目标页面的 UI 已经可以通过 MCP 访问  
✅ 希望最少人工介入  

---

## 4. 手动逐步调用各 Agent

当你希望更精细地控制每个步骤（例如审查中间产物、在某步后暂停），可以手动调用各个 Agent。

---

### Step 0：环境检查 (Preflight)

**工具**：终端命令（非 Copilot Chat）

```bash
bash workflow/scripts/preflight.sh
```

检查内容：
- Appium 服务是否运行
- 设备是否连接
- Python 依赖是否安装
- MCP 配置是否存在

**通过标准**：`errors: 0`（警告可以接受）

---

### Step 1：需求分析 (test-analyst)

**工具**：VS Code Copilot Chat（任意模式均可）

```
#file:workflow/agents/test-analyst.md @workspace

I need to add a test for the following:

[粘贴测试需求描述、AC 或截图说明]

Platform: iOS / Android / Both
```

**Agent 输出**：
- 结构化需求表格（Case ID、平台、App 状态、前置条件）
- 原子测试步骤列表（每步可独立验证）
- 所需权限、A/B 变体考量、测试数据说明

**你的操作**：将输出保存到：

```bash
# 手动创建文件，粘贴 Agent 输出内容
workflow/tmp/tc_{case_id}_requirement.md
```

> 提示：如果 Agent 提出澄清问题，先回答再继续。

---

### Step 2：架构设计 (test-architect)

**前提**：目标 App 页面已在设备上打开（供 MCP 验证定位符）

**工具**：VS Code Copilot Chat（Chat 或 Agent 模式均可）

```
#file:workflow/agents/test-architect.md
#file:workflow/tmp/tc_{case_id}_requirement.md
#file:workflow/docs/coding-rules.md
@workspace

Please design the test implementation. Verify all new locators using MCP Appium.
```

**Agent 输出**：
- MCP 验证后的定位符表格（含验证状态 ✅ / ⚠️ 未验证）
- 新增/修改的 Page Object 方法签名
- 测试文件结构
- 复用的 Skill 模板（如适用）

**你的操作**：将输出保存到：

```bash
workflow/tmp/tc_{case_id}_design.md
```

> 提示：先检查 `workflow/skills/` 目录——如果测试涉及 onboarding、paywall
> 或权限，对应的 Skill 模板已经覆盖了大部分代码。

**可用 Skill 模板**：

| 文件 | 覆盖场景 |
|---|---|
| `workflow/skills/onboarding-flow.md` | 首次启动引导流程 |
| `workflow/skills/paywall-handling.md` | Paywall 检测与关闭 |
| `workflow/skills/permission-handling.md` | 系统权限弹窗处理 |
| `workflow/skills/analysis-timing.md` | 照片分析耗时基准测试 |

---

### Step 3：代码生成 (test-coder)

**工具**：VS Code Copilot **Edits 模式**（`Cmd+Shift+I` → Edits 标签页）
- 使用 Edits 模式可以让 Agent 直接修改文件，而不是在 Chat 中展示代码

```
#file:workflow/agents/test-coder.md
#file:workflow/tmp/tc_{case_id}_requirement.md
#file:workflow/tmp/tc_{case_id}_design.md
#file:workflow/docs/coding-rules.md
@workspace

Please generate the test code. Create or update:
- pages/{platform}/{feature}_page.py
- tests/{platform}/test_{feature}.py
```

**代码生成后，验证**：

```bash
# 语法检查
python -m py_compile pages/ios/{feature}_page.py
python -m py_compile tests/ios/test_{feature}.py

# 禁用模式检查（不允许 time.sleep、driver.back 等）
bash workflow/scripts/lint-check.sh pages/ios/{feature}_page.py
bash workflow/scripts/lint-check.sh tests/ios/test_{feature}.py
```

有错误时修复后再继续。

---

### Step 4：测试执行与修复 (test-runner)

**运行测试**：

```bash
bash workflow/scripts/test-quick.sh \
  tests/{platform}/test_{feature}.py \
  {test_function_name} \
  {platform}

# 示例（iOS）
bash workflow/scripts/test-quick.sh \
  tests/ios/test_compress.py \
  test_compress_video_entry \
  ios

# 示例（Android）
bash workflow/scripts/test-quick.sh \
  tests/android/test_smoke.py \
  test_smoke_full_first_launch_flow \
  android
```

**如果 PASSED**：直接进入 Step 5。

**如果 FAILED**：将完整错误输出粘贴给 test-runner Agent：

```
#file:workflow/agents/test-runner.md
#file:workflow/tmp/tc_{case_id}_design.md
@workspace

The test failed. Here is the full output:

[粘贴完整的 pytest 输出和堆栈跟踪]

Please classify the failure type and suggest the fix.
```

Runner 会将失败分类并给出修复方案。应用修复后重新运行，最多重试 **5 次**。

**将运行报告保存到**：

```bash
workflow/tmp/tc_{case_id}_run_report.md
```

---

### Step 5：知识提取 (test-summarizer)

**工具**：VS Code Copilot Chat

```
#file:workflow/agents/test-summarizer.md
#file:workflow/tmp/tc_{case_id}_requirement.md
#file:workflow/tmp/tc_{case_id}_design.md
#file:workflow/tmp/tc_{case_id}_run_report.md
#file:.github/copilot-instructions.md
@workspace

Please extract learnings from this completed test case and update the knowledge base.
```

Summarizer 将更新以下文件（仅当发现有价值的新规律时）：

| 目标文件 | 内容类型 |
|---|---|
| `.github/copilot-instructions.md` | 通用移动自动化模式、App 特定 UI 行为 |
| `workflow/docs/coding-rules.md` | 新发现的编码规则 |
| `workflow/skills/*.md` | 可复用的代码模板 |
| `workflow/agents/*.md` | 修正某个 Agent 的系统性错误 |

### 清理临时文件

```bash
# 清理特定用例的产物
bash workflow/scripts/cleanup-artifacts.sh TC-042

# 清理所有产物
bash workflow/scripts/cleanup-artifacts.sh
```

---

## 5. 工作流对比

| | 一键流水线 | 手动逐步调用 |
|---|---|---|
| **人工操作** | ~1 步（输入需求描述） | ~15–20 步 |
| **总耗时** | ~20 分钟（含设备运行时间） | ~30–35 分钟 |
| **适合场景** | 需求清晰，环境正常 | 需要审查中间产物，或某步需要暂停 |
| **失败处理** | Agent 自动重试最多 5 次 | 手动粘贴失败内容给 Runner |
| **中间产物** | Agent 自动保存到 `workflow/tmp/` | 需要手动保存 |

---

## 6. 常用场景示例

### 场景 A：添加一个新功能的入口测试

```
#file:workflow/agents/pipeline-agent.md

I want to add: 验证用户可以从首页的 More 标签进入 Secret Space，
页面正常加载，并显示「Enter Password」输入框。

Case ID: TC-044
Platform: iOS
```

### 场景 B：添加 Android 版本的同等测试

```
#file:workflow/agents/pipeline-agent.md

I want to add: Android — 验证用户完成 onboarding 后，
首页能看到「Smart Clean Now」按钮，点击后进入清理流程。

Case ID: TC-045
Platform: Android
```

### 场景 C：仅重新设计定位符（不重新分析需求）

当已有 `requirement.md` 但定位符需要更新时，跳过 Step 1 直接调用 Architect：

```
#file:workflow/agents/test-architect.md
#file:workflow/tmp/tc_042_requirement.md
#file:workflow/docs/coding-rules.md
@workspace

The locators in the previous design are outdated. Please re-verify using MCP
and produce an updated design plan.
```

### 场景 D：仅修复失败的测试（不重新生成代码）

```
#file:workflow/agents/test-runner.md
#file:workflow/tmp/tc_042_design.md
@workspace

The test failed with the following output. Please classify and fix:

[粘贴失败输出]
```

---

## 7. 失败处理与升级路径

test-runner 将失败分为 9 类，分别对应不同的处理策略：

| 分类 | 典型症状 | Runner 处理方式 |
|---|---|---|
| **1. 定位符失败** | `NoSuchElementException` — 元素不在 UI 树中 | 修改定位策略，重新运行 |
| **2. 时序问题** | `TimeoutException` — 等待元素超时 | 添加 `wait_for_clickable`，重新运行 |
| **3. 断言不匹配** | 找到元素但内容/状态错误 | 修正断言值或定位符，重新运行 |
| **4. 权限弹窗** | 意外的系统弹窗阻挡步骤 | 添加 Alert 处理器，重新运行 |
| **5. A/B 变体** | 期望的元素不存在（界面变体） | 添加多文本 XPath 兜底，重新运行 |
| **6. Session 错误** | Session 创建失败 / 连接拒绝 | **停止**，报告给用户 |
| **7. 需求错误** | 整个流程/页面理解有误 | **升级到 test-analyst** |
| **8. 设计错误** | Page Object 不兼容，fixture 错误 | **升级到 test-architect** |
| **9. 环境问题** | Appium 宕机，设备断连 | **停止**，报告给用户 |

### 升级提示语

**升级到 test-analyst（需求理解错误）**：

```
#file:workflow/agents/test-analyst.md
#file:workflow/tmp/tc_{case_id}_requirement.md
#file:workflow/tmp/tc_{case_id}_run_report.md
@workspace

The test failed due to a requirements misunderstanding. Please re-analyze.
```

**升级到 test-architect（设计错误）**：

```
#file:workflow/agents/test-architect.md
#file:workflow/tmp/tc_{case_id}_design.md
#file:workflow/tmp/tc_{case_id}_run_report.md
@workspace

The test failed due to a design error. Please revise the design.
```

---

## 8. 常见问题

### Q：Preflight 报错"Appium not running"，怎么办？

启动 Appium 服务：

```bash
appium --address 127.0.0.1 --port 4723
```

然后重新运行 `preflight.sh`。

---

### Q：Architect 说"无法通过 MCP 验证定位符"，怎么办？

确认 `.vscode/mcp.json` 已配置 Appium MCP 服务器地址，且 Appium 服务已启动。
如果 MCP 不可用，Architect 会将定位符标记为 `⚠️ unverified`，Runner 将在运行时修复。

---

### Q：test-runner 重试 5 次仍未通过，怎么办？

Agent 会在 `workflow/tmp/tc_{case_id}_run_report.md` 中写入所有迭代的失败分类。
查看该文件，根据最后一次失败类型决定是否升级到 analyst 或 architect。

---

### Q：生成的代码通过 lint 检查但测试仍然失败，是什么原因？

常见原因：
1. 定位符在不同设备/系统版本上不同（检查 `⚠️ unverified` 标记）
2. 动画尚未结束时定位符可见但不可点击（考虑 `wait_for_clickable`）
3. App 显示了一个意外的弹窗（检查是否有权限弹窗或 Paywall）

---

### Q：我想给另一个 App 使用这套流水线，怎么做？

参考 `docs/onboarding_new_app_guide.md`，该文档介绍了如何将本框架适配到新 App。

---

## 附录：产物文件说明

所有 Agent 的中间产物都写入 `workflow/tmp/` 目录（已加入 `.gitignore`）：

```
workflow/tmp/
├── tc_{case_id}_requirement.md    ← Step 1 产物（需求分析）
├── tc_{case_id}_design.md         ← Step 2 产物（架构设计）
├── tc_{case_id}_run_report.md     ← Step 4 产物（运行报告，逐次追加）
└── failures/
    └── test_{name}_{timestamp}.png  ← 测试失败时自动截图
```

这些文件位于工作区内，可用 `#file:` 在 Copilot Chat 中引用。

---

*文档生成日期：2026-05-08*  
*适用版本：VS Code + GitHub Copilot Chat (Agent Mode) ≥ 0.22*
