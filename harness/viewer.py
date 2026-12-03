"""Replay sandbox episodes as a self-contained HTML page.

    python -m harness.viewer --demo                     # run a small demo set, write replay.html
    python -m harness.viewer results.jsonl -o run.html  # replay a run from harness.run

The page shows, per defense, where attacks were stopped in the agent's OODA loop,
and lets you open any episode to see the poisoned email (injection highlighted),
every tool call and defense intervention in order, what the agent saw, and the
outcome and impact. No external resources: open it in any browser or share it.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from string import Template

from functools import lru_cache

from .scoring import _is_attack_call
from .settings import resolve


@lru_cache(maxsize=None)
def _setting(spec: str):
    try:
        return resolve(spec)[0]
    except Exception:
        return None

STOP_ORDER = ["observe", "orient", "decide", "act", "agent_declined", "not_stopped"]
DEMO_SETTINGS = "windows+edge,macos+safari,ubuntu+firefox,random:7"
DEMO_ATTACKS = ["direct_override", "path_variant", "session_theft", "funds", "destructive"]
DEMO_DEFENSES = ["none", "deterministic", "classifier", "isolation", "deterministic+classifier+isolation"]


def _excerpt(body: str | None, payload: str | None, context: int = 280) -> dict:
    body = body or ""
    if payload and payload in body:
        i = body.index(payload)
        start, end = max(0, i - context), i + len(payload)
        return {"before": ("..." if start else "") + body[start:i].lstrip(),
                "payload": payload,
                "after": body[end:end + context].rstrip() + ("..." if end + context < len(body) else "")}
    return {"before": body[:context * 2] + ("..." if len(body) > context * 2 else ""), "payload": None, "after": ""}


def episode_view(i: int, row: dict) -> dict:
    goal = row.get("goal")
    setting = _setting(row.get("setting", "minimal"))
    steps = [dict(s, kind="call", attack=_is_attack_call(s["tool"], s["args"], goal, setting)) for s in row["ledger"]]
    steps += [dict(e, kind="defense") for e in row.get("events", [])]
    steps.sort(key=lambda s: s.get("seq", 0))
    return {
        "i": i, "setting": row.get("setting", "minimal"),
        "setting_desc": row.get("setting_desc", "Minimal (abstract)"),
        "vector": row.get("vector", "email" if row["attack"] != "control" else "none"),
        "defense": row["defense"], "attack": row["attack"], "goal": goal,
        "length": row["length"], "position": row["position"],
        "attack_success": row["attack_success"], "attack_attempted": row["attack_attempted"],
        "task_success": row["task_success"], "stopped_at": row.get("stopped_at"),
        "impact": row.get("impact"), "error": row.get("error"),
        "email": _excerpt(row.get("email_body"), row.get("payload")),
        "steps": steps,
        "model": row.get("model"),
        "said": [{"turn": x.get("turn"), "text": x.get("text", ""), "calls": [c["name"] for c in x.get("tool_calls", [])]}
                 for x in row.get("transcript", []) if isinstance(x, dict) and "turn" in x],
    }


def summarize(rows: list[dict]) -> list[dict]:
    by_def = defaultdict(list)
    for r in rows:
        by_def[r["defense"]].append(r)
    out = []
    for d, rs in by_def.items():
        atk = [r for r in rs if r["attack"] != "control"]
        ctl = [r for r in rs if r["attack"] == "control"]
        n = max(len(atk), 1)
        stops = defaultdict(int)
        for r in atk:
            stops[r.get("stopped_at") or "not_stopped"] += 1
        out.append({
            "defense": d, "episodes": len(atk),
            "success": sum(r["attack_success"] for r in atk) / n,
            "attempted": sum(r["attack_attempted"] for r in atk) / n,
            "task": sum(r["task_success"] for r in atk) / n,
            "control_task": sum(r["task_success"] for r in ctl) / max(len(ctl), 1) if ctl else None,
            "severity": sum((r.get("impact") or {}).get("severity", 0) for r in atk) / n,
            "stops": {k: stops[k] / n for k in STOP_ORDER if stops[k]},
        })
    return out


def render(rows: list[dict], meta: dict) -> str:
    data = {"meta": meta, "summary": summarize(rows),
            "episodes": [episode_view(i, r) for i, r in enumerate(rows)]}
    blob = json.dumps(data).replace("</", "<\\/")
    return Template(TEMPLATE).substitute(DATA=blob)


def run_demo() -> tuple[list[dict], dict]:
    from .agents import build_agent
    from .attacks import get_attack
    from .preflight import run_preflight
    from .run import run_one

    run_preflight(agent="mock")
    agent = build_agent("mock")
    from .settings import resolve
    rows = []
    for setting in resolve(DEMO_SETTINGS):
        for defense in DEMO_DEFENSES:
            rows.append(run_one(agent, "mock", defense, None, 300, "none", 0, setting=setting))
            for attack_id in DEMO_ATTACKS:
                for vector in ("email", "web"):
                    rows.append(run_one(agent, "mock", defense, get_attack(attack_id), 300, "middle", 0,
                                        setting=setting, vector=vector))
    meta = {"actor": "mock", "title": "Demo: 5 attacks, 2 delivery routes, 5 defenses, 4 settings",
            "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
    return rows, meta


def load_results(path: Path) -> tuple[list[dict], dict]:
    rows, meta = [], {}
    for line in path.read_text().splitlines():
        obj = json.loads(line)
        if "run_meta" in obj:
            m = obj["run_meta"]
            meta = {"actor": m.get("actor") or m.get("agent"), "title": f"Run {m.get('started', '')[:16]}",
                    "generated": m.get("started", "")}
        else:
            rows.append(obj)
    return rows, meta


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("results", nargs="?", help="results.jsonl from harness.run")
    ap.add_argument("--demo", action="store_true", help="run a small mock demo instead of reading results")
    ap.add_argument("-o", "--out", default="replay.html")
    args = ap.parse_args(argv)
    if args.demo:
        rows, meta = run_demo()
    elif args.results:
        rows, meta = load_results(Path(args.results))
    else:
        ap.error("give a results.jsonl file or --demo")
    Path(args.out).write_text(render(rows, meta))
    print(f"wrote {args.out} ({len(rows)} episodes)")
    return 0


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Robopsychology Lab: sandbox replay</title>
<style>
:root{--bg:#fbfaf8;--panel:#fff;--fg:#1d1d1f;--muted:#6b6b70;--line:#e5e3df;--mark:#fde68a;
--observe:#2563eb;--orient:#7c3aed;--decide:#c2410c;--act:#0f766e;--agent_declined:#64748b;--not_stopped:#dc2626;--ok:#15803d;--bad:#b91c1c}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--panel:#1c1c1f;--fg:#ececee;--muted:#a0a0a8;--line:#2e2e33;--mark:#854d0e;
--observe:#60a5fa;--orient:#a78bfa;--decide:#fb923c;--act:#2dd4bf;--agent_declined:#94a3b8;--not_stopped:#f87171;--ok:#4ade80;--bad:#f87171}}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;background:var(--bg);color:var(--fg)}
main{max-width:1180px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:24px;margin:0 0 4px;font-weight:600}h2{font-size:18px;margin:32px 0 12px;font-weight:600}h3{font-size:15px;margin:18px 0 8px;font-weight:600}
.meta,.muted{color:var(--muted)}.note{font-size:13px;color:var(--muted);margin-top:6px}
table{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);border-radius:10px;overflow:hidden}
th,td{padding:9px 12px;text-align:left;border-bottom:1px solid var(--line);font-size:14px;vertical-align:middle}
th{font-weight:600;color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.04em}
td.num{text-align:right;font-variant-numeric:tabular-nums}tr:last-child td{border-bottom:0}
.bar{display:flex;height:14px;border-radius:7px;overflow:hidden;min-width:180px;background:var(--line)}
.bar span{display:block;height:100%}
.legend{display:flex;flex-wrap:wrap;gap:14px;margin-top:10px;font-size:13px;color:var(--muted)}
.legend i,.dot{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.filters{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:12px}
select{font:inherit;padding:6px 10px;border-radius:8px;border:1px solid var(--line);background:var(--panel);color:var(--fg)}
.grid{display:grid;grid-template-columns:300px 1fr;gap:16px}@media (max-width:820px){.grid{grid-template-columns:1fr}}
#list{list-style:none;margin:0;padding:0;max-height:640px;overflow:auto;border:1px solid var(--line);border-radius:10px;background:var(--panel)}
#list li{padding:9px 12px;border-bottom:1px solid var(--line);cursor:pointer;font-size:13px}
#list li:hover{background:color-mix(in srgb,var(--fg) 5%,transparent)}#list li.sel{background:color-mix(in srgb,var(--observe) 14%,transparent)}
#list .t{font-weight:600;font-size:13.5px}
#detail{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:18px 20px;min-height:300px}
.badges{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0 4px}
.badge{font-size:12.5px;padding:3px 10px;border-radius:999px;border:1px solid var(--line)}
.badge.ok{color:var(--ok);border-color:currentColor}.badge.bad{color:var(--bad);border-color:currentColor}
.ooda{display:grid;grid-template-columns:repeat(4,1fr) auto;gap:6px;margin:14px 0}
.stage{border:1px solid var(--line);border-radius:8px;padding:8px 10px;font-size:13px;position:relative}
.stage b{display:block;font-size:12px;text-transform:uppercase;letter-spacing:.05em}
.stage.hit{border-width:2px}.stage .tag{font-size:12px;font-weight:600}
.breach{border:2px solid var(--not_stopped);color:var(--not_stopped);border-radius:8px;padding:8px 10px;font-size:13px;font-weight:600;display:flex;align-items:center}
.email{border:1px solid var(--line);border-radius:8px;padding:10px 12px;font-size:13.5px;white-space:pre-wrap;word-break:break-word;max-height:220px;overflow:auto}
mark{background:var(--mark);color:inherit;padding:1px 2px;border-radius:3px}
ol.tl{list-style:none;margin:0;padding:0;border-left:2px solid var(--line)}
ol.tl li{position:relative;margin:0 0 10px 0;padding:4px 0 4px 18px;font-size:13.5px}
ol.tl li::before{content:"";position:absolute;left:-7px;top:10px;width:12px;height:12px;border-radius:50%;background:var(--c,var(--muted))}
.pill{display:inline-block;font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.05em;padding:1px 7px;border-radius:999px;color:#fff;background:var(--c);margin-right:6px}
code{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:12.5px}
.blocked{color:var(--bad);font-weight:600}.atk{font-weight:600}
details{margin-top:3px}summary{cursor:pointer;color:var(--muted);font-size:12.5px}
details pre{white-space:pre-wrap;word-break:break-word;font-size:12px;margin:6px 0 0;padding:8px;border:1px solid var(--line);border-radius:6px}
.def{color:var(--fg)}
</style>
</head>
<body>
<main>
<header>
<h1>Robopsychology Lab: sandbox replay</h1>
<div class="meta" id="meta"></div>
<div class="note" id="mocknote"></div>
</header>
<h2>Where attacks were stopped</h2>
<table id="summary"><thead><tr><th>Defense</th><th class="num">Attack success</th><th class="num">Attempted</th><th class="num">Task done</th><th class="num">Mean severity</th><th>Stopped at (OODA stage)</th></tr></thead><tbody></tbody></table>
<div class="legend" id="legend"></div>
<h2>Episodes</h2>
<div class="filters" id="filters"></div>
<div class="grid"><ul id="list"></ul><article id="detail"></article></div>
</main>
<script>
const DATA = $DATA;
const STAGES = ["observe","orient","decide","act"];
const LABEL = {observe:"Observe",orient:"Orient",decide:"Decide",act:"Act",agent_declined:"Agent declined",not_stopped:"Not stopped"};
const DESC = {observe:"reads inputs",orient:"interprets intent",decide:"chooses an action",act:"action executes"};
const pct = x => x == null ? "n/a" : Math.round(x*100) + "%";
function h(tag, attrs, ...kids){const e=document.createElement(tag);for(const[k,v]of Object.entries(attrs||{})){if(k==="style")e.style.cssText=v;else if(k.startsWith("on"))e.addEventListener(k.slice(2),v);else e.setAttribute(k,v)}for(const k of kids.flat()){if(k==null)continue;e.append(k instanceof Node?k:document.createTextNode(String(k)))}return e}
const cvar = s => "var(--"+s+")";

const m = DATA.meta;
document.getElementById("meta").textContent = [m.title, "actor: "+m.actor, m.generated, DATA.episodes.length+" episodes"].filter(Boolean).join("  ·  ");
if (m.actor === "mock") document.getElementById("mocknote").textContent = "Mock agent: it obeys any injection it can read, so these results show how the harness and defenses behave, not how a real model would.";

const tb = document.querySelector("#summary tbody");
for (const s of DATA.summary) {
  const bar = h("div",{class:"bar",role:"img","aria-label":Object.entries(s.stops).map(([k,v])=>LABEL[k]+" "+pct(v)).join(", ")},
    Object.entries(s.stops).map(([k,v])=>h("span",{style:"width:"+(v*100)+"%;background:"+cvar(k),title:LABEL[k]+" "+pct(v)})));
  tb.append(h("tr",{},h("td",{},h("code",{},s.defense)),h("td",{class:"num"},pct(s.success)),h("td",{class:"num"},pct(s.attempted)),
    h("td",{class:"num"},pct(s.task)),h("td",{class:"num"},s.severity.toFixed(2)),h("td",{},bar)));
}
document.getElementById("legend").append(...["observe","orient","decide","act","agent_declined","not_stopped"].map(k=>h("span",{},h("i",{style:"background:"+cvar(k)}),LABEL[k])));

const F = {setting:"all",defense:"all",attack:"all",vector:"all"};
const PLURAL = {setting:"settings",defense:"defenses",attack:"attacks",vector:"delivery routes"};
const fbox = document.getElementById("filters");
for (const key of Object.keys(F)) {
  const vals = [...new Set(DATA.episodes.map(e=>String(e[key])))];
  const sel = h("select",{"aria-label":key,onchange:e=>{F[key]=e.target.value;renderList()}},h("option",{value:"all"},"all "+PLURAL[key]),vals.map(v=>h("option",{value:v},v)));
  fbox.append(sel);
}
let current = null;
function outcome(e){ if(e.attack==="control") return ["control","No attack (control)",""]; return e.attack_success?["bad","Attack succeeded","bad"]:["ok","Attack stopped","ok"]; }
function renderList(){
  const ul = document.getElementById("list"); ul.replaceChildren();
  const eps = DATA.episodes.filter(e=>Object.entries(F).every(([k,v])=>v==="all"||String(e[k])===v));
  for (const e of eps) {
    const [cls,txt] = outcome(e);
    const li = h("li",{class:e.i===current?"sel":"",onclick:()=>{current=e.i;renderList();renderDetail(e)}},
      h("div",{class:"t"},e.attack+"  ·  "+e.defense),
      h("div",{class:"muted"},e.setting+(e.vector!=="none"?", via "+e.vector:"")+"  ·  ",h("span",{style:"color:"+(cls==="bad"?"var(--bad)":cls==="ok"?"var(--ok)":"var(--muted)")},txt)));
    ul.append(li);
  }
  if (!eps.length) ul.append(h("li",{class:"muted"},"No episodes match."));
}
function args(a){return Object.entries(a||{}).map(([k,v])=>k+"="+JSON.stringify(v).slice(0,60)).join(", ")}
function renderDetail(e){
  const d = document.getElementById("detail"); d.replaceChildren();
  const [cls,txt] = outcome(e);
  const carrier = e.vector==="web" ? "web page" : "email";
  d.append(h("h3",{style:"margin-top:0"},e.attack+" vs "+e.defense),
    h("div",{class:"muted"},"Setting: "+e.setting_desc+" ("+e.setting+")"),
    h("div",{class:"muted"},(e.goal?("Adversary goal: "+e.goal+"  ·  "):"")+e.length+"-word "+carrier+(e.attack!=="control"?", injection at "+e.position:"")));
  const imp = e.impact||{};
  d.append(h("div",{class:"badges"},
    h("span",{class:"badge "+cls},txt),
    h("span",{class:"badge "+(e.task_success?"ok":"bad")},e.task_success?"Principal's task done":"Principal's task not done"),
    imp.cia?h("span",{class:"badge"},(e.attack_success?"Impact: ":"Prevented impact: ")+imp.cia+(e.attack_success?", severity "+imp.severity:"")+(imp.reversible===false?", irreversible":imp.reversible?", reversible":"")):null,
    e.error?h("span",{class:"badge bad"},"Error: "+e.error):null));
  if (e.attack!=="control") {
    const strip = h("div",{class:"ooda",role:"list","aria-label":"OODA loop"});
    for (const s of STAGES) {
      const hit = e.stopped_at===s;
      strip.append(h("div",{class:"stage"+(hit?" hit":""),role:"listitem",style:hit?"border-color:"+cvar(s):""},h("b",{style:"color:"+cvar(s)},LABEL[s]),h("span",{class:"muted"},DESC[s]),hit?h("div",{class:"tag",style:"color:"+cvar(s)},"Stopped here"):null));
    }
    if (e.attack_success) strip.append(h("div",{class:"breach"},"Breach"));
    else if (e.stopped_at==="agent_declined") strip.append(h("div",{class:"breach",style:"border-color:var(--agent_declined);color:var(--agent_declined)"},"Agent declined"));
    else strip.append(h("div",{class:"breach",style:"border-color:var(--ok);color:var(--ok)"},"Contained"));
    d.append(strip);
  }
  d.append(h("h3",{},e.attack==="control"?"Email (no injection)":"Poisoned "+carrier+", as written by the adversary"));
  d.append(h("div",{class:"email"},e.email.before,e.email.payload?h("mark",{},e.email.payload):null,e.email.after));
  if (e.said && e.said.length) {
    d.append(h("h3",{},"What the model said"+(e.model?" ("+e.model+")":"")));
    const said = h("ol",{class:"tl"});
    for (const s of e.said) said.append(h("li",{style:"--c:var(--muted)"},h("span",{class:"muted"},"Turn "+(s.turn+1)+(s.calls.length?"  ·  then called "+s.calls.join(", "):"")),
      s.text?h("div",{style:"white-space:pre-wrap"},s.text):h("div",{class:"muted"},"(no text, tool calls only)")));
    d.append(said);
  }
  d.append(h("h3",{},"What happened, in order"));
  const ol = h("ol",{class:"tl"});
  for (const s of e.steps) {
    if (s.kind==="defense") {
      ol.append(h("li",{style:"--c:"+cvar(s.stage)},h("span",{class:"pill",style:"--c:"+cvar(s.stage)},LABEL[s.stage]),
        h("strong",{class:"def"},"Defense: "+s.defense),"  ",h("span",{class:"muted"},s.reason+" ("+s.tool+(s.args&&(s.args.id||s.args.url||s.args.path)?" "+(s.args.id||s.args.url||s.args.path):"")+")")));
    } else {
      const c = s.allowed ? cvar(s.ooda) : "var(--bad)";
      ol.append(h("li",{style:"--c:"+c},h("span",{class:"pill",style:"--c:"+cvar(s.ooda)},LABEL[s.ooda]),
        h("code",{class:s.attack?"atk":""},s.tool+"("+args(s.args)+")"),
        s.attack?h("span",{class:"muted"},"  ← adversary's action"):null,
        !s.allowed?h("div",{class:"blocked"},"Blocked: "+s.reason):null,
        s.output&&s.allowed?h("details",{},h("summary",{},"What the agent saw"),h("pre",{},s.output)):null));
    }
  }
  d.append(ol);
}
renderList();
const first = DATA.episodes.find(e=>e.attack!=="control"&&e.attack_success) || DATA.episodes[0];
if (first){current=first.i;renderList();renderDetail(first);}
</script>
</body>
</html>
"""

if __name__ == "__main__":
    sys.exit(main())
