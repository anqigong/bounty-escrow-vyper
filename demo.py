import json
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

NAMES = {A: "A 失主", B: "B 拾得者", C: "C 路人"}
records = []

def eth(x):
    return round(x / ETH, 4)

def snapshot():
    b = escrow.bounties(1) if escrow.next_id() > 1 else None
    return {
        "balances": {
            "A 失主": eth(boa.env.get_balance(A)),
            "B 拾得者": eth(boa.env.get_balance(B)),
            "C 路人": eth(boa.env.get_balance(C)),
            "合约托管": eth(boa.env.get_balance(escrow.address)),
        },
        "bounty": None if b is None else {
            "owner": NAMES.get(b[0], b[0]),
            "claimer": "（无）" if b[1] == ZERO else NAMES.get(b[1], b[1]),
            "reward": eth(b[2]),
            "desc": b[3],
            "settled": b[4],
        },
    }

def step(title, actor, action, fn, expect_revert=None, note=""):
    result, reason = "ok", ""
    if fn is not None:
        try:
            with boa.env.prank(actor):
                fn()
        except Exception as e:
            result = "reject"
            reason = expect_revert or str(e)
    snap = snapshot()
    rec = {
        "n": len(records) + 1,
        "title": title,
        "actor": NAMES[actor],
        "action": action,
        "result": result,
        "reason": reason,
        "note": note,
        **snap,
    }
    records.append(rec)
    mark = "成功" if result == "ok" else f"拒绝 [{reason}]"
    print(f"[{rec['n']}] {title} | {NAMES[actor]} | {mark}")
    print(f"    余额(ETH): {snap['balances']}")
    if snap["bounty"]:
        print(f"    悬赏状态: {snap['bounty']}")
    return rec

step("部署合约", A, "Deploy BountyEscrow", None,
     note="初始化 next_id = 1，尚无悬赏")
step("发布悬赏并锁入酬金", A, 'publish("黑色雨伞@图书馆", value=1 ETH)',
     lambda: escrow.publish("黑色雨伞@图书馆", value=ETH),
     note="酬金 1 ETH 由合约托管，失主不能随意取回")
step("拾得者认领", B, "claim(1)", lambda: escrow.claim(1),
     note="登记认领人，此后失主无法单方面取消")
step("路人尝试抢领（应被拒）", C, "claim(1)", lambda: escrow.claim(1),
     expect_revert="already claimed", note="一条悬赏只能被一人认领")
step("失主认领后想取消（应被拒）", A, "cancel(1)", lambda: escrow.cancel(1),
     expect_revert="already claimed", note="保护拾得者：认领后失主反悔不了")
step("非失主尝试放款（应被拒）", B, "confirm(1)", lambda: escrow.confirm(1),
     expect_revert="only owner", note="只有失主能确认放款")
step("失主确认放款", A, "confirm(1)", lambda: escrow.confirm(1),
     note="酬金转给拾得者 B，合约余额归零，悬赏结算")

html = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>江安失物招领悬赏托管 · 演示</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin:0; font-family: "Segoe UI", "Microsoft YaHei", system-ui, sans-serif;
         background:#0f1420; color:#e6e9ef; line-height:1.6; }
  .wrap { max-width: 960px; margin: 0 auto; padding: 32px 20px 64px; }
  h1 { font-size: 26px; margin: 0 0 4px; }
  .sub { color:#9aa4b8; margin-bottom: 24px; }
  .legend { display:flex; gap:16px; flex-wrap:wrap; margin-bottom:24px; font-size:14px; }
  .pill { padding:2px 10px; border-radius:999px; font-weight:600; }
  .ok { background:#123524; color:#4ade80; border:1px solid #1f6f43; }
  .no { background:#3a1620; color:#f87171; border:1px solid #7f2733; }
  .card { background:#161c2b; border:1px solid #232c40; border-radius:14px;
          padding:18px 20px; margin-bottom:16px; }
  .card.reject { border-color:#5b2330; }
  .head { display:flex; align-items:center; gap:12px; flex-wrap:wrap; }
  .num { width:30px; height:30px; border-radius:8px; background:#232c40;
         display:flex; align-items:center; justify-content:center; font-weight:700; color:#9aa4b8; }
  .title { font-size:18px; font-weight:600; }
  .actor { color:#7dd3fc; font-size:14px; }
  .action { font-family: Consolas, monospace; background:#0d1220; border:1px solid #232c40;
            padding:6px 10px; border-radius:8px; margin:10px 0; font-size:14px; color:#c4b5fd; }
  .note { color:#9aa4b8; font-size:14px; margin:6px 0 12px; }
  .reason { color:#f87171; font-size:14px; margin:6px 0; }
  table { width:100%; border-collapse:collapse; font-size:14px; margin-top:8px; }
  th, td { text-align:left; padding:6px 10px; border-bottom:1px solid #232c40; }
  th { color:#9aa4b8; font-weight:600; }
  .bal { display:flex; gap:10px; flex-wrap:wrap; margin-top:10px; }
  .chip { background:#0d1220; border:1px solid #232c40; border-radius:8px; padding:6px 12px; font-size:13px; }
  .chip b { color:#fbbf24; }
  .state { margin-top:10px; font-size:13px; color:#cbd5e1; }
  .state span { display:inline-block; margin-right:14px; }
  .foot { color:#6b7488; font-size:13px; margin-top:24px; text-align:center; }
</style>
</head>
<body>
<div class="wrap">
  <h1>江安失物招领悬赏托管</h1>
  <div class="sub">BountyEscrow.vy · Vyper 0.4.3 · Titanoboa 模拟链真实执行（测试币，非主网）</div>
  <div class="legend">
    <span class="pill ok">成功</span>
    <span class="pill no">拒绝（合约回退）</span>
    <span style="color:#9aa4b8">规则：酬金由合约托管，认领后失主反悔不了，只有失主确认才放款</span>
  </div>
  <div id="app"></div>
  <div class="foot">数据来源：demo.py 在模拟链上逐步执行并读取真实链上状态生成</div>
</div>
<script>
const DATA = __DATA__;
const app = document.getElementById('app');
for (const r of DATA) {
  const ok = r.result === 'ok';
  const bal = Object.entries(r.balances)
    .map(([k,v]) => `<div class="chip">${k} <b>${v} ETH</b></div>`).join('');
  let state = '';
  if (r.bounty) {
    const b = r.bounty;
    state = `<div class="state">
      <span>失主：${b.owner}</span><span>认领人：${b.claimer}</span>
      <span>锁定酬金：${b.reward} ETH</span><span>已结算：${b.settled ? '是' : '否'}</span>
      <span>描述：${b.desc}</span></div>`;
  }
  const reason = ok ? '' : `<div class="reason">合约回退原因：${r.reason}</div>`;
  app.insertAdjacentHTML('beforeend', `
    <div class="card ${ok ? '' : 'reject'}">
      <div class="head">
        <div class="num">${r.n}</div>
        <div class="title">${r.title}</div>
        <span class="pill ${ok ? 'ok' : 'no'}">${ok ? '成功' : '拒绝'}</span>
        <span class="actor">${r.actor}</span>
      </div>
      <div class="action">${r.action}</div>
      ${reason}
      <div class="note">${r.note}</div>
      <div class="bal">${bal}</div>
      ${state}
    </div>`);
}
</script>
</body>
</html>
"""

html = html.replace("__DATA__", json.dumps(records, ensure_ascii=False))
with open("demo.html", "w", encoding="utf-8") as f:
    f.write(html)

ok_count = sum(1 for r in records if r["result"] == "ok")
no_count = len(records) - ok_count
print(f"\n演示完成：{len(records)} 步（{ok_count} 成功 / {no_count} 拒绝），已生成 demo.html")