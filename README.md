# 江安失物招领悬赏托管（BountyEscrow）

> Vyper 校园 Mini 黑客松 · 四川大学站 · 2026-12-19

## 一句话简介

失主把酬金锁进合约，拾得者认领后只有失主确认才能放款；一旦有人认领，失主就单方面取消不了——用合约托管解决校园悬赏「谁先给钱」的信任两难。

## 场景与痛点

校园里丢东西很常见（图书馆、食堂、教室）。失主愿意悬赏，但线下悬赏有两难：

- 失主先给钱 → 怕对方收钱不还东西，或根本没捡到；
- 拾得者先还东西 → 怕失主赖账不给酬金；
- 找中间人 → 要信任第三方，还可能被抽成。

本作品让**合约当托管人**：酬金锁在合约里，失主确认前谁也拿不走；有人认领后失主也撤不回。双方都被链上规则保护。

## 合约把守的规则（核心看点）

| 编号 | 规则 | 保护谁 |
|---|---|---|
| R1 | 发布悬赏必须锁入酬金（`msg.value > 0`） | 拾得者（不会遇到空头支票） |
| R2 | 一条悬赏只能被一个人认领 | 先来的人（防止被抢功） |
| R3 | 失主不能认领自己的悬赏 | 防止自导自演 / 绕过取消限制 |
| R4 | 只有失主能确认放款，且必须已有人认领 | 失主（钱不会自动流走） |
| R5 | 已被认领的悬赏失主不能取消，只有无人认领时才能取消退款 | 拾得者（认领后失主反悔不了） |

## 核心实现

- 合约文件：`BountyEscrow.vy`（Vyper `0.4.3`）
- 状态：`struct Bounty { owner, claimer, reward, desc, settled }`，`bounties: HashMap[uint256, Bounty]`，`next_id` 从 1 递增（支持多条悬赏并行）
- 事件：`BountyPublished / BountyClaimed / BountyConfirmed / BountyCancelled`

| 函数 | 谁调 | 负责的规则 |
|---|---|---|
| `publish(desc)` `@payable` | 任何人 | R1：必须附带酬金，创建悬赏并返回 id |
| `claim(id)` | 任何人（非失主） | R2 / R3：只能认领一次，失主不能自领 |
| `confirm(id)` | 仅失主 | R4：已有认领人时把酬金 `send` 给认领人 |
| `cancel(id)` | 仅失主 | R5：仅无人认领时可取消并退款 |

安全要点：所有函数先 `assert` 再改状态（Checks-Effects-Interactions）；放款用 `send`（仅转发 2300 gas，防重入）；结算时 `reward` 清零防重复放款。资金不变量：合约余额 = 所有未结算悬赏 `reward` 之和。

## 运行步骤

本机已装 [uv](https://docs.astral.sh/uv/)。在项目目录执行（首次会联网下载依赖）：

```bash
# 跑全部测试（真实编译 + 模拟链执行）
uv run --no-project --python 3.12 --with vyper==0.4.3 --with titanoboa==0.2.8 python test_bounty.py

# 生成可视化演示页 demo.html（数据来自真实执行）
uv run --no-project --python 3.12 --with vyper==0.4.3 --with titanoboa==0.2.8 python demo.py

# 启动交互式网页界面（后端真实调用合约，浏览器打开 http://127.0.0.1:8765）
uv run --no-project --python 3.12 --with vyper==0.4.3 --with titanoboa==0.2.8 python server.py
```

- 依赖版本：Python 3.12、vyper 0.4.3、titanoboa 0.2.8
- `demo.html` 为纯静态页，双击即可在浏览器查看
- `server.py` 实用产品原型：自定义多用户身份（新建/切换，不再固定 A/B/C）、状态持久化（`state.json` 操作日志，重启自动重放不丢）、完整失物招领信息（标题/类别/地点/描述/酬金）+ 搜索筛选 + 我的发布/我的认领 + 悬赏大厅；「安全演示」页以当前身份越权尝试确认/取消，被合约拒绝并显示原因；按钮不做灰化限制，是否允许完全由合约判定
- 也可在 [Remix](https://remix.ethereum.org/#activate=vyper) 启用 Vyper 插件后部署 `BountyEscrow.vy` 手动演示（见 `demo_script.md`）

## 真实测试输出

`test_bounty.py` 在 Titanoboa 模拟链上真实执行，输出如下（已存于 `test_output.txt`）：

```text
PASS 01  初始 next_id = 1
PASS 02  A 发布悬赏锁入 1 ETH，状态正确
PASS 03  拒绝：失主认领自己的悬赏
PASS 04  B 认领成功，claimer = B
PASS 05  拒绝：C 二次认领，认领人仍是 B
PASS 06  拒绝：认领后失主取消，资金仍锁定
PASS 07  拒绝：非失主确认放款
PASS 08  A 确认放款：B 余额 +1 ETH，合约余额归零
PASS 09  拒绝：已结算悬赏重复确认
PASS 10  A 发布第二条悬赏 0.5 ETH
PASS 11  拒绝：无人认领时确认
PASS 12  无人认领时取消：A 收回 0.5 ETH
PASS 13  拒绝：已取消悬赏重复取消
PASS 14  拒绝：不带酬金发布
PASS 15  拒绝：不存在的悬赏 id
PASS 16  B、C 各发一条悬赏，合约共锁 1 ETH
PASS 17  双悬赏并行：结算 4 不影响 3，余额对账正确
PASS 18  事件计数正确：4 发布 / 2 认领 / 2 确认 / 1 取消

ALL PASS: 18/18
```

## 验收案例

**成功案例（主流程）**
- 初始：A、B、C 各 100 ETH，合约 0，`next_id = 1`
- 输入：A `publish("黑色雨伞@图书馆", value=1 ETH)` → B `claim(1)` → A `confirm(1)`
- 预期：B 余额 +1 ETH，合约余额归零，`settled = True`
- 实际：B 100 → 101 ETH，合约 1 → 0 ETH，`settled = True`（PASS 02/04/08）

**拒绝案例（认领后失主取消）**
- 初始：悬赏 1 已被 B 认领，合约锁 1 ETH
- 输入：A `cancel(1)`
- 预期：回退 `already claimed`，资金仍锁定
- 实际：回退 `already claimed`，合约余额仍 1 ETH、认领人仍 B（PASS 06）

其余拒绝案例（二次认领、非失主确认、失主自领、无人认领时确认、重复结算、空酬金发布、不存在 id）见测试输出 PASS 03/05/07/09/11/13/14/15。

## 已完成 / 尚未完成 / 模拟数据说明

- **已完成**：合约 4 个函数与 5 条规则、18 项测试全部通过、可视化演示页、实用产品原型（多用户/持久化/搜索/我的发布与认领/安全演示）、Remix 演示脚本
- **尚未完成**：超时/仲裁机制、真实测试网部署与 MetaMask 钱包（当前为本地模拟链原型）、ERC-20 酬金（仅原生 ETH）
- **模拟数据**：全部在 Titanoboa / Remix VM 本地模拟链运行，使用测试币，**非主网交易**；账户余额为模拟初始值

## 局限（主动说明）

1. 无超时机制：认领者失联或失主一直不确认，酬金会一直锁着（未来可加期限自动放款或仲裁多签）。
2. 合约只管资金托管，不验证实物真伪；认领真实性靠线下交接。
3. 仅支持原生 ETH，未做 ERC-20；仅模拟链演示。
4. `send` 的 2300 gas 对普通账户足够；若认领人是收款逻辑复杂的合约钱包可能失败（可改 `raw_call`）。

## 来源与 AI 协助声明

- 思路与规则由队员确定；合约骨架参考 Vyper 官方示例风格（计数器 / 徽章的 `assert` 权限模式），**场景、状态结构、四函数规则与全部测试为现场新增**，非附录示例换名。
- AI 协助：生成合约初稿、测试脚本与演示页；队员负责定验收条件、核验运行结果。过程中修正的两处均为**测试脚本逻辑错误**（误把失主当非失主、`get_logs()` 仅返回最近一次交易），合约本身一次编译通过未改动。
- 参考：[Vyper 文档](https://docs.vyperlang.org/en/stable/)、[Titanoboa 测试](https://docs.vyperlang.org/en/stable/testing-contracts-titanoboa.html)、活动指南附录 Workshop。

## 提交表单模板（复制到 WPS 表单）

1. **项目名称**：江安失物招领悬赏托管
2. **团队名称**：【与现场登记一致的队名】
3. **项目简介（一句话）**：失主把酬金锁进合约，拾得者认领后只有失主确认才放款，认领后失主反悔不了。
4. **项目详细说明**：见下方模板
5. **代码仓库地址**：【GitHub 仓库链接，指向本次提交 commit】
6. **项目类别**：社交应用 / 其他（校园生活工具）

「项目详细说明」可复制：

```text
成员昵称及分工：【姓名/昵称】——合约与测试；【姓名/昵称】——Remix 演示与提交；【姓名/昵称】——路演与复现
使用场景和最重要的一条规则：校园失物悬赏托管；认领后失主不能单方面取消，只有失主确认才放款。
已完成 / 尚未完成 / 哪些部分使用模拟数据：已完成合约+18项测试+演示页；未做超时/前端/ERC-20；全部为模拟链测试币。
核心实现（Vyper 文件、函数名及负责的规则）：BountyEscrow.vy；publish(R1) / claim(R2,R3) / confirm(R4) / cancel(R5)。
本次版本（commit）、依赖版本和运行步骤：commit【哈希】；Python3.12 + vyper0.4.3 + titanoboa0.2.8；uv run ... python test_bounty.py。
成功案例：A/B/C各100ETH → A发布1ETH+B认领+A确认 → B+1ETH合约归零 → 实际一致（PASS08）。
拒绝案例：悬赏1已被B认领 → A cancel(1) → 回退already claimed资金仍锁 → 实际合约仍1ETH认领人仍B（PASS06）。
已有代码、模板或素材来源；今天新增的部分：参考官方示例assert风格；场景/结构/四函数/测试为现场新增。
AI 协助内容；队员如何核验：AI出初稿，队员定验收并真实运行核验；修正的两处为测试脚本错误，合约未改。
备用录屏或测试输出（如有）：test_output.txt（18/18 PASS）、demo.html。
```