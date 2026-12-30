# exo-brain

> **本地优先的个人 & 公司双库 LLM Wiki Skill** —— 物理隔离的**工作库** + Git 同步的**个人库**、四层复利 Markdown 架构（`inbox` → `raw` → `notes` → `topics`）、双向原文溯源与零依赖自动化巡检。

[English](README.md) | **中文**

[![CI](https://github.com/mdhUser/exo-brain/actions/workflows/ci.yml/badge.svg)](https://github.com/mdhUser/exo-brain/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

---

## 为什么做 `exo-brain`？

市面上大多数开源 AI 知识库方案往往陷入两个极端：
1. **过早重型化**：才十几篇笔记就搭向量数据库、云端 RAG 管道，维护成本高、切片丢失跨文档上下文，且公司内部资料不能传云端；
2. **忽略公私隔离**：默认所有笔记塞进同一个 Obsidian + GitHub 仓库，但现实中研发人员既要沉淀公司业务/架构/排障，又要积累个人通用技术/AI/读书，**公司资料绝对不能误推到个人 GitHub，个人生活笔记也没必要写进公司内网 Wiki**。

`exo-brain` 将一套经过实战打磨的方法论封装为标准 **Agent Skill + 纯标准库 Python 工具链**，遵循 2026 社区主流的 **LLM Wiki 预编译范式**：

- **公私双库物理隔离**：**工作库**（仅本地 + 可选企业内网 Wiki 镜像，硬拦截公网 Git 远端）与**个人库**（纯非公司通用内容，过脱敏门禁后同步个人 Git）。
- **四层复利目录**：`inbox/`（临时收件箱）→ `raw/`（不可变原始资料归档）→ `notes/`（平铺分类干货笔记）→ `topics/`（专题总览 MOC）+ `index.md`。
- **双向溯源与防幻觉**：`raw/` 正文只增不改，通过 `status: raw | compiled` 和 `compiled_to` 追踪提炼进度；`notes/` 通过 `sources` 回链原文；Agent 延伸推断显式标 `【推断】`，未核实内容标 `【待确认】`。
- **渐进式省 Token 读取**：先读 `index.md` / `topics/` 或 `rg` 定位，再只打开命中的 1~2 篇笔记，必要时再回查 `raw/`。
- **零依赖确定性巡检**：纯 Python 3.9+ 标准库脚本，自动检查 frontmatter、分类白名单、`raw ↔ notes` 双向溯源断链、Markdown 失效链接、`index.md` 遗漏、大文件限制、工作库 Git 外泄风险及密钥/自定义敏感词。
- **全生态兼容**：原生兼容 **Claude Code**、**Cursor**、**Codex**、**Antigravity**、**Orca**、**OpenCode**，同时保持 100% Obsidian 友好。

---

## 整体架构

```mermaid
flowchart LR
    Input["输入素材<br/>（文章、逐字稿、想法、故障复盘）"] --> Router{"涉密与归属路由"}

    Router -->|"公司业务 / 内部运维"| Work["工作库（本地优先）<br/>external_git_allowed: false"]
    Router -->|"非公司通用 / 个人"| Personal["个人库（本地 + Git）<br/>启用脱敏扫描门禁"]

    Work -.->|"可选企业内网镜像<br/>（飞书个人空间 / Confluence / 内网 Git）"| Mirror["公司内网 Wiki"]
    Personal -->|"lint_vault --check-sensitive"| GitHub["个人 GitHub"]

    subgraph Vault["单库四层 LLM Wiki 结构"]
        Inbox["inbox/<br/>临时碎片（处理完清空）"] --> Notes["notes/<br/>平铺笔记 + category + sources"]
        Raw["raw/<br/>不可变原文（只增不改）"] -->|"提炼（不改正文）"| Notes
        Notes -->|"双向溯源校验"| Raw
        Notes -->|"同领域 >= 3 篇"| Topics["topics/<br/>专题总览 MOC"]
        Notes --> Index["index.md<br/>按 category 分组总索引"]
        Topics --> Index
    end
```

### 四层目录分工

| 目录 / 文件 | 定位 | 变更规则 | 典型内容 |
| :--- | :--- | :--- | :--- |
| `inbox/` | 临时收件箱 | 整理后清空 | 随手想法、链接、待核实碎片 |
| `raw/` | 不可变原文归档 | **只增不改（正文只读）** | 长文剪藏、论文摘录、会议/播客逐字稿、核心方案与故障原始快照 |
| `notes/` | 结构化干货笔记 | 持续演进（平铺 + `category`） | 架构决策、排障手册、踩坑复盘、读书提炼 |
| `topics/` | 专题总览（MOC） | 持续演进 | 同一领域积累 3 篇以上笔记后提炼的全局视角 |
| `archive/` | 历史归档 | 冷存储 | 过期或已被新结论替代的笔记，移出 `index.md` 防止冲突 |
| `index.md` | 总目录索引 | 每次变更同步更新 | 按 `category` 分组，供 Agent 第一时间低成本检索 |

---

## 快速上手

### 1. 安装 Skill

**方式一：通过 `npx skills` 一键安装（推荐）**
```bash
npx skills add mdhUser/exo-brain -g
```

**方式二：克隆仓库本地安装**
```bash
git clone https://github.com/mdhUser/exo-brain.git
cd exo-brain
./install.sh
```

### 2. 一键初始化双库

支持 `--lang zh`（中文模板）或 `--lang en`（英文模板）：

```bash
python3 ~/.agents/skills/exo-brain/scripts/init_vault.py \
  --mode dual \
  --work-dir ~/work-kb \
  --personal-dir ~/personal-notes \
  --lang zh
```

也支持单库模式（`--mode personal` 或 `--mode work`）。脚本默认非破坏性，重复执行不会覆盖已有笔记（除非显式传 `--force`）。

### 3. 配置个人库脱敏词表

编辑 `~/personal-notes/.exo-brain.json`，在 `forbidden_patterns` 中填入你的公司名、内部域名、服务前缀或内部单号正则：

```json
{
  "forbidden_patterns": [
    "你的公司名",
    "internal\\.corp\\.example",
    "CORP-\\d+"
  ]
}
```

### 4. 运行自动化巡检与脱敏门禁

```bash
# 同时巡检双库，输出 Markdown 简报
python3 ~/.agents/skills/exo-brain/scripts/lint_vault.py \
  --vault ~/work-kb \
  --vault ~/personal-notes

# 个人库推送前严格脱敏门禁（命中任何报错或敏感词直接返回退出码 1）
python3 ~/.agents/skills/exo-brain/scripts/lint_vault.py \
  --vault ~/personal-notes \
  --check-sensitive \
  --strict
```

### 5. 日常直接跟 AI Agent 对话即可

- 「把这篇文章存进 `raw/`，并帮我提炼成一篇带溯源的笔记。」
- 「帮我整理 `inbox/`，注意区分公司和个人双库路由。」
- 「跑一遍本周知识库巡检，检查断链、未提炼原文和遗漏索引。」
- 「检查个人库有没有敏感词或断链，没问题就推到 GitHub。」

---

## `lint_vault.py` 自动检查清单

| 检查项 | 级别 | 解决什么问题 |
| :--- | :--- | :--- |
| 目录结构完整性（`inbox/`、`raw/`、`notes/`、`topics/`、`index.md`、`AGENTS.md`） | Error | 保证仓库结构规范一致 |
| 工作库外网 Git 远端拦截（`github.com`/`gitlab.com`/`bitbucket.org`/`gitee.com`） | **Error** | 防止公司工作库误绑个人公网 Git 远端 |
| `notes/` YAML frontmatter 与 `allowed_categories` 校验 | Error | 拦截 `work`/`ops` 分类误放进个人库 |
| `notes/` 平铺规范检查 | Warning | 避免多级目录碎片化，统一靠 frontmatter `category` 分组 |
| `raw/` 规范 + `compiled_to ↔ sources` 双向溯源检查 | Error / Warning | 确保原文与笔记双向闭环，杜绝“孤儿原文”或断链 |
| 相对 Markdown 断链检查（自动忽略代码块） | Error | 避免目录重命名后遗留失效链接 |
| `index.md` 索引覆盖检查 | Warning | 发现漏挂进总目录的笔记或专题 |
| 大二进制文件体积拦截（个人库默认 5 MB） | Error / Warning | 保持 Git 仓库轻量 |
| 密钥（AWS / GitHub / OpenAI / Anthropic / Slack / 私钥）+ 自定义敏感词扫描 | **Error** | 推送前防泄密（日志自动脱敏不回显明文） |
| `inbox/` 与 `raw/`（`status: raw`）待办清单 | Info | 配合每周自动巡检定时提醒 |

---

## 按体量平滑演进（拒绝过度设计）

| 笔记规模 | 推荐做法 |
| :--- | :--- |
| **1 – 50 篇** | `index.md` + `rg` + `raw/` 溯源 + 每周巡检。准确率高、零基础设施维护。 |
| **50 – 150 篇** | 将高频复盘逐步沉淀为实体/系统常青页，用 `[[双向链接]]` 串联，周巡检加查新旧结论冲突。 |
| **150 篇+** | 无痛叠加纯本地混合检索（如 [`qmd`](https://github.com/tobi/qmd)：SQLite FTS5 + 本地向量 + 本地重排 + MCP），数据不出本机，不改动任何现有 Markdown 文件。 |

---

## 运行单测

```bash
python3 -m unittest discover -s tests -v
```

## 开源协议

[MIT](LICENSE)
