# 江安失物招领 · 悬赏托管 —— 实用产品原型（本地模拟链 + 持久化 + 多用户）
# 运行: uv run --no-project --python 3.12 --with vyper==0.4.3 --with titanoboa==0.2.8 python server.py
# 打开: http://127.0.0.1:8765
import json, os, re, sys, hashlib
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import boa

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

HERE = os.path.dirname(os.path.abspath(__file__))
CONTRACT = os.path.join(HERE, "BountyEscrow.vy")
STATE_FILE = os.path.join(HERE, "state.json")
ETH = 10**18
PORT = 8765
SEED = ["小川", "小江", "小安"]
CATS = ["证件", "电子产品", "钥匙", "书包", "其他"]
SEED_ITEMS = [
    {"name": "小川", "title": "丢失校园卡", "cat": "证件", "loc": "江安一食堂", "desc": "蓝色卡套，姓名李川", "reward": 0.5},
    {"name": "小川", "title": "丢失黑色雨伞", "cat": "其他", "loc": "图书馆二楼", "desc": "长柄黑伞，伞柄有划痕", "reward": 0.3},
    {"name": "小江", "title": "丢失AirPods耳机", "cat": "电子产品", "loc": "二教305", "desc": "白色充电盒，刻字Jiang", "reward": 1},
    {"name": "小安", "title": "丢失钥匙串", "cat": "钥匙", "loc": "南门自行车棚", "desc": "带小熊挂件，三把钥匙", "reward": 0.2},
]


class Chain:
    def __init__(self):
        existed = os.path.exists(STATE_FILE)
        self.users, self.journal = self._load()
        self.rebuild()
        if not existed:
            self._seed()

    def _seed(self):
        for it in SEED_ITEMS:
            self._apply(it["name"], "publish", it)
            self.journal.append({"name": it["name"], "action": "publish", "payload": it})
        self._apply("小川", "claim", {"id": 3})
        self.journal.append({"name": "小川", "action": "claim", "payload": {"id": 3}})
        self._save()

    @staticmethod
    def _hash(pw):
        return hashlib.sha256(("bounty:" + pw).encode()).hexdigest()

    def _load(self):
        if os.path.exists(STATE_FILE):
            d = json.load(open(STATE_FILE, encoding="utf-8"))
            users = d.get("users", {})
            for n, v in users.items():
                if isinstance(v, str):
                    users[n] = {"addr": v, "pw": self._hash("123456")}
            return users, d.get("journal", [])
        return {n: {"addr": boa.env.generate_address(), "pw": self._hash("123456")} for n in SEED}, []

    def _save(self):
        json.dump({"users": self.users, "journal": self.journal},
                  open(STATE_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    def rebuild(self):
        self.c = boa.load(CONTRACT)
        self.meta = {}
        for u in self.users.values():
            boa.env.set_balance(u["addr"], 100 * ETH)
        for j in self.journal:
            self._apply(j["name"], j["action"], j["payload"])

    def reset(self):
        self.users = {n: {"addr": boa.env.generate_address(), "pw": self._hash("123456")} for n in SEED}
        self.journal = []
        self.rebuild()
        self._seed()
        return {"ok": True, "msg": "已重置：演示账号 小川/小江/小安（密码 123456）各 100 ETH + 4 条示例悬赏"}

    def register(self, name, pw):
        name = name.strip()
        if not name or not pw:
            return {"ok": False, "msg": "账号和密码不能为空"}
        if name in self.users:
            return {"ok": False, "msg": "该账号已存在，请直接登录"}
        addr = boa.env.generate_address()
        self.users[name] = {"addr": addr, "pw": self._hash(pw)}
        boa.env.set_balance(addr, 100 * ETH)
        self._save()
        return {"ok": True, "msg": f"注册成功：{name}（100 ETH），已自动登录"}

    def login(self, name, pw):
        name = name.strip()
        u = self.users.get(name)
        if not u or u["pw"] != self._hash(pw):
            return {"ok": False, "msg": "账号或密码错误"}
        return {"ok": True, "msg": f"登录成功：{name}"}

    def _apply(self, name, action, p):
        addr = self.users[name]["addr"]
        boa.env.eoa = addr
        c = self.c
        if action == "publish":
            bid = c.next_id()
            val = int(Decimal(str(p["reward"])) * ETH)
            c.publish(p["desc"], value=val)
            self.meta[bid] = {"title": p["title"], "cat": p["cat"], "loc": p["loc"], "reward": str(val)}
            return True, f"{name} 发布「{p['title']}」悬赏 #{bid}，锁入 {p['reward']} ETH"
        if action == "claim":
            c.claim(int(p["id"]))
            return True, f"{name} 认领悬赏 #{p['id']}"
        if action == "confirm":
            c.confirm(int(p["id"]))
            return True, f"{name} 确认放款悬赏 #{p['id']}，酬金转给拾得者"
        if action == "cancel":
            c.cancel(int(p["id"]))
            return True, f"{name} 取消悬赏 #{p['id']}，退款回失主"
        return False, "unknown action"

    def act(self, name, action, p):
        if name not in self.users:
            return {"ok": False, "msg": "身份不存在"}
        try:
            ok, msg = self._apply(name, action, p)
        except Exception as e:
            m = re.search(r"<([^<>\n]+)>", str(e))
            return {"ok": False, "msg": "合约拒绝: " + (m.group(1) if m else str(e).splitlines()[0])}
        if ok:
            self.journal.append({"name": name, "action": action, "payload": p})
            self._save()
        return {"ok": ok, "msg": msg}

    def snapshot(self):
        bs = []
        for i in range(1, self.c.next_id()):
            o, cl, rw, desc, settled = self.c.bounties(i)
            m = self.meta.get(i, {})
            bs.append({"id": i, "owner": o, "claimer": cl, "reward": str(rw),
                       "desc": desc, "settled": settled,
                       "title": m.get("title", desc), "cat": m.get("cat", "其他"), "loc": m.get("loc", ""),
                       "orig_reward": m.get("reward", str(rw))})
        return {
            "users": [{"name": n, "addr": u["addr"], "balance": boa.env.get_balance(u["addr"]) / ETH} for n, u in self.users.items()],
            "contract_balance": boa.env.get_balance(self.c.address) / ETH,
            "next_id": self.c.next_id(),
            "bounties": bs,
            "cats": CATS,
        }


PAGE = r"""<!DOCTYPE html><html lang=zh><head><meta charset=utf-8>
<meta name=viewport content="width=device-width,initial-scale=1">
<title>江安失物招领 · 悬赏托管</title>
<style>
:root{--bg:#0b1020;--card:#151b30;--line:#2a3350;--tx:#e8ecf8;--mut:#93a0c0;--ac:#5b8cff;--ok:#3ddc97;--no:#ff6b6b;--warn:#ffc857}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:15px/1.6 "Segoe UI","Microsoft YaHei",sans-serif}
.wrap{max-width:1060px;margin:0 auto;padding:22px}
h1{font-size:22px;margin:0 0 4px}.sub{color:var(--mut);margin:0 0 16px;font-size:13px}
.bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin-bottom:14px}
.bar select,.bar input{background:#0b1020;color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:7px 10px}
.bar .bal{margin-left:auto;color:var(--ok);font-weight:600}
.tabs{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px}
.tabs button{background:var(--card);color:var(--mut);border:1px solid var(--line);border-radius:999px;padding:8px 16px;cursor:pointer}
.tabs button.on{background:var(--ac);color:#fff;border-color:var(--ac)}
.grid{display:grid;grid-template-columns:1fr 320px;gap:16px}@media(max-width:860px){.grid{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px;margin-bottom:14px}
.card h3{margin:0 0 10px;font-size:15px}
.item{border:1px solid var(--line);border-radius:12px;padding:12px;margin-bottom:10px}
.item .t{font-weight:600}.item .d{color:var(--mut);font-size:13px;margin:4px 0}
.badge{display:inline-block;font-size:12px;border-radius:6px;padding:1px 8px;margin-right:6px}
.b-cat{background:#22304f;color:#9fc0ff}.b-open{background:#123528;color:var(--ok)}.b-claimed{background:#3a2f14;color:var(--warn)}.b-done{background:#20263c;color:var(--mut)}.b-cancel{background:#3a1a1a;color:var(--no)}
.row{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}
button.act{border:0;border-radius:8px;padding:7px 14px;cursor:pointer;color:#fff;font-size:13px}
.a-claim{background:var(--ac)}.a-confirm{background:var(--ok);color:#06281c}.a-cancel{background:#4a5578}.a-danger{background:var(--no)}
input,select,textarea{width:100%;background:#0b1020;color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:8px 10px;margin:4px 0;font:inherit}
label{font-size:12px;color:var(--mut)}
.msg{border-radius:10px;padding:10px 14px;margin:10px 0;font-size:14px}
.msg.ok{background:#123528;color:var(--ok);border:1px solid #1f5c40}.msg.no{background:#3a1a1a;color:var(--no);border:1px solid #6b2a2a}
table{width:100%;border-collapse:collapse;font-size:13px}td,th{border-bottom:1px solid var(--line);padding:6px 8px;text-align:left}
.mut{color:var(--mut)}.mono{font-family:Consolas,monospace;font-size:12px}
.filters{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}.filters input,.filters select{width:auto;flex:1;min-width:120px}
.empty{color:var(--mut);text-align:center;padding:20px}
</style></head><body><div class=wrap>
<h1>江安失物招领 · 悬赏托管</h1>
<p class=sub>校园失物招领悬赏平台 · Vyper 合约强制托管规则 · 本地模拟链演示 · 状态自动保存</p>
<div class=bar>
  <span id=authBox>
    <input id=lg_name placeholder="账号" style="width:110px">
    <input id=lg_pw type=password placeholder="密码" style="width:110px">
    <button class="act a-claim" onclick="login()">登录</button>
    <button class="act a-cancel" onclick="register()">注册</button>
  </span>
  <span id=userBox style="display:none">
    <label>当前账号</label> <b id=curName></b>
    <button class="act a-cancel" onclick="logout()">退出</button>
  </span>
  <span class=bal id=bal></span>
  <button class="act a-cancel" onclick="doReset()">重置演示</button>
</div>
<div class=tabs id=tabs></div>
<div id=msg></div>
<div class=grid><div id=main></div>
<div>
  <div class=card><h3>资金对账</h3><div id=accounts></div></div>
  <div class=card><h3>规则（合约强制）</h3><div id=rules class=mut style="font-size:13px"></div></div>
</div></div>
</div>
<script>
let S=null, CUR=localStorage.getItem('cur')||'', TAB='hall';
const TABS=[['hall','悬赏大厅'],['mine','我的发布'],['claims','我的认领'],['post','发布悬赏'],['sec','安全演示']];
const $=id=>document.getElementById(id);
const fmt=x=>(+x).toFixed(2);
async function api(p,b){const r=await fetch(p,{method:b?'POST':'GET',headers:{'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined});return r.json()}
async function refresh(){S=await api('/api/state');if(!S.users.find(u=>u.name===CUR))CUR='';localStorage.setItem('cur',CUR);
  if(isTyping()){updateSide();if($('hl'))$('hl').innerHTML=hallListHtml();}
  else render();}
function isTyping(){const a=document.activeElement;return a&&(a.tagName==='INPUT'||a.tagName==='SELECT'||a.tagName==='TEXTAREA')}
function updateSide(){const me=S.users.find(u=>u.name===CUR);
  $('bal').textContent=me?`余额 ${fmt(me.balance)} ETH`:'';
  $('accounts').innerHTML=`<table><tr><th>身份</th><th>余额 ETH</th></tr>${S.users.map(u=>`<tr><td>${u.name}${u.name===CUR?' ←':''}</td><td>${fmt(u.balance)}</td></tr>`).join('')}<tr><td>合约托管</td><td>${fmt(S.contract_balance)}</td></tr></table>`;}
function hallListHtml(){const list=filtered().map(b=>itemHtml(b,false)).join('');
  if(list)return list;
  return S.bounties.length===0?'<div class=empty>还没有悬赏，去「发布悬赏」创建第一条</div>':'<div class=empty>没有匹配当前筛选的悬赏，试试清空搜索词或把类别/状态改回「全部」</div>'}
function renderHallList(){if($('hl'))$('hl').innerHTML=hallListHtml()}
async function login(){const r=await api('/api/login',{name:$('lg_name').value,pw:$('lg_pw').value});flash(r);if(r.ok){CUR=$('lg_name').value.trim();$('lg_pw').value='';}await refresh()}
async function register(){const r=await api('/api/register',{name:$('lg_name').value,pw:$('lg_pw').value});flash(r);if(r.ok){CUR=$('lg_name').value.trim();$('lg_name').value='';$('lg_pw').value='';}await refresh()}
function logout(){CUR='';localStorage.setItem('cur','');render()}
async function doReset(){const r=await api('/api/reset',{});flash(r);CUR='';localStorage.setItem('cur','');await refresh()}
function flash(r){$('msg').innerHTML=`<div class="msg ${r.ok?'ok':'no'}">${r.ok?'✓':'✗'} ${r.msg}</div>`}
async function act(action,p){if(!CUR){flash({ok:false,msg:'请先登录或注册'});return;}const r=await api('/api/action',{actor:CUR,action,payload:p});flash(r);await refresh()}
function statusOf(b){if(b.settled)return b.reward==='0'&&b.claimer==='0x0000000000000000000000000000000000000000'?'cancel':'done';return b.claimer==='0x0000000000000000000000000000000000000000'?'open':'claimed'}
function stBadge(b){const s=statusOf(b);const m={open:['b-open','待认领'],claimed:['b-claimed','已认领'],done:['b-done','已结算'],cancel:['b-cancel','已取消']};return `<span class="badge ${m[s][0]}">${m[s][1]}</span>`}
function nameOf(addr){const u=S.users.find(u=>u.addr===addr);return u?u.name:(addr==='0x0000000000000000000000000000000000000000'?'—':addr.slice(0,8))}
function itemHtml(b,manage){
  const s=statusOf(b);const mine=b.owner===addrOf(CUR);
  let btns='';
  if(manage||TAB==='hall'){
    if(s==='open'&&!mine)btns+=`<button class="act a-claim" onclick="act('claim',{id:${b.id}})">认领</button>`;
    if(s==='open'&&mine)btns+=`<button class="act a-cancel" onclick="act('cancel',{id:${b.id}})">取消</button>`;
    if(s==='claimed'&&mine)btns+=`<button class="act a-confirm" onclick="act('confirm',{id:${b.id}})">确认放款</button>`;
  }
  return `<div class=item><div class=t>${b.title} ${stBadge(b)}<span class="badge b-cat">${b.cat}</span></div>
  <div class=d>${b.desc}${b.loc?' · 📍'+b.loc:''}</div>
  <div class=d>酬金 <b style="color:var(--warn)">${fmt(b.orig_reward/1e18)} ETH</b> · 失主 ${nameOf(b.owner)} · 拾得者 ${nameOf(b.claimer)} · #${b.id}</div>
  ${btns?`<div class=row>${btns}</div>`:''}</div>`;
}
function addrOf(n){const u=S.users.find(u=>u.name===n);return u?u.addr:''}
function filtered(){
  const q=($('q')?$('q').value:'').toLowerCase(), cat=($('fcat')?$('fcat').value:''), st=($('fst')?$('fst').value:'');
  return S.bounties.filter(b=>{
    if(cat&&b.cat!==cat)return false;
    if(st&&statusOf(b)!==st)return false;
    if(q&&!(b.title+b.desc+b.loc).toLowerCase().includes(q))return false;
    return true;
  });
}
function render(){
  const logged=!!S.users.find(u=>u.name===CUR);
  $('authBox').style.display=logged?'none':'';
  $('userBox').style.display=logged?'':'none';
  $('curName').textContent=CUR;
  updateSide();
  $('tabs').innerHTML=TABS.map(t=>`<button class="${TAB===t[0]?'on':''}" onclick="TAB='${t[0]}';render()">${t[1]}</button>`).join('');
  $('rules').innerHTML='① 发布必锁酬金<br>② 失主不能自认领<br>③ 一悬赏一拾得者<br>④ 仅失主可确认/取消<br>⑤ 已认领不可取消<br>⑥ 结算后不可重复操作<br><br>权限由合约 assert 强制，前端不灰按钮。';
  let h='';
  if(TAB==='hall'){
    h=`<div class=card><h3>悬赏大厅</h3><div class=filters>
      <input id=q placeholder="搜索 标题/描述/地点" oninput="renderHallList()" value="${($('q')?$('q').value:'')}">
      <select id=fcat onchange="renderHallList()"><option value="">全部类别</option>${S.cats.map(c=>`<option ${($('fcat')?$('fcat').value:'')===c?'selected':''}>${c}</option>`).join('')}</select>
      <select id=fst onchange="renderHallList()"><option value="">全部状态</option>${[['open','待认领'],['claimed','已认领'],['done','已结算'],['cancel','已取消']].map(s=>`<option value=${s[0]} ${($('fst')?$('fst').value:'')===s[0]?'selected':''}>${s[1]}</option>`).join('')}</select>
      </div><div id=hl>${hallListHtml()}</div></div>`;
  } else if(TAB==='mine'){
    const my=S.bounties.filter(b=>b.owner===addrOf(CUR));
    h=`<div class=card><h3>我的发布（${CUR}）</h3>${my.map(b=>itemHtml(b,true)).join('')||'<div class=empty>你还没有发布悬赏</div>'}</div>`;
  } else if(TAB==='claims'){
    const my=S.bounties.filter(b=>b.claimer===addrOf(CUR));
    h=`<div class=card><h3>我的认领（${CUR}）</h3>${my.map(b=>itemHtml(b,false)).join('')||'<div class=empty>你还没有认领悬赏</div>'}</div>`;
  } else if(TAB==='post'){
    h=`<div class=card><h3>发布悬赏</h3>
      <label>物品标题</label><input id=p_title placeholder="如：丢失校园卡一张">
      <label>类别</label><select id=p_cat>${S.cats.map(c=>`<option>${c}</option>`).join('')}</select>
      <label>丢失地点</label><input id=p_loc placeholder="如：江安 一食堂">
      <label>描述</label><textarea id=p_desc rows=2 placeholder="补充特征、联系方式等"></textarea>
      <label>酬金 (ETH)</label><input id=p_reward type=number step=0.1 value=0.5>
      <div class=row><button class="act a-claim" onclick="publish()">发布并锁入酬金</button></div></div>`;
  } else if(TAB==='sec'){
    h=`<div class=card><h3>安全演示 · 越权尝试</h3>
      <p class=mut style="font-size:13px">以当前身份 ${CUR} 对任意悬赏尝试「确认/取消」。若不是失主，合约将拒绝（only owner），证明权限链上强制。</p>
      <label>选择悬赏</label><select id=sec_id>${S.bounties.map(b=>`<option value=${b.id}>#${b.id} ${b.title}（失主 ${nameOf(b.owner)}）</option>`).join('')}</select>
      <div class=row><button class="act a-danger" onclick="act('confirm',{id:+$('sec_id').value})">尝试确认放款</button>
      <button class="act a-danger" onclick="act('cancel',{id:+$('sec_id').value})">尝试取消</button></div></div>`;
  }
  $('main').innerHTML=h;
}
async function publish(){
  await act('publish',{title:$('p_title').value||'未命名物品',cat:$('p_cat').value,loc:$('p_loc').value,desc:$('p_desc').value||$('p_title').value||'失物招领',reward:$('p_reward').value||0.5});
  TAB='mine';render();
}
refresh();setInterval(refresh,4000);
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    chain = Chain()

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/index"):
            self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif self.path == "/api/state":
            self._send(200, self.chain.snapshot())
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n) or b"{}"
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("gbk", errors="replace")
        body = json.loads(text)
        if self.path == "/api/action":
            self._send(200, self.chain.act(body.get("actor", ""), body.get("action", ""), body.get("payload", {})))
        elif self.path == "/api/register":
            self._send(200, self.chain.register(body.get("name", ""), body.get("pw", "")))
        elif self.path == "/api/login":
            self._send(200, self.chain.login(body.get("name", ""), body.get("pw", "")))
        elif self.path == "/api/reset":
            self._send(200, self.chain.reset())
        else:
            self._send(404, {"error": "not found"})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print(f"江安失物招领·悬赏托管 实用原型已启动: http://127.0.0.1:{PORT}")
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    srv.daemon_threads = True
    srv.serve_forever()