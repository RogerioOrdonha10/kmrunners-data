"""
KM Runners — Robô de manutenção de Eventos
Roda 1x por semana e:
  • Identifica eventos com data (DD/MM/AAAA) anterior a hoje
  • Troca a data por "Mês / Ano" da PRÓXIMA edição (padrão definido em 20/10/2026)
      ex.: 13/12/2026 → "Dezembro / 2027"; 05/01/2027 → "Janeiro / 2028"
  • NÃO mexe no campo 'mes' (só preenche se estiver vazio)
  • Datas com ano fora de 2025–2030 NÃO são alteradas: vão para o log como ALERTA
  • DRY_RUN=1 → só lista o que mudaria, sem gravar nada
  • Gera cidades.json (fonte do dropdown dinâmico de cidades da BuscaPage)
  • Gera distancias.json (fonte do dropdown dinâmico de KM da BuscaPage)
  • Mantém intactos: nome, km, cidade, estado, zona, organizador, link
Variáveis de ambiente (GitHub Secrets):
  AIRTABLE_TOKEN     - Personal Access Token com escopo data.records:read + write
  AIRTABLE_BASE_ID   - ex: appmRv32Vt5S1UfbY
  AIRTABLE_TABLE     - nome da tabela de eventos (ex: Eventos)
"""
import os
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

    for a in alertas:
        print(f"[ALERTA] {a}")

    if not updates:
        print("Nenhum evento passado encontrado. Tabela em dia ✓")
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
