# Remix 演示脚本 + 路演口播稿

## 一、Remix 操作步骤

### 准备
1. 浏览器打开 [Remix（启用 Vyper）](https://remix.ethereum.org/#activate=vyper)。
2. 左侧 `Plugin Manager` 搜索 `Vyper`，启用 `Vyper Compiler`（别选 Solidity 编译器）。
3. `File Explorer` 新建文件 `BountyEscrow.vy`，把本仓库 `BountyEscrow.vy` 内容整段粘贴进去，保持缩进，确认后缀是 `.vy`。
4. 在 `Vyper Compiler` 点 `Compile`（或右键 `Compile for Vyper`）。编译成功只生成字节码，还没部署。
5. 打开 `Deploy & Run Transactions`，`Environment` 选普通 `Remix VM`（Cancun 或更新），**不要选外部钱包或公网**。`Value` 默认 0。记住当前账户为 **A**。
6. `Contract` 选 `BountyEscrow`，点 `Deploy`，在 `Deployed Contracts` 展开新地址。

> 关键提醒：下面每一步**只切换 Account，不要重新 Deploy**。读取框不一定自动刷新，记得重新点 getter。

### 七步演示（对应 demo.html）

| 步 | 账户 | 操作 | 预期 |
|---|---|---|---|
| 1 | A | 部署后点 `next_id` | 1 |
| 2 | A | `publish`：desc 填 `黑色雨伞@图书馆`，**Value 填 1 ether**，执行 | 返回 1；点 `bounties(1)`：owner=A、claimer=0x0、reward=1e18、settled=false；合约余额 1 ETH |
| 3 | 切 B | `claim(1)` | 成功；`bounties(1)` 的 claimer=B；终端 logs 出现 `BountyClaimed` |
| 4 | 切 C | `claim(1)` | **拒绝** `already claimed`；claimer 仍 B |
| 5 | 切 A | `cancel(1)` | **拒绝** `already claimed`；合约余额仍 1 ETH（亮点：失主反悔不了） |
| 6 | 切 B | `confirm(1)` | **拒绝** `only owner` |
| 7 | 切 A | `confirm(1)` | 成功；B 余额 +1 ETH，合约余额 0，`bounties(1)` 的 settled=true、reward=0 |

余额查看：`Deploy & Run` 顶部账户下拉旁显示当前账户余额；合约余额可在终端交易详情或账户列表查看。若界面预检已提示回退，不必强行发送。

### 换输入重跑（评委可能要求）
- 再 `publish` 一条 0.5 ETH 的悬赏（id=2），用另一账户认领、确认，验证多条悬赏互不影响。
- 或无人认领时直接 `cancel(2)`，验证退款回失主账户。

## 二、路演口播稿（5 分钟）

**0:00–0:30 痛点**
> 在江安丢东西很常见。失主想悬赏，但有个两难：先给钱怕对方赖账，后给钱怕失主跑单。我们让合约当托管人——钱锁在合约里，规则对双方都公平。

**0:30–2:30 演示**（按上表 7 步，边点边说）
> A 发布悬赏，锁进 1 个测试币……B 认领……现在 C 想抢领，被拒，因为只能一人认领……重点看这一步：B 认领后，失主 A 想取消，也被拒——这保护了拾得者，失主反悔不了……B 想自己放款，被拒，只有失主能确认……最后 A 确认，钱转给 B，合约归零。

**2:30–3:30 关键代码**
> 核心就四个函数。`confirm` 里四个 assert：必须是失主、必须有人认领、必须未结算；先改状态再 `send` 转钱，`send` 只给 2300 gas 防重入。`cancel` 的关键一行是 `claimer == 0`——有人认领就不许取消。所有规则都在链上，不是网页按钮变灰。

**3:30–5:00 问答**（见下方预案）

## 三、Q&A 预案

- **失主一直不确认怎么办？** 已知局限，没做超时；改进是加期限后自动放款或引入仲裁多签。
- **怎么防止有人没捡到也来 claim？** 合约只管钱不管实物真伪，认领真实性靠线下交接；这是链上托管的边界。
- **为什么用 Vyper？** 无继承无修饰符、一屏读完、溢出越界默认检查，安全规则更好审。
- **换个输入还能跑吗？** 现场再发一条 0.5 ETH 悬赏演示并行（见上）。
- **这是主网交易吗？** 不是，Remix VM / Titanoboa 本地模拟链，测试币。
- **AI 帮了多少？** 队员定规则和验收，AI 出初稿；我们真实运行核验，修正的两处是测试脚本错误，合约一次编译通过没改。

## 四、备用方案
- Remix 打不开或插件连不上：直接用本地 `test_bounty.py`（18/18 PASS）+ `demo.html` 演示，输出见 `test_output.txt`。
- 提前录一段演示屏作为备份，防现场网络问题。