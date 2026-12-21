#!/usr/bin/env python3
"""Catálogo de skills oficiais da OpenAI.

Uso:
  python3 scripts/catalog.py update [--no-fetch]   baixa os repositórios, varre as skills e atualiza data/skills.json
  python3 scripts/catalog.py build  [--allow-missing]  gera o index.html a partir de src/template.html e data/skills.json
  python3 scripts/catalog.py check                  mostra o que falta revisar (resumos, áreas, descrições alteradas)

Requisitos: Python 3.9+ e git. Nenhuma biblioteca externa.
"""
import argparse
import collections
import datetime
import json
import os
import re
import subprocess
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, ".cache")
CONFIG = os.path.join(ROOT, "config", "sources.json")
AREAS = os.path.join(ROOT, "config", "areas.json")
DATA = os.path.join(ROOT, "data", "skills.json")
REPORT = os.path.join(ROOT, "data", "report.json")
TEMPLATE = os.path.join(ROOT, "src", "template.html")
OUTPUT = os.path.join(ROOT, "index.html")

SCRIPT_EXT = {".py", ".sh", ".bash", ".js", ".mjs", ".cjs", ".ts", ".rb", ".r", ".R", ".ps1"}
TEXT_EXT = SCRIPT_EXT | {".md", ".txt", ".json", ".toml", ".yaml", ".yml", ".html", ""}
SHELL_BLOCK = re.compile(r"```(?:bash|sh|shell|zsh|console|shellscript)\b", re.I)
CODE = re.compile(r"```[^\n]*\n(.*?)```|`([^`\n]+)`", re.S)
PKG = [
    (r"\bpip3?\s+install\s+([^\n`|&;#]+)", "pip"),
    (r"\buv\s+(?:pip\s+install|add|tool\s+install)\s+([^\n`|&;#]+)", "uv"),
    (r"\bpipx\s+install\s+([^\n`|&;#]+)", "pipx"),
    (r"\bconda\s+install\s+([^\n`|&;#]+)", "conda"),
    (r"\b(?:npm\s+(?:i|install|add)|pnpm\s+(?:add|install)|yarn\s+add|bun\s+add)\s+([^\n`|&;#]+)", "npm"),
    (r"\b(?:npx|bunx|pnpm\s+dlx)\s+(?:-y\s+|--yes\s+)?([@\w./-]+)", "npx"),
    (r"\buvx\s+([@\w./=-]+)", "uvx"),
    (r"\bbrew\s+install\s+([^\n`|&;#]+)", "brew"),
    (r"\bapt(?:-get)?\s+install\s+([^\n`|&;#]+)", "apt"),
    (r"\bcargo\s+install\s+([^\n`|&;#]+)", "cargo"),
    (r"\bgem\s+install\s+([^\n`|&;#]+)", "gem"),
    (r"\bgo\s+install\s+([^\n`|&;#]+)", "go"),
    (r"install\.packages\(([^)]+)\)", "R"),
]
STOP = {"npx", "requirements.txt", "the", "a", "an", "and", "or", "to", "it", "its", "this", "that", "unless",
        "not", "only", "told", "with", "for", "if", "then", "your", "you", "package", "packages", "dependencies",
        "deps", "them", "first", "locally", "globally", "via", "from", "in", "on"}
OKTOK = re.compile(r"^@?[A-Za-z0-9][\w.\-/@\[\]=<>~^:,]*$")


def log(msg):
    print(msg, file=sys.stderr)


# ---------- git ----------

def repo_dir(slug):
    return os.path.join(CACHE, slug.replace("/", "__"))


def fetch(slug, do_fetch, seen, sparse=False):
    """Clona (ou atualiza) um repositório público do GitHub em .cache/."""
    d = repo_dir(slug)
    if slug in seen:
        return d
    seen.add(slug)
    url = f"https://github.com/{slug}.git"
    if not os.path.isdir(os.path.join(d, ".git")):
        os.makedirs(CACHE, exist_ok=True)
        log(f"clonando {slug}")
        options = ["--filter=blob:none", "--sparse"] if sparse else []
        subprocess.run(["git", "clone", "-q", "--depth", "1", *options, url, d], check=True)
    elif do_fetch:
        log(f"atualizando {slug}")
        subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "1", "origin"], check=True)
        subprocess.run(["git", "-C", d, "reset", "-q", "--hard", "FETCH_HEAD"], check=True)
    return d


def slug_from_url(url):
    p = urllib.parse.urlparse(url)
    parts = p.path.strip("/").removesuffix(".git").split("/")
    return "/".join(parts[:2]) if p.netloc == "github.com" and len(parts) >= 2 else None


# ---------- parsing ----------

def frontmatter(path):
    text = open(path, encoding="utf-8", errors="ignore").read()
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    if not m:
        return {}
    block = m.group(1)
    out = {}
    for key in ("name","description","author","deprecated","outdated","legacy","status"):
        match = re.search(r"(?m)^"+key+r":[ \t]*([^\n]*(?:\n(?:[ \t]+[^\n]*|(?=\n)))*)",block)
        if not match:
            continue
        raw = re.sub(r"^[>|][-+]?\n", "", match[1]).strip()
        if raw.startswith('"') and raw.endswith('"'):
            try:
                raw = json.loads(" ".join(raw.splitlines()))
            except ValueError:
                raw = raw[1:-1]
        elif raw.startswith("'") and raw.endswith("'"):
            raw = raw[1:-1].replace("''","'")
        out[key] = raw
    if not out.get("author"):
        nested = re.search(r"(?m)^metadata:\s*\n(?:[ \t][^\n]*\n)*?[ \t]+author:[ \t]*(.+)$",block)
        if nested:
            out["author"] = nested[1].strip().strip(chr(34)+chr(39))
    return out


def author_of(obj):
    a = obj.get("author") if isinstance(obj, dict) else None
    if isinstance(a, dict):
        return a.get("name") or "", a.get("email") or ""
    if isinstance(a, str):
        return a, ""
    return "", ""


def classification(author):
    if not author:
        return "unknown"
    parts = [a.strip().lower() for a in re.split(r"\s*(?:[/&+;]| and | e | with | x )\s*", author, flags=re.I)]
    official = [a in {"openai", "openai codex", "openai fde", "openai inc.", "openai, inc."} for a in parts]
    return ("openai" if all(official) else "joint") if any(official) else "partner"


def load_json(path, default=None):
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return default


def skill_dirs(base, rel):
    root = os.path.normpath(os.path.join(base, rel))
    found = []
    for dp, dn, fn in os.walk(root):
        dn[:] = [x for x in sorted(dn) if x not in (".git", "node_modules")]
        if "SKILL.md" in fn:
            found.append(os.path.relpath(dp, base))
    return sorted(found)


# ---------- discovery ----------

def lifecycle(meta, notice=""):
    """Exige um aviso explícito sobre o item ou repositório, sem estimar pela idade."""
    for field, label in (("outdated", "outdated"), ("deprecated", "legacy"), ("legacy", "legacy")):
        if str(meta.get(field, "")).lower() == "true" or str(meta.get("status", "")).lower() == field:
            return label
    match = re.search(r"(?im)^\s*(?:[>#* ]*)this repository (?:is|has been) (?:now )?(deprecated|archived|outdated|no longer maintained)\b", notice)
    if match:
        return "outdated" if match[1].lower()=="outdated" else "legacy"
    return ""


def discover(cfg, do_fetch):
    seen, locs, audit = set(), {}, {}
    def register(slug, prefix, plugin, market=None, parent=None, meta=None, collection=False):
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+", slug):
            sys.exit("Origem inválida")
        base = fetch(slug, do_fetch, seen)
        prefix = os.path.normpath(prefix)
        if os.path.isabs(prefix) or ".." in prefix.split(os.sep):
            sys.exit("Caminho inválido em " + slug)
        dest = os.path.normpath(os.path.join(base, prefix))
        if not os.path.isdir(dest) or os.path.realpath(dest) != dest:
            sys.exit("Pasta inválida: " + dest)
        owner, repo = slug.split("/")
        manifest = load_json(os.path.join(dest, ".codex-plugin", "plugin.json"), {})
        if not market and not collection:
            plugin = manifest.get("name") or plugin
        who = author_of(meta)[0] or author_of(manifest)[0]
        developer = manifest.get("interface", {}).get("developerName", "")
        plugin_status = lifecycle(meta or {}) or lifecycle(manifest)
        author = re.sub(r"<[^>]+>", "", who).strip()
        if "@" in author:
            author = ""
        kind = classification(author)
        roots = manifest.get("skills") or "skills"
        if isinstance(roots, str):
            roots = [roots]
        dirs = [prefix] if collection else [os.path.normpath(os.path.join(prefix, r)) for r in roots]
        key = slug + ":" + prefix
        if key not in audit:
            audit[key] = {"plugin": plugin, "arquivos": 0, "marketplaces": []}
        if market:
            audit[key]["marketplaces"].append(market)
        for directory in dirs:
            if os.path.commonpath([dest, os.path.realpath(os.path.join(base,directory))]) != dest:
                sys.exit("Pasta de skills inválida em " + key)
            for sd in skill_dirs(base, directory):
                if "fixtures" in sd.split("/") or os.path.islink(os.path.join(base,sd,"SKILL.md")):
                    continue
                identity = (slug, sd)
                if identity in locs:
                    if market and market not in locs[identity]["markets"]:
                        locs[identity]["markets"].append(market)
                    continue
                audit[key]["arquivos"] += 1
                locs[identity] = dict(o=owner,r=repo,path=sd,p=plugin,m=market,mr=parent,
                    au=author,co=kind=="joint",kind=kind,developer=developer,markets=[market] if market else [],
                    _base=base,_plugin_dir=prefix if not collection else sd, _plugin_status=plugin_status)
    for slug in cfg["marketplaces"]:
        base = fetch(slug, do_fetch, seen)
        if slug=="openai/skills":
            for group in sorted(os.listdir(os.path.join(base,"skills"))):
                if os.path.isdir(os.path.join(base,"skills",group)):
                    register(slug,"skills/"+group,group,collection=True)
            continue
        covered = set()
        for file in (cfg["manifests"] if slug=="openai/plugins" else ["marketplace.json"]):
            market = load_json(os.path.join(base,".agents","plugins",file))
            if not market:
                sys.exit("Manifesto ausente: "+file)
            for item in market["plugins"]:
                src = item["source"]
                if isinstance(src,str):
                    src={"source":"local","path":src}
                path = os.path.normpath(src.get("path","."))
                if src["source"]=="local":
                    target=slug
                    covered.add(path)
                else:
                    target=slug_from_url(src.get("url","")) or src.get("repo")
                    if not target:
                        sys.exit("Verifique a origem de "+item["name"])
                register(target,path,item["name"],market["name"],slug,item)
        for name in sorted(os.listdir(os.path.join(base,"plugins"))) if os.path.isdir(os.path.join(base,"plugins")) else []:
            path="plugins/"+name
            if path not in covered and os.path.isdir(os.path.join(base,path,"skills")):
                register(slug,path,name)
        if os.path.isdir(os.path.join(base,".agents","skills")):
            register(slug,".agents/skills",".agents",collection=True)
    for slug, prefixes in cfg["direct"].items():
        for prefix in prefixes:
            if prefix.startswith("sdk/"):
                register(slug,prefix,"Exemplo do SDK",collection=True)
            else:
                register(slug,prefix,slug.split("/")[1] if prefix in (".","skills") else prefix.split("/")[-1],collection=prefix=="skills")
    for slug in cfg.get("projects", []):
        if not re.fullmatch(r"openai/[A-Za-z0-9_.-]+", slug):
            sys.exit("Projeto fora da organização OpenAI: "+slug)
        base = fetch(slug,do_fetch,seen,sparse=True)
        paths = subprocess.check_output(["git","-C",base,"ls-tree","-r","--name-only","HEAD"],text=True)
        roots = sorted({os.path.dirname(f) for f in paths.splitlines()
                        if f.endswith("/SKILL.md") and "fixtures" not in f.split("/")})
        if not roots:
            sys.exit("Nenhuma skill no projeto "+slug)
        subprocess.run(["git","-C",base,"sparse-checkout","set","--",*roots],check=True)
        for root in roots:
            if root.startswith(("examples/","24-api-codex/")) or "/samples/" in root:
                label = "Exemplo"
            elif root.startswith((".agents/",".codex/",".github/")):
                label = "Manutenção"
            else:
                label = "Projeto"
            register(slug,root,label,collection=True)
    branches = {slug: subprocess.check_output(["git","-C",repo_dir(slug),"branch","--show-current"],text=True).strip() for slug in seen}
    for (slug,_),loc in locs.items():
        loc["branch"] = branches[slug]
    cfg["_audit"] = audit
    cfg["_refs"] = {slug: subprocess.check_output(["git","-C",repo_dir(slug),"rev-parse","HEAD"],text=True).strip() for slug in sorted(seen)}
    return list(locs.values())


# ---------- scanning ----------

def clean_tokens(tok):
    out = []
    for t in re.split(r"\s+", tok.strip()):
        if not t or t.startswith("-") or t in ("install", "add", "-r", ".", "-e"):
            continue
        t = t.strip("\"'`(),")
        if not t or t.startswith("$") or t.startswith("<") or "{" in t:
            continue
        if (t.lower() in STOP or not OKTOK.match(t) or t.endswith(".")
                or re.search(r"\.(ts|js|txt|py|json|md|sh)$", t)
                or ("/" in t and not t.startswith("@") and not re.match(r"^[\w.-]+/[\w.-]+(/[\w.-]+)*(@[\w.]+)?$", t))):
            break
        out.append(t)
        if len(out) >= 6:
            break
    return out


def scan(loc, noise):
    d = os.path.join(loc["_base"], loc["path"])
    pkg, scripts, shell, text = collections.OrderedDict(), set(), False, ""
    for dp, dn, fn in os.walk(d):
        dn[:] = [x for x in sorted(dn) if x not in (".git", "node_modules")]
        for f in sorted(fn):
            p = os.path.join(dp, f)
            ext = os.path.splitext(f)[1]
            rel = os.path.relpath(p, d)
            if os.path.islink(p):
                continue
            if ext in SCRIPT_EXT:
                scripts.add(rel)
            if ext not in TEXT_EXT:
                continue
            t = open(p, encoding="utf-8", errors="ignore").read()
            text += t
            if ext == ".md" and SHELL_BLOCK.search(t):
                shell = True
            src = t if ext != ".md" else "\n".join((m.group(1) or m.group(2) or "") for m in CODE.finditer(t))
            for rx, kind in PKG:
                for m in re.finditer(rx, src):
                    for name in clean_tokens(m.group(1)):
                        pkg.setdefault(f"{kind}: {name}", None)
            if f == "requirements.txt":
                for line in t.splitlines():
                    line = line.split("#")[0].strip()
                    if line and not line.startswith("-"):
                        pkg.setdefault("pip: " + re.split(r"[<>=!~\[ ;]", line)[0], None)
            if f == "package.json":
                j = load_json(p, {}) or {}
                for k in list(j.get("dependencies", {})) + list(j.get("devDependencies", {})):
                    pkg.setdefault("npm: " + k, None)
    dep = []
    if "CODEX_PLUGIN_ROOT" in text or "PLUGIN_ROOT" in text:
        dep.append("plugin_root")
    if re.search(r"\]\(\.\./|\.\./\.\./|\.\./(?:references|scripts|shared|skills)", text):
        dep.append("parent_path")
    if "~~" in text:
        dep.append("connector_placeholder")
    con = {}
    app = load_json(os.path.join(loc["_base"], loc["_plugin_dir"], ".app.json"), {})
    for key in app.get("apps", {}):
        con[key] = "App"
    mcp = load_json(os.path.join(loc["_base"], loc["_plugin_dir"], ".mcp.json"))
    if isinstance(mcp, dict):
        servers = mcp.get("mcpServers", mcp)
        for k, v in servers.items():
            host = ""
            if isinstance(v, dict):
                if v.get("url"):
                    host = urllib.parse.urlparse(v["url"]).netloc
                elif v.get("command"):
                    host = "local: " + " ".join([v["command"]] + [a for a in v.get("args", []) if not str(a).startswith("-")][:2])
            con[k] = host
    return {"pkg": [x for x in pkg if x not in noise][:40], "cmd": sorted(scripts)[:30], "sh": shell,
            "dep": dep, "con": [{"k": k, "h": h} for k, h in con.items()]}


# ---------- update ----------

def cmd_update(args):
    cfg = load_json(CONFIG)
    areas = load_json(AREAS, {"plugin": {}, "skill": {}})
    old = load_json(DATA, []) or []
    noise = set(cfg.get("package_noise", []))
    locs = discover(cfg, not args.no_fetch)

    partners = {(e["repo"],path):e for e in cfg["partner_evidence"] for path in e["paths"]}
    notices = {}
    for repo in cfg["_refs"]:
        readme = os.path.join(repo_dir(repo),"README.md")
        if os.path.isfile(readme):
            with open(readme,encoding="utf-8") as f:
                notices[repo] = lifecycle({},f.read(4096))
    groups = collections.OrderedDict()
    for loc in sorted(locs, key=lambda l: (l["o"], l["r"], l["path"])):
        fm = frontmatter(os.path.join(loc["_base"], loc["path"], "SKILL.md"))
        declared = re.sub(r"<[^>]*>", "", fm.get("author","")).strip()
        if declared and "@" not in declared:
            loc["au"] = declared
            loc["kind"] = classification(declared)
            loc["co"] = loc["kind"]=="joint"
            loc["credit"] = "SKILL.md"
        else:
            loc["credit"] = "plugin" if loc["au"] else ""
        slug = loc["o"]+"/"+loc["r"]
        evidence = partners.get((slug, loc["path"]))
        if evidence and not loc["au"]:
            loc.update(au=evidence["partner"], kind="partner", credit="Histórico de parceria",
                       evidence="https://github.com/"+slug+"/commit/"+evidence["commit"])
        scope, flag = next(((k,v) for k,v in (("skill",lifecycle(fm)),("plugin",loc["_plugin_status"]),
                           ("repo",notices.get(slug))) if v), ("",""))
        if flag:
            source = {"skill":loc["path"]+"/SKILL.md","plugin":os.path.normpath(loc["_plugin_dir"]+"/.codex-plugin/plugin.json"),"repo":"README.md"}[scope]
            loc.update(flag=flag,scope=scope,notice="https://github.com/"+slug+"/blob/"+cfg["_refs"][slug]+"/"+source)
        name = str(fm.get("name") or os.path.basename(loc["path"])).strip()
        desc = " ".join(str(fm.get("description", "")).split())
        groups.setdefault((name, desc), []).append(loc)

    old_by_loc = {}
    for e in old:
        for l in e["loc"]:
            old_by_loc[(l["o"], l["r"], l["path"])] = e

    out, used_old, novos, revisar = [], set(), [], []
    for (name, desc), ls in groups.items():
        sc = {"pkg": [], "cmd": [], "sh": False, "dep": [], "con": []}
        for l in ls:
            s = scan(l, noise)
            for k in ("pkg", "cmd", "dep"):
                sc[k] += [x for x in s[k] if x not in sc[k]]
            sc["sh"] = sc["sh"] or s["sh"]
            have = {c["k"] for c in sc["con"]}
            sc["con"] += [c for c in s["con"] if c["k"] not in have]
        prev = next((old_by_loc[k] for k in ((l["o"], l["r"], l["path"]) for l in ls) if k in old_by_loc), None)
        if prev:
            original = prev["loc"][0]
            ls.sort(key=lambda loc: any(original[k]!=loc[k] for k in ("o","r","path")))
        l0 = ls[0]
        area = (prev or {}).get("a") or areas["skill"].get(name) if l0["r"] == "skills" else None
        if l0["o"]+"/"+l0["r"] in cfg.get("projects", []):
            area = (prev or {}).get("a") or areas["plugin"].get(l0["r"]+":"+l0["p"])
        if not area:
            area = (prev or {}).get("a") or areas["plugin"].get(f"{l0['r']}:{l0['p']}") or ""
        e = {"n": name, "pt": (prev or {}).get("pt", ""), "en": desc, "a": area,
             "loc": [{k: v for k, v in l.items() if not k.startswith("_")} for l in ls], **sc}
        kinds = {l["kind"] for l in ls} - {"unknown"}
        e["autoria"] = next(iter(kinds)) if len(kinds)==1 else "unknown"
        if prev is None:
            e["status"] = "novo"
            novos.append(name)
        elif prev.get("en") != desc:
            e["status"] = "descricao_mudou"
            e["en_anterior"] = prev.get("en")
            revisar.append(name)
        elif prev.get("status"):
            e["status"] = prev["status"]
            if "en_anterior" in prev: e["en_anterior"]=prev["en_anterior"]
        if prev is not None:
            used_old.add(id(prev))
        out.append(e)

    removidos = [e["n"] for e in old if id(e) not in used_old]
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    json.dump(out, open(DATA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    report = {
        "data": datetime.date.today().isoformat(),
        "total": len(out),
        "avisos_por_origem":dict(collections.Counter(l["flag"] for l in locs if l.get("flag"))),
        "somente_legado":sum(all(l.get("flag")=="legacy" for l in e["loc"]) for e in out),
        "autoria": dict(collections.Counter(e["autoria"] for e in out)),
        "revisoes":cfg["_refs"], "cobertura":cfg["_audit"],
        "arquivos_por_repositorio":dict(collections.Counter(l["o"]+"/"+l["r"] for l in locs)),
        "nomes_distintos": len({e["n"] for e in out}),
        "arquivos_skill": len(locs),
        "por_repositorio": dict(collections.Counter(repo for e in out for repo in {l["o"]+"/"+l["r"] for l in e["loc"]})),
        "novos": novos,
        "descricao_mudou": revisar,
        "removidos": removidos,
        "sem_resumo": [e["n"] for e in out if not e["pt"]],
        "sem_area": [e["n"] for e in out if not e["a"]],
    }
    json.dump(report, open(REPORT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in report.items() if k not in ("cobertura","revisoes")}, ensure_ascii=False, indent=1))
    if novos or revisar or removidos:
        print("\nPendências em data/report.json. Rode 'python3 scripts/catalog.py check' para ver os detalhes.")


def cmd_check(args):
    data = load_json(DATA, [])
    pend = [e for e in data if not e.get("pt") or not e.get("a") or e.get("status")]
    if not data:
        sys.exit("Catálogo ausente ou vazio.")
    if not pend:
        print("Nada pendente.")
        return
    for e in pend:
        l = e["loc"][0]
        print(f"[{e.get('status') or 'incompleto'}] {e['n']}  ({l['o']}/{l['r']} {l['path']})")
        if not e.get("a"):
            print("  falta área")
        if not e.get("pt"):
            print("  falta resumo em português")
        if e.get("en_anterior"):
            print(f"  descrição anterior: {e['en_anterior'][:200]}")
        print(f"  descrição atual: {e['en'][:300]}")


# ---------- build ----------

def cmd_build(args):
    data = load_json(DATA, [])
    missing = [e["n"] for e in data if not e.get("pt") or not e.get("a") or e.get("status")]
    if not data:
        sys.exit("Catálogo vazio.")
    if missing and not args.allow_missing:
        sys.exit("Faltam resumo ou área em: " + ", ".join(missing) + "\nPreencha em data/skills.json ou use --allow-missing.")
    pub = []
    for e in data:
        e = {k: v for k, v in e.items() if k not in ("status", "en_anterior")}
        if not e.get("pt"):
            e["pt"] = e["en"][:220]
        if not e.get("a"):
            e["a"] = "Outras"
        pub.append(e)
    tpl = open(TEMPLATE, encoding="utf-8").read()
    payload = json.dumps(pub, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = tpl.replace("__DATA__", payload).replace("__DATE__", datetime.date.fromisoformat(load_json(REPORT)["data"]).strftime("%d/%m/%Y"))
    open(OUTPUT, "w", encoding="utf-8").write(html)
    print(f"index.html gerado com {len(pub)} skills.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("update")
    u.add_argument("--no-fetch", action="store_true", help="usa o que já está em .cache sem baixar de novo")
    b = sub.add_parser("build")
    b.add_argument("--allow-missing", action="store_true", help="gera mesmo com resumo ou área faltando")
    sub.add_parser("check")
    a = ap.parse_args()
    {"update": cmd_update, "build": cmd_build, "check": cmd_check}[a.cmd](a)


if __name__ == "__main__":
    main()
