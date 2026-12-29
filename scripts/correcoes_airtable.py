"""
KM Runners — Correções pontuais no Airtable (execução MANUAL, uma vez)
Corrige ESTADOS errados apontados pelo robô de manutenção em 16/12/2026.
  • Só altera a linha se o estado atual for exatamente o estado errado esperado
    (se alguém já corrigiu à mão, a linha é ignorada).
  • DRY_RUN=1 (padrão) → só mostra o que mudaria e imprime detalhes dos casos a conferir.
  • DRY_RUN=0 → grava.
"""
import os
import requests
import unicodedata

TOKEN = os.environ["AIRTABLE_TOKEN"]
BASE = os.environ["AIRTABLE_BASE_ID"]
TABLE = os.environ.get("AIRTABLE_TABLE", "tblqjvIf09EMJgzN7")
DRY_RUN = os.environ.get("DRY_RUN", "1") != "0"
URL = f"https://api.airtable.com/v0/{BASE}/{TABLE}"
H = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}

# (identificador, estado_errado, estado_certo)
# identificador = número do campo "id" ou o record id "rec..."
CORRECOES = [
    (339, "SP", "GO"), (340, "SP", "GO"), (341, "SP", "GO"),    # Track&Field Bougainville — Goiânia
    (357, "SP", "ES"), (358, "SP", "ES"),                       # Track&Field Shopping Vitória I — Vitória
    (221, "SP", "PR"), (222, "SP", "PR"),                       # Corrida Live Run — Pinhais
    (198, "SP", "PR"), (199, "SP", "PR"),                       # Corrida Live Run — Maringá
    ("rec7sHPYxVytzlXeD", "PE", "RS"),                          # Maratona Intl. Porto Alegre
    (374, "FEN", "PE"), (375, "FEN", "PE"),                     # SRun Mountain — Fernando de Noronha
    (245, "SP", "MS"),                                          # Live Run XP — Bonito (MS), conferido 16/12
    (570, "MA", "GO"),                                          # Circuito das Estações Primavera 5 km — Goiânia
]
# Regra por cidade: Uberaba fica em MG
CORRECAO_CIDADE = [("uberaba", "SP", "MG")]

# Correções de OUTROS campos: (identificador, campo, valor_errado, valor_certo)
# valor_errado=None → só preenche se o campo estiver vazio
CORRECOES_CAMPOS = [
    (357, "nome", "Track&Field Shppping Vitória I", "Track&Field Shopping Vitória I"),
    (358, "nome", "Track&Field Shppping Vitória I", "Track&Field Shopping Vitória I"),
    (357, "link", None, "https://www.tfsports.com.br/run-series"),
    (358, "link", None, "https://www.tfsports.com.br/run-series"),
    (4, "link", None, "https://portal.coren-sp.gov.br/corrida"),  # Corrida da Enfermagem SP (fica o id 4, Obelisco)
    (429, "nome", "Blue Run Porto Saúde", "Blue Run Ipiranga"),  # etapa Ipiranga (julho) do circuito Blue Run
    (429, "link", "https://www.o2corre.com.br/calendario/blue-run-ipiranga-2026/", "https://www.circuitobluerun.com.br/"),
    (429, "local", None, "Parque da Independência"),
    (429, "bairro", None, "Ipiranga"),
    (429, "zona", None, "Sul"),
    (429, "link", "https://www.circuitobluerun.com.br/", "https://www.circuitobluerun.com.br/ipiranga-sao-paulo/unica"),
    (680, "nome", "Blue Run", "Blue Run Ipiranga"),  # 5 km jul SP = etapa Ipiranga
    (680, "organizador", "ACJAM", "Running Land"),
    (680, "link", "https://www.runningland.com.br/?_gl=1*1i6zd02*_gcl_au*MTQ3NTA5OTcwOS4xNzgzNzMyMDI2*_ga*MTAwNjg0MDg4NS4xNzgzNzMyMDI2*_ga_Z69DB296HT*czE3ODM3MzIwMjYkbzEkZzEkdDE3ODM3MzIwNTEkajM1JGwwJGgw", "https://www.circuitobluerun.com.br/ipiranga-sao-paulo/unica"),
    (680, "local", None, "Parque da Independência"),
    (680, "bairro", None, "Ipiranga"),
    (680, "zona", None, "Sul"),
    (113, "data", "Novembro / 2027", "Maio / 2027"),  # Blue Run Brasília é em maio
    (114, "data", "Novembro / 2027", "Maio / 2027"),
    (123, "link", "https://www.circuitobluerun.com.br/santos/unica", "https://www.circuitobluerun.com.br/ribeirao-preto/unica"),  # Ribeirão Preto apontava p/ Santos
    (124, "link", "https://www.circuitobluerun.com.br/santos/única", "https://www.circuitobluerun.com.br/ribeirao-preto/unica"),
    (406, "data", "2027", "Maio / 2027"),  # Maratona Oficial de BH: 13 a 16/05/2027
    (407, "data", "2027", "Maio / 2027"),
    (406, "mes", None, "Maio"),
    (407, "mes", None, "Maio"),
    (406, "link", None, "https://maratonaoficialdebh.com.br/"),
    (407, "link", None, "https://maratonaoficialdebh.com.br/"),
    (406, "nome", "Maratona Internacional", "Maratona Oficial de Belo Horizonte"),
    (407, "nome", "Maratona Internacional", "Maratona Oficial de Belo Horizonte"),
    ("rec6zCNAnqWkyVYDU", "nome", "Meira Maratona Tribuna", "Meia Maratona Tribuna"),  # erro de digitação
    ("recHybi5LjGFqOqm9", "nome", "Meira Maratona Tribuna", "Meia Maratona Tribuna"),
    ("recI81IIgzrcR7LJ8", "nome", "Meira Maratona Tribuna", "Meia Maratona Tribuna"),
    (406, "data", "Maio / 2027", "16/05/2027"),  # MOBH 42 km
    (407, "data", "Maio / 2027", "14/05/2027"),  # MOBH Corrida Noturna 5 km
]

# NOVOS EVENTOS a criar (só cria se ainda não existir linha com mesmo nome + km + data)
NOVOS = [
    {"nome": "Corrida de Reis", "km": 10, "data": "10/01/2027", "mes": "Janeiro", "estado": "MT", "cidade": "Cuiabá",
     "organizador": "TV Centro América", "link": "https://www.corridadereis.com.br"},
    {"nome": "Corrida de São Sebastião", "km": 10, "data": "20/01/2027", "mes": "Janeiro", "estado": "RJ", "cidade": "Rio de Janeiro",
     "organizador": "Spiridon Eventos", "link": "https://www.corridadesaosebastiao.com.br"},
    {"nome": "Corrida de São Sebastião", "km": 5, "data": "20/01/2027", "mes": "Janeiro", "estado": "RJ", "cidade": "Rio de Janeiro",
     "organizador": "Spiridon Eventos", "link": "https://www.corridadesaosebastiao.com.br"},
    {"nome": "Troféu Cidade de São Paulo", "km": 10, "data": "25/01/2027", "mes": "Janeiro", "estado": "SP", "cidade": "São Paulo",
     "organizador": "JJS Eventos", "link": "https://www.trofeucidadedesaopaulo.com.br"},
    {"nome": "Troféu Cidade de São Paulo", "km": 6.1, "data": "25/01/2027", "mes": "Janeiro", "estado": "SP", "cidade": "São Paulo",
     "organizador": "JJS Eventos", "link": "https://www.trofeucidadedesaopaulo.com.br"},
    {"nome": "Circuito do Sol", "km": 15, "data": "24/01/2027", "mes": "Janeiro", "estado": "SP", "cidade": "São Paulo",
     "organizador": "TTK", "link": "https://circuitodosol.com.br/sao-paulo"},
    {"nome": "Circuito do Sol", "km": 10, "data": "24/01/2027", "mes": "Janeiro", "estado": "SP", "cidade": "São Paulo",
     "organizador": "TTK", "link": "https://circuitodosol.com.br/sao-paulo"},
    {"nome": "Circuito do Sol", "km": 5, "data": "24/01/2027", "mes": "Janeiro", "estado": "SP", "cidade": "São Paulo",
     "organizador": "TTK", "link": "https://circuitodosol.com.br/sao-paulo"},
    {"nome": "Meia Maratona de Jales", "km": 21, "data": "18/04/2027", "mes": "Abril", "estado": "SP", "cidade": "Jales",
     "organizador": "TNV Team Sports", "link": "https://www.tnvteam.com.br/evento/meia-maratona-de-jales"},
    {"nome": "Blue Run", "km": 10, "data": "Dezembro / 2027", "mes": "Dezembro", "estado": "CE", "cidade": "Fortaleza",
     "organizador": "Blue run", "link": "https://www.circuitobluerun.com.br/fortaleza/unica"},
    {"nome": "Blue Run", "km": 5, "data": "Dezembro / 2027", "mes": "Dezembro", "estado": "CE", "cidade": "Fortaleza",
     "organizador": "Blue run", "link": "https://www.circuitobluerun.com.br/fortaleza/unica"},
    {"nome": "Blue Run Night Edition", "km": 10, "data": "Setembro / 2027", "mes": "Setembro", "estado": "SP", "cidade": "São Paulo",
     "organizador": "Blue run", "link": "https://www.circuitobluerun.com.br/sao-paulo-night-edition/unica"},
    {"nome": "Blue Run Night Edition", "km": 5, "data": "Setembro / 2027", "mes": "Setembro", "estado": "SP", "cidade": "São Paulo",
     "organizador": "Blue run", "link": "https://www.circuitobluerun.com.br/sao-paulo-night-edition/unica"},
    {"nome": "Maratona Internacional de Praia Grande", "km": 21, "data": "19/06/2027", "mes": "Junho", "estado": "SP", "cidade": "Praia Grande",
     "organizador": "SBS Sports", "link": "https://www.ticketsports.com.br/e/3-MARATONA-INTERNACIONAL-PRAIA-GRANDE-87807"},
    {"nome": "Maratona Internacional de Praia Grande", "km": 5, "data": "19/06/2027", "mes": "Junho", "estado": "SP", "cidade": "Praia Grande",
     "organizador": "SBS Sports", "link": "https://www.ticketsports.com.br/e/3-MARATONA-INTERNACIONAL-PRAIA-GRANDE-87807"},
    {"nome": "Maratona Internacional de Praia Grande", "km": 42, "data": "20/06/2027", "mes": "Junho", "estado": "SP", "cidade": "Praia Grande",
     "organizador": "SBS Sports", "link": "https://www.ticketsports.com.br/e/3-MARATONA-INTERNACIONAL-PRAIA-GRANDE-87807"},
    {"nome": "Maratona Internacional de Praia Grande", "km": 30, "data": "20/06/2027", "mes": "Junho", "estado": "SP", "cidade": "Praia Grande",
     "organizador": "SBS Sports", "link": "https://www.ticketsports.com.br/e/3-MARATONA-INTERNACIONAL-PRAIA-GRANDE-87807"},
    {"nome": "Maratona Internacional de Praia Grande", "km": 10, "data": "20/06/2027", "mes": "Junho", "estado": "SP", "cidade": "Praia Grande",
     "organizador": "SBS Sports", "link": "https://www.ticketsports.com.br/e/3-MARATONA-INTERNACIONAL-PRAIA-GRANDE-87807"},
    {"nome": "Maratona Internacional de Caraguatatuba", "km": 21, "data": "04/09/2027", "mes": "Setembro", "estado": "SP", "cidade": "Caraguatatuba",
     "organizador": "SBS Sports", "link": "https://www.ticketsports.com.br/e/MARATONA-INTERNACIONAL-CARAGUATATUBA-89329"},
    {"nome": "Maratona Internacional de Caraguatatuba", "km": 5, "data": "04/09/2027", "mes": "Setembro", "estado": "SP", "cidade": "Caraguatatuba",
     "organizador": "SBS Sports", "link": "https://www.ticketsports.com.br/e/MARATONA-INTERNACIONAL-CARAGUATATUBA-89329"},
    {"nome": "Maratona Internacional de Caraguatatuba", "km": 42, "data": "05/09/2027", "mes": "Setembro", "estado": "SP", "cidade": "Caraguatatuba",
     "organizador": "SBS Sports", "link": "https://www.ticketsports.com.br/e/MARATONA-INTERNACIONAL-CARAGUATATUBA-89329"},
    {"nome": "Maratona Internacional de Caraguatatuba", "km": 30, "data": "05/09/2027", "mes": "Setembro", "estado": "SP", "cidade": "Caraguatatuba",
     "organizador": "SBS Sports", "link": "https://www.ticketsports.com.br/e/MARATONA-INTERNACIONAL-CARAGUATATUBA-89329"},
    {"nome": "Maratona Internacional de Caraguatatuba", "km": 10, "data": "05/09/2027", "mes": "Setembro", "estado": "SP", "cidade": "Caraguatatuba",
     "organizador": "SBS Sports", "link": "https://www.ticketsports.com.br/e/MARATONA-INTERNACIONAL-CARAGUATATUBA-89329"},
    {"nome": "Meia Maratona Sorvetes Jundiá", "km": 21, "data": "31/01/2027", "mes": "Janeiro", "estado": "SP", "cidade": "Jundiaí",
     "organizador": "SBS Sports", "link": "https://gominhasinscricoes.com.br/evento/meia-maratona-sorvetes-jundia-2027"},
    {"nome": "Meia Maratona Sorvetes Jundiá", "km": 10, "data": "31/01/2027", "mes": "Janeiro", "estado": "SP", "cidade": "Jundiaí",
     "organizador": "SBS Sports", "link": "https://gominhasinscricoes.com.br/evento/meia-maratona-sorvetes-jundia-2027"},
    {"nome": "Meia Maratona Sorvetes Jundiá", "km": 5, "data": "31/01/2027", "mes": "Janeiro", "estado": "SP", "cidade": "Jundiaí",
     "organizador": "SBS Sports", "link": "https://gominhasinscricoes.com.br/evento/meia-maratona-sorvetes-jundia-2027"},
    {"nome": "Maratona Novembro Azul", "km": 30, "data": "Novembro / 2027", "mes": "Novembro", "estado": "SP", "cidade": "Sorocaba",
     "organizador": "PROEESP", "link": "https://www.maratonas-majors.com.br/sorocaba"},
]

# CÓPIAS EXATAS a excluir: (rec_apagar, rec_manter). Só apaga se as duas existirem
# e tiverem nome, km, data, cidade, organizador e link idênticos.
DELETAR = [
    ("rech1sQRWtdNMiAHc", "recEdUe0L5B79JtSd"),  # Meia Maratona Recife 21 km
    ("recVIYmkCckpeklFA", "recrU4l9kSlsnJLRD"),  # Meia Maratona Recife 10 km
    ("recrtziYgWWy1ILt3", "recZoNsl0ntE8KhDe"),  # Meia Maratona Recife 5 km
    ("recdEXXvVamWdqlso", "recMfTsl5qWgWhWsz"),  # Hoka Speed Run Manaus 10 km
    ("recJg2YNsyj6iFAOu", "recpcYG1tG3uaZc2f"),  # Corrida Outlet Premium Itupeva 10 km
    ("reck7qfcunPlTFe54", "recDznRUmz35k15jk"),  # Blue Run Porto Saúde SP 10 km
]

# Correções por prova (para linhas sem id): (nome, km, campo, valor_errado, valor_certo)
CORRECAO_POR_PROVA = [
    ("Maratona Oficial de Belo Horizonte", 21, "data", "Maio / 2027", "16/05/2027"),  # MOBH meia 21 km
    ("Meia Maratona do Trevo", 21, "data", "31/01/2027", "21/02/2027"),  # prova adiada (comunicado oficial 29/12)
    ("Meia Maratona do Trevo", 21, "mes", "Janeiro", "Fevereiro"),
    ("Meia Maratona do Trevo", 10, "data", "31/01/2027", "21/02/2027"),  # prova adiada (comunicado oficial 29/12)
    ("Meia Maratona do Trevo", 10, "mes", "Janeiro", "Fevereiro"),
    ("Meia Maratona do Trevo", 5, "data", "31/01/2027", "21/02/2027"),  # prova adiada (comunicado oficial 29/12)
    ("Meia Maratona do Trevo", 5, "mes", "Janeiro", "Fevereiro"),
    ("Maratona Internacional de Praia Grande", 5, "link", "https://gominhasinscricoes.com.br/evento/3o-maratona-internacional-praia-grande", "https://www.ticketsports.com.br/e/3-MARATONA-INTERNACIONAL-PRAIA-GRANDE-87807"),  # inscrições migraram para a Ticket Sports (SBS, 28/12)
    ("Maratona Internacional de Praia Grande", 10, "link", "https://gominhasinscricoes.com.br/evento/3o-maratona-internacional-praia-grande", "https://www.ticketsports.com.br/e/3-MARATONA-INTERNACIONAL-PRAIA-GRANDE-87807"),  # inscrições migraram para a Ticket Sports (SBS, 28/12)
    ("Maratona Internacional de Praia Grande", 21, "link", "https://gominhasinscricoes.com.br/evento/3o-maratona-internacional-praia-grande", "https://www.ticketsports.com.br/e/3-MARATONA-INTERNACIONAL-PRAIA-GRANDE-87807"),  # inscrições migraram para a Ticket Sports (SBS, 28/12)
    ("Maratona Internacional de Praia Grande", 30, "link", "https://gominhasinscricoes.com.br/evento/3o-maratona-internacional-praia-grande", "https://www.ticketsports.com.br/e/3-MARATONA-INTERNACIONAL-PRAIA-GRANDE-87807"),  # inscrições migraram para a Ticket Sports (SBS, 28/12)
    ("Maratona Internacional de Praia Grande", 42, "link", "https://gominhasinscricoes.com.br/evento/3o-maratona-internacional-praia-grande", "https://www.ticketsports.com.br/e/3-MARATONA-INTERNACIONAL-PRAIA-GRANDE-87807"),  # inscrições migraram para a Ticket Sports (SBS, 28/12)
]

# Linhas a excluir após conferência manual: (rec, nome esperado, local esperado)
APAGAR_CONFERIDO = [
    ("recqzjsYdavCFHRYC", "Corrida da Enfermagem", "Lago Perucaba"),  # id 165: local errado; a prova é no Obelisco (id 4)
    ("recbEdPYzi0RBTu1f", "Corrida dos Bancários", ""),  # Aracaju 10 km, recadastro (AutoID 1019); fica o 848
    ("rec7pRy15ufiulGtl", "Corrida dos Bancários", ""),  # Aracaju 5 km, recadastro (AutoID 1020); fica o 849
    ("reccBGPrHnu2dmPsW", "Corrida Live Run", "Obelisco"),  # id 55 Live Run SP 10 km Set (fica o 230, org Live Run, mesmo link)
    ("recgQ7zJvlqRvr6em", "Corrida Live Run", "Shopping Analia Franco"),  # id 42 Live Run SP 5 km Ago (fica o 218)
    ("recHmobU9l4Wo2x2u", "Corrida Live Run", "Obelisco"),  # id 25 Live Run SP 5 km Jul, sem link (fica o 204)
    ("recS8wHoLKQk7jXft", "Blue Run", "Parque da Independência"),  # id 29 Blue Run 10 km jul SP = etapa Ipiranga (fica o 429)
    ("recCEuezsmiaxhfHa", "Blue Run", ""),  # id 681 Blue Run 10 km jul SP = etapa Ipiranga (fica o 429)
]

# Casos para CONFERIR (só imprime detalhes, não altera)
CONFERIR_IDS = [406, 407]


def sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFKD", t or "") if not unicodedata.combining(c)).lower().strip()


def listar():
    regs, params = [], {"pageSize": 100}
    while True:
        r = requests.get(URL, headers=H, params=params, timeout=30)
        r.raise_for_status()
        d = r.json()
        regs += d.get("records", [])
        if not d.get("offset"):
            return regs
        params["offset"] = d["offset"]


def descreve(reg):
    f = reg["fields"]
    return (f"rec={reg['id']} id={f.get('id')} | {f.get('nome')} | {f.get('km')} km | {f.get('data')} | "
            f"mes={f.get('mes')} | {f.get('cidade')}/{f.get('estado')} | org={f.get('organizador')} | link={f.get('link')}")


def main():
    regs = listar()
    print(f"Total de eventos: {len(regs)}")
    por_id = {}
    for reg in regs:
        por_id[reg["id"]] = reg
        if reg["fields"].get("id") is not None:
            por_id[reg["fields"]["id"]] = reg

    updates = []
    for ident, errado, certo in CORRECOES:
        reg = por_id.get(ident)
        if not reg:
            print(f"[NÃO ENCONTRADO] {ident}")
            continue
        atual = (reg["fields"].get("estado") or "").strip()
        if atual != errado:
            print(f"[IGNORADO] {ident}: estado atual '{atual}' (esperado '{errado}') — {descreve(reg)}")
            continue
        updates.append({"id": reg["id"], "fields": {"estado": certo}})
        print(f"[CORRIGIR] {errado} → {certo}: {descreve(reg)}")

    for cidade, errado, certo in CORRECAO_CIDADE:
        for reg in regs:
            f = reg["fields"]
            if sem_acento(f.get("cidade")) == cidade and (f.get("estado") or "").strip() == errado:
                updates.append({"id": reg["id"], "fields": {"estado": certo}})
                print(f"[CORRIGIR] {errado} → {certo}: {descreve(reg)}")

    for ident, campo, errado, certo in CORRECOES_CAMPOS:
        reg = por_id.get(ident)
        if not reg:
            print(f"[NÃO ENCONTRADO] {ident}")
            continue
        atual = (reg["fields"].get(campo) or "").strip()
        if (errado is None and atual) or (errado is not None and atual != errado):
            print(f"[IGNORADO] {ident} {campo}: valor atual '{atual}'")
            continue
        updates.append({"id": reg["id"], "fields": {campo: certo}})
        print(f"[CORRIGIR] {campo}: '{atual}' → '{certo}': {descreve(reg)}")

    for nome, km, campo, errado, certo in CORRECAO_POR_PROVA:
        for reg in regs:
            f = reg["fields"]
            try:
                km_ok = float(f.get("km") or 0) == float(km)
            except (TypeError, ValueError):
                km_ok = False
            if (f.get("nome") or "").strip() == nome and km_ok and (f.get(campo) or "").strip() == errado:
                updates.append({"id": reg["id"], "fields": {campo: certo}})
                print(f"[CORRIGIR] {campo}: '{errado}' → '{certo}': {descreve(reg)}")

    print("\n=== DUPLICADAS (nome + km + data + cidade) — só relatório ===")
    grupos = {}
    for reg in regs:
        f = reg["fields"]
        chave = (sem_acento(f.get("nome")), str(f.get("km")), (f.get("data") or "").strip(), sem_acento(f.get("cidade")))
        if chave[0]:
            grupos.setdefault(chave, []).append(reg)
    for chave, lst in sorted(grupos.items()):
        if len(lst) > 1:
            print(f"\n## {chave[0]} | {chave[1]} km | {chave[2]} | {chave[3]}")
            for reg in sorted(lst, key=lambda r: r.get("createdTime", "")):
                f = reg["fields"]
                extras = {k: v for k, v in f.items() if k not in ("nome", "km", "data", "mes", "cidade", "estado", "organizador", "link", "id")}
                print(f"   criado={reg.get('createdTime', '')[:10]} {descreve(reg)} | outros={extras}")

    print("\n-- Todas as linhas Blue Run:")
    for reg in regs:
        if "blue run" in sem_acento(reg["fields"].get("nome")):
            print("   " + descreve(reg) + f" | local={reg['fields'].get('local')}")

    print("\n=== BUSCA (só relatório) ===")
    cidades_busca = ["sorocaba", "campinas", "jundiai"]
    for reg in regs:
        f = reg["fields"]
        if sem_acento(f.get("cidade")) in cidades_busca and ("maratona" in sem_acento(f.get("nome")) or "jundia" in sem_acento(f.get("nome"))):
            print("   [BUSCA] " + descreve(reg))

    print("\n=== CASOS PARA CONFERIR (não alterados) ===")
    for ident in CONFERIR_IDS:
        reg = por_id.get(ident)
        print(descreve(reg) if reg else f"[NÃO ENCONTRADO] {ident}")
    print("\n-- Todas as linhas em cidade 'Bonito':")
    for reg in regs:
        if sem_acento(reg["fields"].get("cidade")) == "bonito":
            print("   " + descreve(reg))
    print("\n-- 'Circuito das Estações Primavera' com estado MA ou cidade Goiânia/São Luís:")
    for reg in regs:
        f = reg["fields"]
        if sem_acento(f.get("nome")).startswith("circuito das estacoes primavera") and (
            (f.get("estado") or "") == "MA" or sem_acento(f.get("cidade")) in ("goiania", "sao luis")):
            print("   " + descreve(reg))

    existentes = {(sem_acento(r["fields"].get("nome")), float(r["fields"].get("km") or 0), (r["fields"].get("data") or "").strip()) for r in regs}
    criar = [n for n in NOVOS if (sem_acento(n["nome"]), float(n["km"]), n["data"]) not in existentes]
    for n in NOVOS:
        st = "CRIAR" if n in criar else "JÁ EXISTE"
        print(f"[{st}] {n['nome']} | {n['km']} km | {n['data']} | {n['cidade']}/{n['estado']} | {n['organizador']}")
    if criar and not DRY_RUN:
        for i in range(0, len(criar), 10):
            r = requests.post(URL, headers=H, json={"records": [{"fields": f} for f in criar[i:i + 10]], "typecast": True}, timeout=30)
            if not r.ok:
                print(f"[ERRO criar] {r.status_code} {r.text[:200]}")
            r.raise_for_status()
        print(f"Criados: {len(criar)} ✓")

    print("\n=== EXCLUSÃO DE CÓPIAS EXATAS ===")
    apagar = []
    campos = ("nome", "km", "data", "cidade", "estado", "organizador", "link")
    for rec_del, rec_keep in DELETAR:
        a, b = por_id.get(rec_del), por_id.get(rec_keep)
        if not a:
            print(f"[JÁ NÃO EXISTE] {rec_del}")
            continue
        if not b:
            print(f"[MANTIDA - par não encontrado] {descreve(a)}")
            continue
        if any(a["fields"].get(c) != b["fields"].get(c) for c in campos):
            print(f"[MANTIDA - não é cópia exata] {descreve(a)}")
            continue
        apagar.append(rec_del)
        print(f"[APAGAR] {descreve(a)}  (fica {rec_keep})")
    for rec, nome, local in APAGAR_CONFERIDO:
        reg = por_id.get(rec)
        if not reg:
            print(f"[JÁ NÃO EXISTE] {rec}")
            continue
        f = reg["fields"]
        if (f.get("nome") or "").strip() == nome and (f.get("local") or "").strip() == local:
            apagar.append(rec)
            print(f"[APAGAR - conferida] {descreve(reg)} | local={f.get('local')}")
        else:
            print(f"[MANTIDA - dados mudaram] {descreve(reg)} | local={f.get('local')}")
    if apagar and not DRY_RUN:
        for i in range(0, len(apagar), 10):
            r = requests.delete(URL, headers=H, params=[("records[]", x) for x in apagar[i:i + 10]], timeout=30)
            if not r.ok:
                print(f"[ERRO apagar] {r.status_code} {r.text[:200]}")
            r.raise_for_status()
        print(f"Apagadas: {len(apagar)} ✓")

    print(f"\nTotal a corrigir: {len(updates)}")
    if DRY_RUN:
        print("DRY_RUN=1 → nada foi gravado.")
        return
    # junta campos da mesma linha num único update (a API não aceita a mesma linha 2x no lote)
    unidos = {}
    for u in updates:
        unidos.setdefault(u["id"], {}).update(u["fields"])
    updates = [{"id": k, "fields": v} for k, v in unidos.items()]
    for i in range(0, len(updates), 10):
        r = requests.patch(URL, headers=H, json={"records": updates[i:i + 10], "typecast": True}, timeout=30)
        if not r.ok:
            print(f"[ERRO] {r.status_code} {r.text[:200]}")
        r.raise_for_status()
    print("Gravado ✓")


if __name__ == "__main__":
    main()
