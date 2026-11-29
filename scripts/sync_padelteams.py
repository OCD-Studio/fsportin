#!/usr/bin/env python3
"""Sincroniza data.json com o padelteams.pt (Re-Active Türne Fest ALL IN, Winter Edition).

Regras (iguais às da rotina Claude "FSportIN"):
- lê as 17 categorias; guarda de competição por categoria (tem de dizer "Türne Fest",
  a categoria de cada jogo tem de ser a pedida e a lista não pode vir vazia/encolhida);
- extra: todos os jogos dos grupos onde há FSportIN + todos os jogos fora da fase de grupos;
- others.json (ranking geral): jogos de grupo terminados das OUTRAS equipas, nas 19 categorias;
  nunca se retiram linhas, excepto as que passaram a estar no data.json;
- results: só o que a página mostra (vencedor = classe winner/loser; "Em Jogo" = a jogar;
  vencedor sem números = W.O.).
Uso: python3 scripts/sync_padelteams.py [--dry-run]
"""
import datetime as dt, html, json, re, sys, time, urllib.request
from zoneinfo import ZoneInfo

CATS = {
 "F3":"Y2lkPTc3MDUmdGlkPTMzMTQz","F4":"Y2lkPTc3MDUmdGlkPTMzMTQ2","F5":"Y2lkPTc3MDUmdGlkPTMzMTQ5",
 "F6":"Y2lkPTc3MDUmdGlkPTMzMTUy","F7":"Y2lkPTc3MDUmdGlkPTMzMTU2","KIDS 2":"Y2lkPTc3MDUmdGlkPTMzMTQy",
 "M2":"Y2lkPTc3MDUmdGlkPTMzMTQx","M3":"Y2lkPTc3MDUmdGlkPTMzMTQ0","M4":"Y2lkPTc3MDUmdGlkPTMzMTQ3",
 "M5":"Y2lkPTc3MDUmdGlkPTMzMTUw","M6":"Y2lkPTc3MDUmdGlkPTMzMTUz","M7":"Y2lkPTc3MDUmdGlkPTMzMTU3",
 "MX3":"Y2lkPTc3MDUmdGlkPTMzMTQ1","MX4":"Y2lkPTc3MDUmdGlkPTMzMTQ4","MX5":"Y2lkPTc3MDUmdGlkPTMzMTUx",
 "MX6":"Y2lkPTc3MDUmdGlkPTMzMTU0","Vet.+45 - M":"Y2lkPTc3MDUmdGlkPTMzMTU1",
}
OTHERS_ONLY = {"F2":"Y2lkPTc3MDUmdGlkPTMzMTQw","KIDS 1":"Y2lkPTc3MDUmdGlkPTMzMTM5"}  # só para o ranking geral
SECOND_PHASE = {"F7", "M7"}          # 2.ª fase para todas as posições
US = re.compile(r"fsport", re.I)
URL = "https://padelteams.pt/info/matches?k="

def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (fsportin.ocd.pt sync)"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            print(f"  aviso: {url} falhou ({e}); nova tentativa", file=sys.stderr)
            time.sleep(5 * (i + 1))
    raise RuntimeError(f"não consegui ler {url}")

def text(fragment):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()

def parse(page):
    out = []
    for blk in re.split(r'<div class="w-100 match-', page)[1:]:
        m = re.search(r'<span class="bold px-2 text-base">\s*(#[\d.]+)\s*</span>\s*([^<]*?)\s*<span class="fs-s[^"]*">(.*?)</span>', blk, re.S)
        if not m:
            continue
        num, cat, phase = m.group(1), text(m.group(2)), text(m.group(3))
        teams = re.findall(r'<div class="team-name ([^"]*)">(.*?)</div>', blk, re.S)
        if len(teams) < 2:
            continue
        (c1, t1), (c2, t2) = teams[0], teams[1]
        t1, t2 = text(t1), text(t2)
        w = 1 if "winner" in c1 else 2 if "winner" in c2 else 1 if "loser" in c2 else 2 if "loser" in c1 else 0
        live = re.search(r'class="match-status"[^>]*>\s*Em Jogo', blk) is not None
        info = re.search(r'TRN<br>(.*?)</div>', blk, re.S)
        court = date = hour = ""
        if info:
            parts = [text(p) for p in info.group(1).split("<br>")]
            for p in parts:
                if re.fullmatch(r"(?:DP\s*)?\d+", p) and not court: court = re.sub(r"\D", "", p)
                elif re.fullmatch(r"\d\d/\d\d", p): date = p
                elif re.fullmatch(r"\d\d:\d\d", p): hour = p
        rows = re.findall(r'<div class="d-flex flex-row[^"]*">(.*?)</div>\s*</div>', blk, re.S)
        sc1 = sc2 = []
        if len(rows) >= 2:
            sc1 = re.findall(r'class="result[^"]*">\s*(\d+)', rows[0])
            sc2 = re.findall(r'class="result[^"]*">\s*(\d+)', rows[1])
        out.append(dict(num=num, cat=cat, phase=phase, t1=t1, t2=t2, w=w, live=live,
                        court=court, date=date, hour=hour, sc1=sc1, sc2=sc2))
    return out

def result_of(g):
    a, b = g["sc1"], g["sc2"]
    if a and len(a) != len(b):
        return None, f"{g['num']}: números desemparelhados {a} | {b}"
    sc = " ".join(f"{x}-{y}" for x, y in zip(a, b))
    if g["live"]:
        return ({"sc": sc, "st": "a jogar"}, None)
    if g["w"] and not a:
        return ({"sc": "", "w": g["w"], "st": "W.O."}, None)
    if g["w"] and a:
        return ({"sc": sc, "w": g["w"], "st": "fim"}, None)
    return None, None

def main():
    dry = "--dry-run" in sys.argv
    force = "--force" in sys.argv
    now = dt.datetime.now(ZoneInfo("Europe/Lisbon"))
    if not force and not (dt.date(2026, 11, 26) <= now.date() <= dt.date(2026, 12, 8)):
        print("fora do período do torneio; nada a fazer"); return 0
    d = json.load(open("data.json", encoding="utf-8"))
    before = json.dumps(d, ensure_ascii=False, sort_keys=True)
    try:
        o = json.load(open("others.json", encoding="utf-8"))
    except FileNotFoundError:
        o = {"updated": None, "games": []}
    o_before = json.dumps(o["games"], ensure_ascii=False, sort_keys=True)
    oidx = {(g[0], g[1]): i for i, g in enumerate(o["games"])}
    o_log = 0
    idx = {(e[0], e[1]): i for i, e in enumerate(d["extra"])}
    log, refused, read = [], [], []
    for cat, key in list(CATS.items()) + list(OTHERS_ONLY.items()):
        time.sleep(1.5)                                   # o padelteams limita pedidos
        try:
            page = get(URL + key)
        except RuntimeError as e:
            refused.append(f"{cat} (sem resposta)"); continue
        games = parse(page)
        only_others = cat in OTHERS_ONLY
        old_n = sum(1 for e in d["extra"] if e[0] == cat)
        bad = None
        if "Türne Fest" not in page: bad = "a página não diz Türne Fest"
        elif not games: bad = "lista vazia"
        elif any(g["cat"] != cat for g in games): bad = f"categoria inesperada ({sorted({g['cat'] for g in games})})"
        elif any(not (g["date"][3:] == "11" and g["date"][:2] >= "28" or g["date"][3:] == "12" and g["date"][:2] <= "08") for g in games if g["date"]):
            bad = "datas fora do torneio"
        us_groups = {g["phase"] for g in games if g["num"].startswith("#1.") and (US.search(g["t1"]) or US.search(g["t2"]))}
        sel = [g for g in games if (g["num"].startswith("#1.") and g["phase"] in us_groups) or not g["num"].startswith("#1.")]
        old_o = sum(1 for g in o["games"] if g[0] == cat)
        done_o = [g for g in games if g["num"].startswith("#1.") and g["phase"].startswith("Grupo")
                  and not (US.search(g["t1"]) or US.search(g["t2"])) and g["w"] and not g["live"]]
        skip_o = len(done_o) < old_o
        if skip_o: print(f"::warning::{cat}: ranking com menos jogos do que o others.json ({len(done_o)} vs {old_o}); não mexo no ranking desta categoria")
        if not bad and not only_others and len(sel) < 0.8 * old_n: bad = f"lista encolheu ({len(sel)} vs {old_n})"
        if bad:
            refused.append(f"{cat} ({bad})"); continue
        read.append(cat)
        extra_keys = {(e[0], e[1]) for e in d["extra"]}
        for g in ([] if skip_o else done_o):
            if (cat, g["num"]) in extra_keys: continue
            res, _ = result_of(g)
            if not res or res["st"] not in ("fim", "W.O."): continue
            row = [cat, g["num"], g["phase"], g["t1"], g["t2"], res["sc"], res["w"], res["st"]]
            k = (cat, g["num"])
            if k in oidx:
                if o["games"][oidx[k]] != row: o["games"][oidx[k]] = row; o_log += 1
            else:
                o["games"].append(row); oidx[k] = len(o["games"]) - 1; o_log += 1
        if only_others:
            continue
        seen = set()
        for g in sel:
            num = g["num"]; seen.add(num)
            phase = g["phase"]
            if not num.startswith("#1.") and cat in SECOND_PHASE: phase = "2.ª fase"
            phase = re.sub(r"^1\S* fase\s+", "", phase)
            old = d["extra"][idx[(cat, num)]] if (cat, num) in idx else None
            row = [cat, num, phase, g["t1"], g["t2"],
                   g["court"] or (old[5] if old else ""), g["date"] or (old[6] if old else ""), g["hour"] or (old[7] if old else "")]
            if old is None:
                d["extra"].append(row); idx[(cat, num)] = len(d["extra"]) - 1; log.append(f"novo {cat} {num}")
            elif old != row:
                d["extra"][idx[(cat, num)]] = row
                log.append(f"{cat} {num}: " + "; ".join(f"{a!r}->{b!r}" for a, b in zip(old, row) if a != b))
            res, err = result_of(g)
            if err: log.append(f"NÃO INTERPRETADO {cat} {err}")
            k = f"{cat}|{num}"
            if res and d["results"].get(k) != res:
                d["results"][k] = res; log.append(f"resultado {k} {res}")
        for e in [e for e in d["extra"] if e[0] == cat and e[1] not in seen]:
            d["extra"].remove(e); log.append(f"retirado {cat} {e[1]}")
        idx = {(e[0], e[1]): i for i, e in enumerate(d["extra"])}
    ek = {(e[0], e[1]) for e in d["extra"]}
    o["games"] = [g for g in o["games"] if (g[0], g[1]) not in ek]
    print("lidas:", ", ".join(read))
    print(f"ranking geral: {o_log} jogos novos/actualizados, total {len(o['games'])}")
    print("recusadas:", ", ".join(refused) or "nenhuma")
    print("\n".join(log) or "sem alterações")
    if len(refused) > len(CATS) / 2:
        print("::error::mais de metade das categorias recusadas; não publico"); return 2
    changed = json.dumps(d, ensure_ascii=False, sort_keys=True) != before
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if changed:
        if any(l.startswith("resultado") for l in log): d["updated"] = stamp
        d["synced"] = stamp
        if not dry:
            with open("data.json", "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    if json.dumps(o["games"], ensure_ascii=False, sort_keys=True) != o_before:
        o["updated"] = stamp
        log.append(f"ranking geral: {o_log} jogos novos/actualizados (total {len(o['games'])})")
        if not dry:
            with open("others.json", "w", encoding="utf-8") as f:
                json.dump(o, f, ensure_ascii=False, separators=(",", ":"))
    with open("sync-summary.txt", "w", encoding="utf-8") as f:
        f.write(("Resultados " if any(l.startswith("resultado") for l in log) else "Calendário ") + now.strftime("%d/%m %H:%M") + " (GitHub Action)\n\n" + "\n".join(log))
    if refused:
        print("::warning::categorias recusadas pela guarda: " + ", ".join(refused))
    return 0

if __name__ == "__main__":
    sys.exit(main())
