"""Gera os calendários de resultados (B3, Nasdaq, NYSE) para assinatura.

Uso: python3 gerar_ics.py PAGINA.html PASTA_SAIDA

PAGINA.html: a página "Cobertura Public Equities" (lê o bloco <script id="agenda-data">,
o mesmo que a tarefa semanal atualiza). Grava b3.ics, nasdaq.ics e nyse.ics em PASTA_SAIDA.
B3: todas as companhias com data. Nasdaq e NYSE: market cap a partir de US$ 10 bi.
A agenda da página só traz da semana atual em diante; os eventos anteriores que já estão no
.ics de PASTA_SAIDA são mantidos (histórico), e os da janela nova são substituídos.
"""
import datetime as dt, json, re, sys, os

HOR = {"pre": "antes da abertura", "pos": "depois do fechamento"}
NOMES = {"b3": "Resultados B3", "nasdaq": "Resultados Nasdaq", "nyse": "Resultados NYSE"}


def esc(s):
    return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def dobra(linha):
    b = linha.encode("utf-8")
    if len(b) <= 75:
        return linha
    partes, atual = [], b""
    for ch in linha:
        c = ch.encode("utf-8")
        if len(atual) + len(c) > (75 if not partes else 74):
            partes.append(atual.decode("utf-8")); atual = b""
        atual += c
    partes.append(atual.decode("utf-8"))
    return "\r\n ".join(partes)


def main(pagina, saida):
    h = open(pagina, encoding="utf-8").read()
    m = re.search(r'<script id="agenda-data" type="application/json">(\{.*?)</script>', h, re.S)
    if not m:
        raise SystemExit("bloco agenda-data não encontrado")
    dados = json.loads(m.group(1).replace("<\\/", "</"))
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    cal = {k: [] for k in NOMES}
    for dia, rows in sorted(dados["days"].items()):
        for r in rows:
            k = (r.get("m") or "").lower()
            if k not in cal:
                continue
            if k != "b3" and not (r.get("c") or 0) >= 10000:
                continue
            q = (r.get("q") or "").replace("/", "")
            d0 = dt.date.fromisoformat(dia)
            ev = ["BEGIN:VEVENT", f"UID:{r['t']}-{q or dia}@agenda-resultados", f"DTSTAMP:{stamp}",
                  f"DTSTART;VALUE=DATE:{d0:%Y%m%d}", f"DTEND;VALUE=DATE:{d0 + dt.timedelta(days=1):%Y%m%d}",
                  "SUMMARY:" + esc(f"{r['t']} · resultado ({r.get('n') or r['t']})"),
                  "DESCRIPTION:" + esc(f"Divulgação de resultados {r.get('q') or ''}\nBolsa: {k.upper() if k != 'b3' else 'B3'}\nHorário: {HOR.get(r.get('h'), 'não informado')}"),
                  "TRANSP:TRANSPARENT", f"CATEGORIES:{'B3' if k == 'b3' else k.upper()}", "END:VEVENT"]
            cal[k].append(ev)
    os.makedirs(saida, exist_ok=True)
    ini = min(dados["days"]) .replace("-", "") if dados["days"] else "99999999"
    for k, evs in cal.items():
        novos = {e[1] for e in evs}
        arq = os.path.join(saida, f"{k}.ics")
        antigos = []
        if os.path.exists(arq):
            txt = open(arq, encoding="utf-8").read().replace("\r\n ", "").replace("\n ", "")
            for bloco in re.findall(r"BEGIN:VEVENT\r?\n(.*?)\r?\nEND:VEVENT", txt, re.S):
                linhas = re.split(r"\r?\n", bloco)
                uid = next((x for x in linhas if x.startswith("UID:")), "")
                ds = next((x[-8:] for x in linhas if x.startswith("DTSTART")), "")
                if ds and ds < ini and uid not in novos:
                    antigos.append(["BEGIN:VEVENT"] + linhas + ["END:VEVENT"])
        evs = antigos + evs
        L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Agenda de resultados//PT-BR", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
             f"X-WR-CALNAME:{NOMES[k]}", "X-WR-TIMEZONE:America/Sao_Paulo", "REFRESH-INTERVAL;VALUE=DURATION:PT12H", "X-PUBLISHED-TTL:PT12H"]
        for ev in evs:
            L += ev
        L.append("END:VCALENDAR")
        with open(os.path.join(saida, f"{k}.ics"), "w", encoding="utf-8", newline="") as f:
            f.write("\r\n".join(dobra(x) for x in L) + "\r\n")
        print(f"{k}.ics: {len(evs)} eventos ({len(antigos)} anteriores mantidos)")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
