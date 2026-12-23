"""
KM Runners — Robô de manutenção de Eventos
Roda 1x por semana e:
  • Identifica eventos com data (DD/MM/AAAA) anterior a hoje
  • Troca a data por "Mês / Ano" da PRÓXIMA edição (padrão definido em 20/10/2026)
      ex.: 13/12/2026 → "Dezembro / 2027"; 05/01/2027 → "Janeiro / 2028"
  • Campo 'mes': preenche se vazio e PADRONIZA variações (ex.: "abril"/"Abril " → "Abril")
  • Datas com ano fora de 2025–2030 NÃO são alteradas: vão para o log como ALERTA
  • Padroniza datas "Mês/Ano" escritas fora do padrão (ex.: "Julho/2027" → "Julho / 2027")
  • DRY_RUN=1 → só lista o que mudaria, sem gravar nada
  • QUALIDADE DE DADOS (só alerta, nunca altera):
      - linhas DUPLICADAS (mesmo nome, km, data e cidade)
      - mesma CIDADE cadastrada com ESTADOS diferentes (ex.: Juiz de Fora como SP)
      - mesma PROVA (nome + data + cidade) com ESTADOS diferentes entre as distâncias
      - DATA fora do padrão (aceitos: "DD/MM/AAAA" ou "Mês / AAAA")
  • Escreve um resumo no "Summary" da execução do GitHub Actions
  • Gera cidades.json (fonte do dropdown dinâmico de cidades da BuscaPage)
  • Gera distancias.json (fonte do dropdown dinâmico de KM da BuscaPage)
  • Mantém intactos: nome, km, cidade, estado, zona, organizador, link
Variáveis de ambiente (GitHub Secrets):
  AIRTABLE_TOKEN     - Personal Access Token com escopo data.records:read + write
  AIRTABLE_BASE_ID   - ex: appmRv32Vt5S1UfbY
  AIRTABLE_TABLE     - nome da tabela de eventos (ex: Eventos)
"""
import os
import re
import json
import unicodedata
import requests
from datetime import datetime, date

AIRTABLE_TOKEN = os.environ["AIRTABLE_TOKEN"]
AIRTABLE_BASE_ID = os.environ["AIRTABLE_BASE_ID"]
AIRTABLE_TABLE = os.environ.get("AIRTABLE_TABLE", "Eventos")

# Nomes EXATOS das colunas no Airtable (ajuste se forem diferentes)
COL_DATA = "data"
COL_MES = "mes"
COL_REVISAR = "revisar"
COL_CIDADE = "cidade"
COL_KM = "km"

# Mapeamento mês → label que vai para a coluna 'mes'
# Mantemos consistência com o dropdown do Flutter (português, capitalizado)
NOMES_MESES = [
    "", "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
]

AIRTABLE_URL = f"https://api.airtable.com/v0/{AIRTABLE_BASE_ID}/{AIRTABLE_TABLE}"
HEADERS = {
    "Authorization": f"Bearer {AIRTABLE_TOKEN}",
    "Content-Type": "application/json",
}


def listar_todos_registros() -> list:
    """Lista todos os eventos, paginando se necessário."""
    registros = []
    params = {"pageSize": 100}
    while True:
        r = requests.get(AIRTABLE_URL, headers=HEADERS, params=params, timeout=30)
        r.raise_for_status()
        dados = r.json()
        registros.extend(dados.get("records", []))
        offset = dados.get("offset")
        if not offset:
            break
        params["offset"] = offset
    return registros


def parse_data(valor) -> date | None:
    """Aceita "DD/MM/AAAA" (formato real do campo data, que é single select)
    ou "AAAA-MM-DD". Retorna None se vazio, se já estiver em "Mês / Ano"
    ou se o formato for inválido."""
    if not valor or not isinstance(valor, str):
        return None
    texto = valor.strip()
    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(texto[:10], formato).date()
        except ValueError:
            continue
    return None


ANO_MIN, ANO_MAX = 2025, 2030
DRY_RUN = os.environ.get("DRY_RUN", "0") == "1"


def proxima_edicao(d: date) -> str:
    """13/12/2026 → 'Dezembro / 2027'"""
    return f"{NOMES_MESES[d.month]} / {d.year + 1}"


def atualizar_registros(updates: list):
    """PATCH em lotes de 10 (limite Airtable). 'updates' = [{id, fields}, ...]"""
    for i in range(0, len(updates), 10):
        lote = updates[i : i + 10]
        payload = {"records": lote, "typecast": True}  # typecast cria opção nova no select se faltar
        r = requests.patch(AIRTABLE_URL, headers=HEADERS, json=payload, timeout=30)
        if not r.ok:
            print(f"[ERRO] Lote {i}: {r.status_code} {r.text[:200]}")
        r.raise_for_status()


def _sem_acento(texto: str) -> str:
    """Remove acentos apenas para ordenação (mantém o nome original com acento)."""
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def gerar_cidades_json(registros: list):
    """Extrai cidades dos eventos, deduplica, ordena (ignorando acentos) e grava cidades.json."""
    cidades = {
        (reg.get("fields", {}).get(COL_CIDADE) or "").strip()
        for reg in registros
    }
    cidades.discard("")  # remove vazios
    cidades_ordenadas = sorted(cidades, key=_sem_acento)

    with open("cidades.json", "w", encoding="utf-8") as f:
        json.dump(cidades_ordenadas, f, ensure_ascii=False, indent=2)

    print(f"cidades.json gerado: {len(cidades_ordenadas)} cidades.")


def gerar_distancias_json(registros: list):
    """Extrai distâncias (km) únicas dos eventos, ordena numericamente e grava distancias.json."""
    distancias = set()
    for reg in registros:
        valor = reg.get("fields", {}).get(COL_KM)
        if valor is not None:
            try:
                distancias.add(float(valor))
            except (ValueError, TypeError):
                continue

    distancias_ordenadas = sorted(distancias)
    # Formata como "5km", "10km", "42km" etc, sem casas decimais desnecessárias
    labels = [
        f"{int(d)}km" if d == int(d) else f"{d}km"
        for d in distancias_ordenadas
    ]

    with open("distancias.json", "w", encoding="utf-8") as f:
        json.dump(labels, f, ensure_ascii=False, indent=2)

    print(f"distancias.json gerado: {len(labels)} distâncias.")


def _txt(v) -> str:
    return (str(v) if v is not None else "").strip()


def checar_qualidade(registros: list) -> list:
    """Retorna lista de alertas de qualidade de dados. Não altera nada."""
    alertas = []

    # 1) Duplicadas: mesmo nome + km + data + cidade
    vistos = {}
    for reg in registros:
        f = reg.get("fields", {})
        chave = (_txt(f.get("nome")).lower(), _txt(f.get(COL_KM)), _txt(f.get(COL_DATA)), _txt(f.get(COL_CIDADE)).lower())
        if not chave[0]:
            continue
        vistos.setdefault(chave, []).append(f.get("id", reg["id"]))
    for chave, ids in vistos.items():
        if len(ids) > 1:
            alertas.append(f"DUPLICADA ({len(ids)}x): {chave[0]} | {chave[1]} km | {chave[2]} | {chave[3]} | ids {ids}")

    # 2) Mesma cidade com estados diferentes -> aponta o estado minoritario
    por_cidade = {}
    for reg in registros:
        f = reg.get("fields", {})
        cid, uf = _txt(f.get(COL_CIDADE)), _txt(f.get("estado")).upper()
        if cid and uf:
            por_cidade.setdefault(_sem_acento(cid), {}).setdefault(uf, []).append((f.get("id", reg["id"]), _txt(f.get("nome"))))
    for cid, ufs in por_cidade.items():
        if len(ufs) > 1:
            principal = max(ufs, key=lambda u: len(ufs[u]))
            for uf, linhas in ufs.items():
                if uf != principal:
                    exemplos = "; ".join(f"id {i} {n}" for i, n in linhas[:3])
                    alertas.append(f"ESTADO SUSPEITO: cidade '{cid}' é {principal} em {len(ufs[principal])} linha(s), mas {uf} em {len(linhas)}: {exemplos}")

    # 3) Mesma prova na MESMA cidade (nome + data + cidade) com estados diferentes
    #    (circuitos como Live Run rodam em várias cidades na mesma data — isso é normal)
    por_prova = {}
    for reg in registros:
        f = reg.get("fields", {})
        nome, data_, cid, uf = _txt(f.get("nome")), _txt(f.get(COL_DATA)), _txt(f.get(COL_CIDADE)), _txt(f.get("estado")).upper()
        if nome and data_ and cid and uf:
            por_prova.setdefault((nome.lower(), data_, _sem_acento(cid)), {}).setdefault(uf, []).append(f.get("id", reg["id"]))
    for (nome, data_, cid), ufs in por_prova.items():
        if len(ufs) > 1:
            detalhe = ", ".join(f"{uf}: ids {ids[:5]}" for uf, ids in ufs.items())
            alertas.append(f"PROVA COM ESTADOS DIFERENTES: {nome} | {data_} | {cid} | {detalhe}")

    # 4) Data fora do padrão ("DD/MM/AAAA" ou "Mês / AAAA")
    padrao_mes_ano = re.compile(r"^(" + "|".join(NOMES_MESES[1:]) + r") / \d{4}$")
    padrao_data = re.compile(r"^\d{2}/\d{2}/\d{4}$")
    fora = {}
    for reg in registros:
        f = reg.get("fields", {})
        v = _txt(f.get(COL_DATA))
        if v and not padrao_data.match(v) and not padrao_mes_ano.match(v):
            fora.setdefault(v, []).append(f.get("id", reg["id"]))
    for v, ids in sorted(fora.items()):
        alertas.append(f"DATA FORA DO PADRÃO: '{v}' em {len(ids)} linha(s), ex.: ids {ids[:5]}")

    return alertas


def escrever_resumo_github(linhas: list):
    """Escreve no Summary da execucao do GitHub Actions (se disponivel)."""
    caminho = os.environ.get("GITHUB_STEP_SUMMARY")
    if not caminho:
        return
    with open(caminho, "a", encoding="utf-8") as f:
        f.write("\n".join(linhas) + "\n")


def _chave_mes(v) -> str:
    """'abril', 'Abril ', 'ABRIL', 'Março'/'Marco' -> 'abril'/'marco' (para comparar)."""
    t = unicodedata.normalize("NFKC", str(v or "")).replace("\u00a0", " ")
    return _sem_acento(re.sub(r"\s+", "", t))


MESES_CANON = {_chave_mes(m): m for m in NOMES_MESES[1:]}


def corrigir_mes(registros: list) -> dict:
    """Padroniza o campo 'mes' (ex.: 'abril' ou 'Abril ' -> 'Abril').
    Retorna {record_id: mes_correto} só das linhas que precisam mudar."""
    fixes = {}
    for reg in registros:
        atual = reg.get("fields", {}).get(COL_MES)
        if not atual:
            continue
        canon = MESES_CANON.get(_chave_mes(atual))
        if canon and atual != canon:
            fixes[reg["id"]] = canon
    return fixes


def corrigir_formato_data(registros: list) -> dict:
    """Padroniza datas no formato mês/ano: 'Julho/2027', 'Abril /2027', 'julho / 2027' -> 'Julho / 2027'.
    Não mexe em 'DD/MM/AAAA' nem em valores sem mês (ex.: '2027')."""
    padrao = re.compile(r"^\s*([^\d/]+?)\s*/\s*(\d{4})\s*$")
    fixes = {}
    for reg in registros:
        atual = reg.get("fields", {}).get(COL_DATA)
        if not isinstance(atual, str):
            continue
        m = padrao.match(atual)
        if not m:
            continue
        canon = MESES_CANON.get(_chave_mes(m.group(1)))
        if canon:
            novo = f"{canon} / {m.group(2)}"
            if novo != atual:
                fixes[reg["id"]] = novo
    return fixes


def main():
    hoje = date.today()
    todos = listar_todos_registros()
    print(f"Total de eventos na tabela: {len(todos)}")

    # Gera cidades.json e distancias.json SEMPRE (independe de haver eventos passados)
    gerar_cidades_json(todos)
    gerar_distancias_json(todos)

    updates = []
    resumo = {}     # "13/12/2026 → Dezembro / 2027" → quantidade
    alertas = []
    for reg in todos:
        fields = reg.get("fields", {})
        valor = fields.get(COL_DATA)
        data_atual = parse_data(valor)
        if not data_atual:
            continue  # vazio, já em "Mês / Ano" ou formato não reconhecido → ignora
        if not (ANO_MIN <= data_atual.year <= ANO_MAX):
            alertas.append(f"{fields.get('nome', '?')} | {fields.get(COL_CIDADE, '?')} | data '{valor}' (ano suspeito, não alterado)")
            continue
        if data_atual >= hoje:
            continue  # evento futuro → não mexer

        nova = proxima_edicao(data_atual)
        novos_campos = {COL_DATA: nova}
        # Só preenche o mes se estiver vazio (preserva edições manuais)
        if not (fields.get(COL_MES) or "").strip():
            novos_campos[COL_MES] = NOMES_MESES[data_atual.month]

        updates.append({"id": reg["id"], "fields": novos_campos})
        chave = f"{valor.strip()} → {nova}"
        resumo[chave] = resumo.get(chave, 0) + 1

    n_datas = len(updates)
    # Padroniza o campo 'mes' (variações de maiúscula/espaço viram o nome oficial)
    fixes_mes = corrigir_mes(todos)
    resumo_mes = {}
    por_id = {u["id"]: u for u in updates}
    for rid, canon in fixes_mes.items():
        antigo = next(r.get("fields", {}).get(COL_MES) for r in todos if r["id"] == rid)
        resumo_mes[f"'{antigo}' → '{canon}'"] = resumo_mes.get(f"'{antigo}' → '{canon}'", 0) + 1
        if rid in por_id:
            por_id[rid]["fields"][COL_MES] = canon
        else:
            u = {"id": rid, "fields": {COL_MES: canon}}
            updates.append(u)
            por_id[rid] = u
    for k, v in sorted(resumo_mes.items()):
        print(f"[MES] {k}: {v} linha(s)")

    # Padroniza o formato das datas "Mês / Ano"
    fixes_data = corrigir_formato_data(todos)
    resumo_fmt = {}
    for rid, novo in fixes_data.items():
        antigo = next(r.get("fields", {}).get(COL_DATA) for r in todos if r["id"] == rid)
        resumo_fmt[f"'{antigo}' → '{novo}'"] = resumo_fmt.get(f"'{antigo}' → '{novo}'", 0) + 1
        if rid in por_id:
            por_id[rid]["fields"][COL_DATA] = novo
        else:
            u = {"id": rid, "fields": {COL_DATA: novo}}
            updates.append(u)
            por_id[rid] = u
    for k, v in sorted(resumo_fmt.items()):
        print(f"[DATA] {k}: {v} linha(s)")

    for a in alertas:
        print(f"[ALERTA] {a}")

    qualidade = checar_qualidade(todos)
    for a in qualidade:
        print(f"[QUALIDADE] {a}")

    resumo_md = [
        "## Manutenção de eventos KM Runners",
        f"- Total de eventos: **{len(todos)}**",
        f"- Datas vencidas a atualizar: **{n_datas}**" + (" (simulação, nada gravado)" if DRY_RUN else ""),
    ]
    resumo_md += [f"  - {k}: {v}" for k, v in sorted(resumo.items())]
    resumo_md.append(f"- Campo mes padronizado: **{len(fixes_mes)}** linha(s)")
    resumo_md += [f"  - {k}: {v}" for k, v in sorted(resumo_mes.items())]
    resumo_md.append(f"- Formato de data padronizado: **{len(fixes_data)}** linha(s)")
    resumo_md += [f"  - {k}: {v}" for k, v in sorted(resumo_fmt.items())]
    resumo_md.append(f"- Datas com ano suspeito (não alteradas): **{len(alertas)}**")
    resumo_md += [f"  - {a}" for a in alertas]
    resumo_md.append(f"- Alertas de qualidade de dados: **{len(qualidade)}**")
    resumo_md += [f"  - {a}" for a in qualidade[:60]]
    if len(qualidade) > 60:
        resumo_md.append(f"  - ... e mais {len(qualidade) - 60} (ver log)")
    escrever_resumo_github(resumo_md)

    if not updates:
        print("Nada a atualizar (datas e meses em dia) ✓")
        return

    print(f"Eventos a atualizar: {len(updates)}")
    for chave, qtd in sorted(resumo.items()):
        print(f"  {chave}: {qtd} linha(s)")

    if DRY_RUN:
        print("DRY_RUN=1 → nada foi gravado.")
        return

    atualizar_registros(updates)
    print(f"Atualização concluída em {datetime.now().isoformat()}")


if __name__ == "__main__":
    main()
