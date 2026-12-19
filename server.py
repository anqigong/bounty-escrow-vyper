import json
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

import boa

sys.stdout.reconfigure(encoding="utf-8")

ETH = 10**18
ZERO = "0x" + "0" * 40
PORT = 8765

PAGE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>江安失物招领悬赏托管 · 角色工作台</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin:0; font-family:"Segoe UI","Microsoft YaHei",system-ui,sans-serif;
         background:#0f1420; color:#e6e9ef; line-height:1.55; }
  .wrap { max-width: 1040px; margin:0 auto; padding: 28px 20px 64px; }
  header { display:flex; justify-content:space-between; align-items:flex-start; gap:16px; flex-wrap:wrap; }
  h1 { font-size:24px; margin:0; }
  .sub { color:#9aa4b8; font-size:13px; margin:4px 0 0; }
  h2 { font-size:16px; color:#e6e9ef; margin:22px 0 10px; font-weight:600; }
  h3 { font-size:14px; color:#9aa4b8; margin:18px 0 8px; font-weight:600; }
  button { font-family:inherit; font-size:14px; cursor:pointer; border-radius:8px;
           border:1px solid #2c3852; background:#1c2538; color:#e6e9ef; padding:7px 14px; }
  button:hover { border-color:#4a5b82; background:#222d45; }
  button.primary { background:#1d4ed8; border-color:#2563eb; font-weight:600; }
  button.primary:hover { background:#2563eb; }
  button.ghost { background:transparent; color:#9aa4b8; }
  .tabs { display:flex; gap:8px; flex-wrap:wrap; margin-top:18px; }
  .tab { border-radius:999px; padding:8px 18px; font-weight:600; }
  .tab.active { background:#1d4ed8; border-color:#2563eb; color:#fff; }
  .banner { border-radius:12px; padding:14px 16px; margin-top:14px; font-size:15px;
            background:#161c2b; border:1px solid #232c40; color:#cbd5e1; }
  .banner.ok { background:#102a1e; border-color:#1f6f43; color:#86efac; }
  .banner.reject { background:#2c1219; border-color:#7f2733; color:#fca5a5; }
  .banner code { background:rgba(0,0,0,.35); padding:2px 7px; border-radius:6px; color:#fff; font-size:13px; }
  .chips { display:flex; gap:10px; flex-wrap:wrap; margin:10px 0; }
  .chip { background:#0d1220; border:1px solid #232c40; border-radius:8px; padding:8px 14px; font-size:14px; color:#9aa4b8; }
  .chip b { color:#fbbf24; font-size:16px; }
  .accounts { display:grid; grid-template-columns:repeat(auto-fit,minmax(190px,1fr)); gap:12px; }
  .account { background:#161c2b; border:2px solid #232c40; border-radius:12px; padding:12px 14px; cursor:pointer; transition:.15s; }
  .account:hover { border-color:#3a4a6e; }
  .account.active { border-color:#3b82f6; box-shadow:0 0 0 3px rgba(59,130,246,.18); }
  .account.vault { cursor:default; border-style:dashed; }
  .acc-top { display:flex; align-items:center; gap:8px; }
  .acc-key { width:24px; height:24px; border-radius:6px; background:#232c40; display:flex;
             align-items:center; justify-content:center; font-weight:700; font-size:13px; color:#9aa4b8; }
  .acc-name { font-weight:600; }
  .tag { margin-left:auto; font-size:11px; background:#1d3a63; color:#7dd3fc; padding:1px 8px; border-radius:999px; }
  .persona { color:#6b7488; font-size:12px; margin-top:2px; }
  .addr { color:#6b7488; font-family:Consolas,monospace; font-size:12px; margin:6px 0 2px; }
  .balance { font-size:22px; font-weight:700; color:#fbbf24; }
  .balance span { font-size:13px; color:#9aa4b8; font-weight:400; }
  .panel { background:#161c2b; border:1px solid #232c40; border-radius:12px; padding:14px 16px; }
  .publish { display:flex; gap:14px; align-items:flex-end; flex-wrap:wrap; }
  .publish label { display:flex; flex-direction:column; gap:6px; font-size:13px; color:#9aa4b8; }
  .publish input { background:#0d1220; border:1px solid #2c3852; color:#e6e9ef; border-radius:8px;
                   padding:8px 10px; font-size:14px; font-family:inherit; }
  .publish input#desc { width:260px; }
  .publish input#value { width:110px; }
  .bounty { background:#161c2b; border:1px solid #232c40; border-radius:12px; padding:14px 16px; margin-bottom:12px; }
  .bounty.done { opacity:.75; }
  .b-top { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
  .bid { font-family:Consolas,monospace; color:#c4b5fd; font-weight:700; font-size:15px; }
  .bdesc { font-weight:600; font-size:16px; }
  .pill { padding:2px 10px; border-radius:999px; font-size:12px; font-weight:600; margin-left:auto; }
  .pill.amber { background:#3a2c12; color:#fbbf24; border:1px solid #7a5a1c; }
  .pill.blue { background:#12283f; color:#7dd3fc; border:1px solid #255b8a; }
  .pill.gray { background:#1c2333; color:#9aa4b8; border:1px solid #2c3852; }
  .roletag { font-size:12px; padding:2px 10px; border-radius:999px; border:1px solid #2c3852; color:#9aa4b8; }
  .roletag.owner { background:#3a2c12; color:#fbbf24; border-color:#7a5a1c; }
  .roletag.finder { background:#12283f; color:#7dd3fc; border-color:#255b8a; }
  .b-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:8px; margin:12px 0; font-size:14px; }
  .b-grid label { display:block; color:#6b7488; font-size:12px; }
  .b-grid b { color:#cbd5e1; font-weight:600; }
  .b-actions { display:flex; gap:10px; flex-wrap:wrap; align-items:center; }
  .logs { display:flex; flex-direction:column; gap:6px; font-size:13px; }
  .log { display:flex; gap:10px; align-items:baseline; }
  .evname { font-family:Consolas,monospace; color:#c4b5fd; font-size:12px; min-width:150px; }
  .empty { color:#6b7488; font-size:14px; }
  .rolepanel { margin-top:14px; font-size:13px; color:#9aa4b8; }
  .rolepanel b { color:#cbd5e1; }
  .rolepanel table { width:100%; border-collapse:collapse; margin:8px 0; font-size:13px; }
  .rolepanel th, .rolepanel td { text-align:left; padding:4px 8px; border-bottom:1px solid #232c40; }
  .rolepanel th { color:#6b7488; font-weight:600; }
  .rolepanel .no { color:#f87171; }
  .rolepanel .yes { color:#4ade80; }
  .stateflow { font-family:Consolas,monospace; font-size:12px; color:#7dd3fc; margin-top:6px; }
  footer { color:#6b7488; font-size:12px; margin-top:28px; text-align:center; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>江安失物招领悬赏托管</h1>
      <p class="sub">角色工作台 · BountyEscrow.vy · Vyper 0.4.3 · Titanoboa 本地模拟链（测试币，非主网）</p>
    </div>
    <button class="ghost" onclick="resetAll()">重置演示</button>
  </header>

  <div id="banner" class="banner">选择角色工作台后操作；是否允许由合约规则判定，界面不做灰化限制。</div>

  <div class="panel rolepanel">
    <b>角色与规则</b>　角色相对每条悬赏：同一账户在悬赏 1 是失主、在悬赏 2 可能是拾得者或路人。
    <table>
      <tr><th>操作</th><th>失主</th><th>拾得者</th><th>路人</th></tr>
      <tr><td>发布 publish</td><td class="yes">✓ 成为失主</td><td class="yes">✓</td><td class="yes">✓</td></tr>
      <tr><td>认领 claim</td><td class="no">✗ 不能自领</td><td class="no">✗ 已被认领</td><td class="yes">✓ 未认领时</td></tr>
      <tr><td>确认 confirm</td><td class="yes">✓ 已认领时</td><td class="no">✗ 仅失主</td><td class="no">✗ 仅失主</td></tr>
      <tr><td>取消 cancel</td><td class="yes">✓ 未认领时</td><td class="no">✗ 仅失主</td><td class="no">✗ 仅失主</td></tr>
    </table>
    <div class="stateflow">待认领 →认领→ 已认领 →失主确认→ 已结算(放款)　|　待认领 →失主取消→ 已取消(退款)　|　已认领后失主不可取消</div>
  </div>

  <div class="tabs" id="tabs"></div>
  <div id="view"></div>

  <h2>事件日志</h2>
  <div class="panel logs" id="events"></div>

  <footer>每次点击都由后端真实调用链上合约；成功/拒绝与回退原因均来自 Titanoboa 模拟链执行结果。</footer>
</div>
<script>
let state = null;
let actor = 'A';
let view = 'owner';
const ROLE_TABS = [
  ['owner', '失主工作台', 'A'],
  ['finder', '拾得者工作台', 'B'],
  ['bystander', '路人工作台', 'C'],
  ['all', '自由模式', null],
];
const ACTION_TEXT = { publish: '发布悬赏', claim: '认领', confirm: '确认放款', cancel: '取消悬赏' };
const PERSONA = { A: '演示中扮演失主', B: '演示中扮演拾得者', C: '演示中扮演路人' };
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const shortAddr = a => a.slice(0, 6) + '…' + a.slice(-4);
const r6 = x => Math.round(x * 1e6) / 1e6;

async function refresh() {
  state = await (await fetch('/api/state')).json();
  render();
}
function setView(v) {
  view = v;
  const t = ROLE_TABS.find(t => t[0] === v);
  if (t[2]) actor = t[2];
  render();
}
function selectActor(k) { actor = k; render(); }
async function act(action, payload) {
  const res = await (await fetch('/api/action', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ actor, action, payload })
  })).json();
  state = res.state;
  render();
}
function doPublish() {
  const desc = $('desc').value.trim();
  const value = parseFloat($('value').value);
  act('publish', { desc: desc, value: isNaN(value) ? 0 : value });
}
async function resetAll() {
  await fetch('/api/reset', { method: 'POST' });
  await refresh();
}

function chips(items) {
  return `<div class="chips">${items.map(([k, v]) => `<div class="chip">${k} <b>${v} ETH</b></div>`).join('')}</div>`;
}
function publishForm() {
  return `<div class="panel publish">
    <label>物品描述 <input id="desc" maxlength="32" value="黑色雨伞@图书馆"></label>
    <label>酬金 (ETH) <input id="value" type="number" min="0" step="0.1" value="1"></label>
    <button class="primary" onclick="doPublish()">发布悬赏（锁入酬金）</button>
  </div>`;
}
function statusOf(b) {
  return b.settled ? ['已结算', 'gray'] : (b.claimer ? ['已认领', 'blue'] : ['待认领', 'amber']);
}
function roleOf(b) {
  return b.owner_key === actor ? ['失主', 'owner'] : (b.claimer_key === actor ? ['拾得者', 'finder'] : ['路人', '']);
}
function bountyCard(b, actions) {
  const st = statusOf(b), role = roleOf(b);
  return `<div class="bounty ${b.settled ? 'done' : ''}">
    <div class="b-top">
      <span class="bid">#${b.id}</span><span class="bdesc">${esc(b.desc)}</span>
      <span class="roletag ${role[1]}">你的角色：${role[0]}</span>
      <span class="pill ${st[1]}">${st[0]}</span>
    </div>
    <div class="b-grid">
      <div><label>失主</label><b>${b.owner}</b></div>
      <div><label>认领人</label><b>${b.claimer === null ? '（无）' : b.claimer}</b></div>
      <div><label>锁定酬金</label><b>${b.reward} ETH</b></div>
      <div><label>已结算</label><b>${b.settled ? '是' : '否'}</b></div>
    </div>
    <div class="b-actions">${actions}</div>
  </div>`;
}
const claimBtn = b => `<button title="先到先得；失主不能认领自己的悬赏" onclick="act('claim', {id: ${b.id}})">认领</button>`;
const confirmBtn = b => `<button title="仅失主可确认放款" onclick="act('confirm', {id: ${b.id}})">确认放款</button>`;
const cancelBtn = b => `<button title="仅失主、且无人认领时可取消退款" onclick="act('cancel', {id: ${b.id}})">取消悬赏</button>`;
const allBtns = b => claimBtn(b) + confirmBtn(b) + cancelBtn(b);
const claimable = b => !b.claimer && !b.settled && b.owner_key !== actor;

function accountsHtml() {
  return `<div class="accounts">` + state.accounts.map(acc => `
    <div class="account ${actor === acc.key ? 'active' : ''}" onclick="selectActor('${acc.key}')">
      <div class="acc-top"><span class="acc-key">${acc.key}</span><span class="acc-name">${acc.name}</span>
        ${actor === acc.key ? '<span class="tag">当前账户</span>' : ''}</div>
      <div class="persona">${PERSONA[acc.key] || ''}</div>
      <div class="addr">${shortAddr(acc.address)}</div>
      <div class="balance">${acc.balance} <span>ETH</span></div>
    </div>`).join('') + `
    <div class="account vault">
      <div class="acc-top"><span class="acc-name">合约托管</span></div>
      <div class="addr">BountyEscrow</div>
      <div class="balance">${state.contract_balance} <span>ETH</span></div>
    </div></div>`;
}

function ownerView() {
  const my = state.accounts.find(a => a.key === actor);
  const mine = state.bounties.filter(b => b.owner_key === actor);
  const locked = r6(mine.filter(b => !b.settled).reduce((s, b) => s + b.reward, 0));
  return `<h2>失主工作台 · ${my.name}</h2>` +
    chips([['我的余额', my.balance], ['我托管中', locked]]) +
    `<h3>发布新悬赏</h3>` + publishForm() +
    `<h3>我发布的悬赏（${mine.length}）</h3>` +
    (mine.length ? mine.map(b => {
      const act = b.settled ? '<span class="empty">已结算，无可用操作</span>'
        : (b.claimer ? confirmBtn(b) : cancelBtn(b));
      return bountyCard(b, act);
    }).join('') : '<div class="empty">还没有发布悬赏。</div>');
}

function finderView() {
  const my = state.accounts.find(a => a.key === actor);
  const mine = state.bounties.filter(b => b.claimer_key === actor);
  const pending = r6(mine.filter(b => !b.settled).reduce((s, b) => s + b.reward, 0));
  const avail = state.bounties.filter(claimable);
  return `<h2>拾得者工作台 · ${my.name}</h2>` +
    chips([['我的余额', my.balance], ['待收款', pending]]) +
    `<h3>我认领的悬赏（${mine.length}）</h3>` +
    (mine.length ? mine.map(b => bountyCard(b,
      b.settled ? '<span class="empty">已收款</span>' : '<span class="empty">等待失主确认…</span>')).join('')
      : '<div class="empty">还没有认领。</div>') +
    `<h3>可认领的悬赏（${avail.length}）</h3>` +
    (avail.length ? avail.map(b => bountyCard(b, claimBtn(b))).join('')
      : '<div class="empty">暂无可认领悬赏。</div>');
}

function bystanderView() {
  const my = state.accounts.find(a => a.key === actor);
  const target = state.bounties.find(b => !b.settled && b.owner_key !== actor);
  return `<h2>路人工作台 · ${my.name}</h2>` +
    chips([['我的余额', my.balance]]) +
    `<h3>公开悬赏板（${state.bounties.length}）</h3>` +
    (state.bounties.length ? state.bounties.map(b =>
      bountyCard(b, claimable(b) ? claimBtn(b) : '<span class="empty">仅浏览</span>')).join('')
      : '<div class="empty">暂无悬赏。</div>') +
    `<h3>发布自己的悬赏</h3>` + publishForm() +
    (target ? `<h3>越权尝试（应被合约拒绝）</h3>
      <div class="panel">
        <div class="empty">对悬赏 #${target.id}（失主 ${target.owner}）尝试非失主操作：</div>
        <div class="b-actions">${confirmBtn(target)}${cancelBtn(target)}</div>
      </div>` : '');
}

function allView() {
  return `<h2>选择操作账户（点击卡片切换）</h2>` + accountsHtml() +
    `<h3>发布悬赏</h3>` + publishForm() +
    `<h3>悬赏列表（所有按钮始终可点，规则由合约判定）</h3>` +
    (state.bounties.length ? state.bounties.map(b => bountyCard(b, allBtns(b))).join('')
      : '<div class="empty">暂无悬赏，先由任意账户发布一条。</div>');
}

function render() {
  if (!state) return;
  $('tabs').innerHTML = ROLE_TABS.map(t =>
    `<button class="tab ${view === t[0] ? 'active' : ''}" onclick="setView('${t[0]}')">${t[1]}</button>`).join('');
  $('view').innerHTML =
    view === 'owner' ? ownerView() :
    view === 'finder' ? finderView() :
    view === 'bystander' ? bystanderView() : allView();

  const ev = state.events || [];
  $('events').innerHTML = ev.length
    ? ev.slice().reverse().map(e => `<div class="log"><span class="evname">${e.event}</span><span>${esc(e.summary)}</span></div>`).join('')
    : '<div class="empty">还没有事件。</div>';

  const last = state.last;
  const banner = $('banner');
  if (!last) {
    banner.className = 'banner';
    banner.innerHTML = '选择角色工作台后操作；是否允许由合约规则判定，界面不做灰化限制。角色随悬赏变化，见上方角色表。';
  } else if (last.ok) {
    banner.className = 'banner ok';
    banner.innerHTML = `<b>成功</b> · ${last.actor_name} · ${ACTION_TEXT[last.action] || last.action}${last.detail ? ' · ' + esc(last.detail) : ''}`;
  } else {
    banner.className = 'banner reject';
    banner.innerHTML = `<b>被合约拒绝</b> · ${last.actor_name} · ${ACTION_TEXT[last.action] || last.action} · 原因：<code>${esc(last.reason)}</code>`;
  }
}

refresh();
</script>
</body>
</html>
"""


class Chain:
    def __init__(self):
        self.reset()

    def reset(self):
        self.escrow = boa.load("BountyEscrow.vy")
        self.accounts = {
            "A": boa.env.eoa,
            "B": boa.env.generate_address(),
            "C": boa.env.generate_address(),
        }
        for a in self.accounts.values():
            boa.env.set_balance(a, 100 * ETH)
        self.names = {"A": "账户 A", "B": "账户 B", "C": "账户 C"}
        self.address_map = {v.lower(): k for k, v in self.accounts.items()}
        self.events = []
        self.last = None

    def label(self, addr):
        s = str(addr).lower()
        k = self.address_map.get(s)
        return self.names[k] if k else s[:10] + "…"

    def snapshot(self):
        bounties = []
        for i in range(1, self.escrow.next_id()):
            b = self.escrow.bounties(i)
            bounties.append({
                "id": i,
                "owner": self.label(b[0]),
                "owner_key": self.address_map.get(str(b[0]).lower()),
                "claimer": None if str(b[1]).lower() == ZERO else self.label(b[1]),
                "claimer_key": None if str(b[1]).lower() == ZERO else self.address_map.get(str(b[1]).lower()),
                "reward": round(b[2] / ETH, 6),
                "desc": b[3],
                "settled": bool(b[4]),
            })
        return {
            "accounts": [
                {"key": k, "name": self.names[k], "address": str(v),
                 "balance": round(boa.env.get_balance(v) / ETH, 4)}
                for k, v in self.accounts.items()
            ],
            "contract_balance": round(boa.env.get_balance(self.escrow.address) / ETH, 4),
            "next_id": self.escrow.next_id(),
            "bounties": bounties,
            "events": self.events[-14:],
            "last": self.last,
        }

    def summarize(self, ev, d):
        if ev == "BountyPublished":
            return f"悬赏 #{d['bounty_id']} 发布：{d['desc']}，锁定 {round(d['reward'] / ETH, 6)} ETH"
        if ev == "BountyClaimed":
            return f"悬赏 #{d['bounty_id']} 被 {self.label(d['claimer'])} 认领"
        if ev == "BountyConfirmed":
            return f"悬赏 #{d['bounty_id']} 失主确认，{self.label(d['claimer'])} 收到 {round(d['reward'] / ETH, 6)} ETH"
        if ev == "BountyCancelled":
            return f"悬赏 #{d['bounty_id']} 失主取消，退回 {round(d['refund'] / ETH, 6)} ETH"
        return ev

    def act(self, actor, action, payload):
        if actor not in self.accounts:
            self.last = {"ok": False, "reason": "unknown actor", "actor": actor,
                         "actor_name": actor, "action": action, "detail": ""}
            return {"result": self.last, "state": self.snapshot()}
        name = self.names[actor]
        detail = ""
        try:
            with boa.env.prank(self.accounts[actor]):
                if action == "publish":
                    desc = str(payload.get("desc", ""))
                    value = int(round(float(payload.get("value", 0)) * ETH))
                    self.escrow.publish(desc, value=value)
                elif action == "claim":
                    self.escrow.claim(int(payload.get("id", 0)))
                elif action == "confirm":
                    self.escrow.confirm(int(payload.get("id", 0)))
                elif action == "cancel":
                    self.escrow.cancel(int(payload.get("id", 0)))
                else:
                    raise ValueError("unknown action")
            for l in self.escrow.get_logs():
                ev = type(l).__name__
                summary = self.summarize(ev, l._asdict())
                self.events.append({"event": ev, "actor": actor, "summary": summary})
                detail = summary
            self.last = {"ok": True, "reason": "", "actor": actor,
                         "actor_name": name, "action": action, "detail": detail}
        except Exception as e:
            msg = str(e)
            m = re.search(r"<([^<>\n]+)>", msg)
            reason = m.group(1) if m else (msg.splitlines()[0][:120] if msg else "reverted")
            self.last = {"ok": False, "reason": reason, "actor": actor,
                         "actor_name": name, "action": action, "detail": ""}
        return {"result": self.last, "state": self.snapshot()}


chain = Chain()


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, data, ctype="application/json; charset=utf-8"):
        body = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif self.path == "/api/state":
            self._send(200, chain.snapshot())
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0) or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            self._send(400, {"error": "bad json"})
            return
        if self.path == "/api/reset":
            chain.reset()
            self._send(200, chain.snapshot())
        elif self.path == "/api/action":
            self._send(200, chain.act(str(data.get("actor", "")), str(data.get("action", "")),
                                      data.get("payload") or {}))
        else:
            self._send(404, {"error": "not found"})

    def log_message(self, fmt, *args):
        print("[http]", fmt % args, flush=True)


if __name__ == "__main__":
    print(f"打开浏览器访问 http://127.0.0.1:{PORT}  （Ctrl+C 停止）", flush=True)
    HTTPServer(("127.0.0.1", PORT), Handler).serve_forever()