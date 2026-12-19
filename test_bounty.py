import sys

import boa

sys.stdout.reconfigure(encoding="utf-8")

ETH = 10**18
ZERO = "0x" + "0" * 40

escrow = boa.load("BountyEscrow.vy")
A = boa.env.eoa
B = boa.env.generate_address()
C = boa.env.generate_address()
for acct in (A, B, C):
    boa.env.set_balance(acct, 100 * ETH)

passed = 0
all_logs = []

def ok(name):
    global passed
    passed += 1
    print(f"PASS {passed:02d}  {name}")

def tx(fn, *args, **kwargs):
    result = fn(*args, **kwargs)
    all_logs.extend(escrow.get_logs())
    return result

def bounty(i):
    return escrow.bounties(i)

def contract_balance():
    return boa.env.get_balance(escrow.address)

assert escrow.next_id() == 1
ok("初始 next_id = 1")

# ---- 1 主成功链：发布 -> 认领 -> 确认放款 ----
with boa.env.prank(A):
    id1 = tx(escrow.publish, "黑色雨伞@图书馆", value=ETH)
assert id1 == 1
b = bounty(1)
assert b[0] == A and b[1] == ZERO and b[2] == ETH
assert b[3] == "黑色雨伞@图书馆" and b[4] is False
assert contract_balance() == ETH
ok("A 发布悬赏锁入 1 ETH，状态正确")

with boa.env.prank(A):
    with boa.reverts("owner cannot claim"):
        escrow.claim(1)
ok("拒绝：失主认领自己的悬赏")

with boa.env.prank(B):
    tx(escrow.claim, 1)
assert bounty(1)[1] == B
ok("B 认领成功，claimer = B")

with boa.env.prank(C):
    with boa.reverts("already claimed"):
        escrow.claim(1)
assert bounty(1)[1] == B
ok("拒绝：C 二次认领，认领人仍是 B")

with boa.env.prank(A):
    with boa.reverts("already claimed"):
        escrow.cancel(1)
assert contract_balance() == ETH
ok("拒绝：认领后失主取消，资金仍锁定")

with boa.env.prank(B):
    with boa.reverts("only owner"):
        escrow.confirm(1)
ok("拒绝：非失主确认放款")

b_before = boa.env.get_balance(B)
with boa.env.prank(A):
    tx(escrow.confirm, 1)
assert boa.env.get_balance(B) == b_before + ETH
assert contract_balance() == 0
assert bounty(1)[4] is True and bounty(1)[2] == 0
ok("A 确认放款：B 余额 +1 ETH，合约余额归零")

with boa.env.prank(A):
    with boa.reverts("already settled"):
        escrow.confirm(1)
ok("拒绝：已结算悬赏重复确认")

# ---- 2 取消退款链 ----
with boa.env.prank(A):
    id2 = tx(escrow.publish, "校园卡@食堂", value=ETH // 2)
assert id2 == 2 and contract_balance() == ETH // 2
ok("A 发布第二条悬赏 0.5 ETH")

with boa.env.prank(A):
    with boa.reverts("no claimer yet"):
        escrow.confirm(2)
ok("拒绝：无人认领时确认")

a_before = boa.env.get_balance(A)
with boa.env.prank(A):
    tx(escrow.cancel, 2)
assert boa.env.get_balance(A) == a_before + ETH // 2
assert contract_balance() == 0
ok("无人认领时取消：A 收回 0.5 ETH")

with boa.env.prank(A):
    with boa.reverts("already settled"):
        escrow.cancel(2)
ok("拒绝：已取消悬赏重复取消")

with boa.env.prank(A):
    with boa.reverts("reward required"):
        escrow.publish("空头支票", value=0)
ok("拒绝：不带酬金发布")

with boa.env.prank(B):
    with boa.reverts("bounty not found"):
        escrow.claim(999)
with boa.env.prank(A):
    with boa.reverts("bounty not found"):
        escrow.confirm(999)
ok("拒绝：不存在的悬赏 id")

# ---- 3 双悬赏并行 + 余额对账 ----
with boa.env.prank(B):
    id3 = tx(escrow.publish, "耳机@教学楼", value=3 * ETH // 10)
with boa.env.prank(C):
    id4 = tx(escrow.publish, "钥匙@操场", value=7 * ETH // 10)
assert id3 == 3 and id4 == 4
assert contract_balance() == ETH
ok("B、C 各发一条悬赏，合约共锁 1 ETH")

with boa.env.prank(B):
    tx(escrow.claim, 4)
with boa.env.prank(A):
    with boa.reverts("only owner"):
        escrow.confirm(4)
b_before = boa.env.get_balance(B)
with boa.env.prank(C):
    tx(escrow.confirm, 4)
assert boa.env.get_balance(B) == b_before + 7 * ETH // 10
assert contract_balance() == 3 * ETH // 10
assert bounty(3)[1] == ZERO and bounty(3)[4] is False
ok("双悬赏并行：结算 4 不影响 3，余额对账正确")

def count(name):
    return sum(1 for l in all_logs if type(l).__name__ == name)

assert count("BountyPublished") == 4
assert count("BountyClaimed") == 2
assert count("BountyConfirmed") == 2
assert count("BountyCancelled") == 1
ok("事件计数正确：4 发布 / 2 认领 / 2 确认 / 1 取消")

print(f"\nALL PASS: {passed}/{passed}")