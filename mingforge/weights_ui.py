from __future__ import annotations
import argparse
import ipaddress
import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .download_jobs import control_download, list_download_jobs, start_download
from .model_catalog import list_models, load_registry, search_updated_models

_MAX_BODY = 64 * 1024
_JOB_ACTION = re.compile(r"^/api/jobs/([0-9a-f]{32})/(pause|resume|stop|cancel)$")
HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Aetherion · Weights Manager</title><style>
:root{color-scheme:dark;--bg:#0b1020;--panel:#131c31;--line:#283653;--muted:#9aabc5;--text:#edf3ff;--accent:#7dd3fc;--good:#86efac;--warn:#fbbf24}
*{box-sizing:border-box}body{margin:0;background:radial-gradient(ellipse at top,#172746 0,#0b1020 55%);color:var(--text);font:15px/1.5 system-ui,sans-serif}
main{max-width:1120px;margin:0 auto;padding:36px 22px 64px}.eyebrow{color:var(--accent);letter-spacing:.16em;text-transform:uppercase;font-size:12px;font-weight:700}
h1{font-size:clamp(30px,5vw,48px);line-height:1.05;margin:10px 0}h2{font-size:20px;margin:0 0 16px}.sub{color:var(--muted);max-width:720px}
.grid{display:grid;grid-template-columns:1.15fr .85fr;gap:18px;margin-top:26px}.panel{background:rgba(19,28,49,.94);border:1px solid var(--line);border-radius:16px;padding:20px;min-width:0}.wide{grid-column:1/-1}
.row{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.field{display:flex;flex-direction:column;gap:5px;flex:1;min-width:130px}
label{font-size:12px;color:var(--muted)}input,select,textarea{background:#0b1427;border:1px solid var(--line);border-radius:8px;color:var(--text);padding:10px;min-width:0;width:100%;font:inherit}
button{border:1px solid #3a597a;border-radius:9px;padding:9px 13px;background:#183552;color:var(--text);font-weight:650;cursor:pointer}button:hover{border-color:var(--accent)}button:disabled{opacity:.45;cursor:not-allowed}.secondary{background:#111c30}.danger{border-color:#854b55;background:#351b29}
.item{border-top:1px solid var(--line);padding:14px 0}.item:first-child{border-top:0}.item strong{display:block}.meta{font-size:12px;color:var(--muted);overflow-wrap:anywhere}
.tag{display:inline-block;border:1px solid var(--line);border-radius:99px;padding:2px 8px;margin:4px 5px 0 0;font-size:11px;color:var(--muted)}.notice{color:var(--warn);min-height:22px;margin:10px 0}.empty{color:var(--muted);padding:12px 0}
@media(max-width:760px){.grid{grid-template-columns:1fr}.wide{grid-column:auto}main{padding:25px 14px}}
</style></head><body><main>
<div class="eyebrow">Local-first model operations</div><h1>Aetherion Weights Manager</h1>
<p class="sub">Browse the curated model catalog, discover recently updated candidates, and manage isolated download jobs. Discovery never promotes or downloads an unreviewed model.</p>
<div id="notice" class="notice" role="status" aria-live="polite"></div><div class="grid">
<section class="panel"><h2>Curated catalog</h2><div id="catalog"><div class="empty">Loading catalog…</div></div></section>
<section class="panel"><h2>Fetch options</h2><form id="fetch-form">
<div class="field"><label for="model">Registered model</label><select id="model" required></select></div>
<div class="field"><label for="revision">Revision (optional commit, tag or branch)</label><input id="revision" maxlength="160" autocomplete="off"></div>
<div class="field"><label for="include">Include patterns (one per line)</label><textarea id="include" rows="2" placeholder="*.safetensors"></textarea></div>
<div class="field"><label for="exclude">Exclude patterns (one per line)</label><textarea id="exclude" rows="2" placeholder="*.bin"></textarea></div>
<p class="meta">Only catalog IDs can be fetched. Check model licenses and requirements before downloading.</p><label><input id="license_ack" type="checkbox" style="width:auto"> I reviewed and accept the selected model license terms (required for restricted models).</label><button type="submit">Start managed fetch</button></form></section>
<section class="panel wide"><div class="row"><h2 style="margin:0;flex:1">Updated-weight discovery</h2><button id="search" class="secondary" type="button">Search updated weights</button></div>
<div class="row" style="margin:14px 0"><div class="field"><label for="query">Hub search term</label><input id="query" placeholder="image editing"></div>
<div class="field" style="max-width:150px"><label for="days">Updated within (days)</label><input id="days" type="number" min="1" max="365" value="30"></div>
<div class="field" style="max-width:120px"><label for="limit">Result limit</label><input id="limit" type="number" min="1" max="100" value="20"></div></div>
<div id="discovery" class="empty">Discovery is opt-in. Search results are candidates only.</div></section>
<section class="panel wide"><div class="row"><h2 style="margin:0;flex:1">Download jobs</h2><button id="refresh" class="secondary" type="button">Refresh status</button></div><div id="jobs"><div class="empty">Loading jobs…</div></div></section>
</div></main><script>
const $=id=>document.getElementById(id);
function notice(message){$("notice").textContent=message||""}
async function api(path,options={}){const response=await fetch(path,{...options,headers:{"Content-Type":"application/json",...(options.headers||{})}});const data=await response.json().catch(()=>({error:"Invalid server response"}));if(!response.ok)throw new Error(data.error||("HTTP "+response.status));return data}
function node(tag,cls,text){const el=document.createElement(tag);if(cls)el.className=cls;if(text!==undefined)el.textContent=text;return el}
function tags(parent,values){(values||[]).forEach(value=>parent.append(node("span","tag",String(value))))}
async function loadCatalog(){const data=await api("/api/models");$("catalog").replaceChildren();$("model").replaceChildren();data.models.forEach(m=>{const option=node("option","",(m.name||m.id)+" · "+m.id);option.value=m.id;$("model").append(option);const item=node("div","item");item.append(node("strong","",m.name||m.id),node("div","meta",m.repo_id||""),node("div","meta","License: "+(m.license||"Review model card")));tags(item,[m.task,m.id]);const link=node("a","meta","Model source");link.href=m.source_url;link.target="_blank";link.rel="noopener noreferrer";item.append(link);$("catalog").append(item)});if(!data.models.length)$("catalog").append(node("div","empty","No registered models found."))}
async function loadJobs(){const data=await api("/api/jobs");const root=$("jobs");root.replaceChildren();if(!data.jobs.length){root.append(node("div","empty","No managed downloads yet."));return}data.jobs.forEach(job=>{const item=node("div","item");item.append(node("strong","",job.model_id+" · "+job.state),node("div","meta","Job "+job.job_id+" · PID "+(job.pid??"—")));if(job.resolved_revision)item.append(node("div","meta","Revision "+job.resolved_revision));if(job.error)item.append(node("div","meta",job.error));const controls=node("div","row");const actions={running:["pause","stop","cancel"],paused:["resume","stop","cancel"],stopped:["resume","cancel"]}[job.state]||[];actions.forEach(action=>{const button=node("button",action==="cancel"?"danger":"secondary",action[0].toUpperCase()+action.slice(1));button.type="button";button.addEventListener("click",async()=>{button.disabled=true;try{await api("/api/jobs/"+job.job_id+"/"+action,{method:"POST",body:"{}"});notice("Job "+action+" requested.");await loadJobs()}catch(e){notice(e.message);button.disabled=false}});controls.append(button)});item.append(controls);root.append(item)})}
$("fetch-form").addEventListener("submit",async event=>{event.preventDefault();notice("Starting managed download…");try{const lines=id=>$(id).value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);const result=await api("/api/fetch",{method:"POST",body:JSON.stringify({model_id:$("model").value,revision:$("revision").value.trim()||null,include:lines("include"),exclude:lines("exclude"),license_acknowledged:$("license_ack").checked})});notice("Download job "+result.job.job_id+" started.");await loadJobs()}catch(e){notice(e.message)}});
$("search").addEventListener("click",async()=>{notice("Searching Hugging Face model metadata…");$("discovery").replaceChildren(node("div","empty","Searching…"));try{const params=new URLSearchParams({days:$("days").value,limit:$("limit").value,query:$("query").value});const data=await api("/api/search?"+params);const root=$("discovery");root.replaceChildren();if(!data.results.length)root.append(node("div","empty","No matching updated candidates."));data.results.forEach(m=>{const item=node("div","item");item.append(node("strong","",m.repo_id),node("div","meta","Updated: "+(m.last_modified||"unknown")+" · "+(m.pipeline_tag||"image model")));tags(item,m.tags);item.append(node("div","meta",m.already_registered?"Already in curated catalog":"Discovery only — review before registry promotion"));const link=node("a","meta","Review model card");link.href=m.url;link.target="_blank";link.rel="noopener noreferrer";item.append(link);root.append(item)});notice(data.results.length+" discovery candidate(s). Nothing was added or downloaded.")}catch(e){notice(e.message);$("discovery").replaceChildren(node("div","empty","Search failed."))}});
$("refresh").addEventListener("click",()=>loadJobs().then(()=>notice("Job status refreshed.")).catch(e=>notice(e.message)));
loadCatalog().then(()=>notice("Catalog loaded.")).catch(e=>notice(e.message));loadJobs().catch(e=>notice(e.message));
setInterval(()=>loadJobs().catch(()=>{}),5000);
</script></body></html>"""


class WeightsHandler(BaseHTTPRequestHandler):
    server_version = "AetherionWeights/1.0"

    def log_message(self, _format: str, *args: object) -> None:
        return

    def _send(self, status: int, payload: object, content_type: str = "application/json; charset=utf-8") -> None:
        body = payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self) -> dict:
        raw_length = self.headers.get("Content-Length", "")
        if not raw_length.isdigit() or int(raw_length) > _MAX_BODY:
            raise ValueError("Request body is missing or too large")
        if self.headers.get_content_type() != "application/json":
            raise ValueError("Content-Type must be application/json")
        payload = json.loads(self.rfile.read(int(raw_length)))
        if not isinstance(payload, dict):
            raise ValueError("JSON body must be an object")
        return payload

    def _same_origin(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return True
        parsed = urlsplit(origin)
        return parsed.scheme == "http" and parsed.netloc == self.headers.get("Host")

    def do_GET(self) -> None:
        path = urlsplit(self.path)
        if path.path == "/":
            self._send(200, HTML, "text/html; charset=utf-8")
            return
        try:
            if path.path == "/api/models":
                self._send(200, {"models": list_models()})
            elif path.path == "/api/jobs":
                self._send(200, {"jobs": list_download_jobs()})
            elif path.path == "/api/search":
                query = parse_qs(path.query)
                days = int(query.get("days", ["30"])[0])
                limit = int(query.get("limit", ["20"])[0])
                term = query.get("query", [""])[0].strip() or None
                self._send(200, {"results": search_updated_models(term, days=days, limit=limit)})
            else:
                self._send(404, {"error": "Not found"})
        except (ValueError, TypeError, RuntimeError) as exc:
            self._send(400, {"error": str(exc)})

    def do_POST(self) -> None:
        if not self._same_origin():
            self._send(403, {"error": "Cross-origin requests are not allowed"})
            return
        try:
            payload = self._body()
            if self.path == "/api/fetch":
                model_id = payload.get("model_id")
                revision = payload.get("revision")
                include = payload.get("include", [])
                exclude = payload.get("exclude", [])
                if not isinstance(model_id, str) or not model_id:
                    raise ValueError("model_id must be a registered catalog ID")
                if model_id not in load_registry():
                    raise ValueError("Unknown model ID; fetches require a curated registry entry")
                if revision is not None and (not isinstance(revision, str) or len(revision) > 160):
                    raise ValueError("revision must be a string of at most 160 characters")
                for label, patterns in (("include", include), ("exclude", exclude)):
                    if not isinstance(patterns, list) or len(patterns) > 50 or not all(
                        isinstance(item, str) and item and len(item) <= 240 for item in patterns
                    ):
                        raise ValueError(label + " must be a list of at most 50 non-empty patterns")
                job = start_download(model_id, revision=revision, allow_patterns=include, ignore_patterns=exclude, license_acknowledged=payload.get("license_acknowledged") is True)
                self._send(202, {"job": job})
                return
            match = _JOB_ACTION.fullmatch(self.path)
            if match:
                job = control_download(match.group(1), match.group(2))
                self._send(200, {"job": job})
                return
            self._send(404, {"error": "Not found"})
        except PermissionError as exc:
            self._send(403, {"error": str(exc)})
        except FileNotFoundError as exc:
            self._send(404, {"error": str(exc)})
        except (ValueError, json.JSONDecodeError) as exc:
            self._send(400, {"error": str(exc)})
        except RuntimeError as exc:
            self._send(409, {"error": str(exc)})


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    try:
        address = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ValueError("host must be a literal loopback IP address") from exc
    if not address.is_loopback:
        raise ValueError("The weights manager binds to loopback only; remote access is disabled")
    if not 0 <= port <= 65535:
        raise ValueError("port must be between 0 and 65535")
    server = ThreadingHTTPServer((host, port), WeightsHandler)
    print("Aetherion Weights Manager: http://" + host + ":" + str(server.server_address[1]))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local Aetherion model weights manager")
    parser.add_argument("--host", default="127.0.0.1", help="loopback IP only (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    serve(args.host, args.port)


if __name__ == "__main__":
    main()
