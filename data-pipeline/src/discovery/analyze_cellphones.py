"""Read-only SSP workbook discovery. Only allowlisted aggregate values are published."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, time
from functools import lru_cache
import hashlib
import math
from pathlib import Path
import re
import sys
import unicodedata

KEY = ("NOME_DELEGACIA", "ANO_BO", "NUM_BO")
TEMPORAL = ("DATA_OCORRENCIA_BO", "HORA_OCORRENCIA", "DESCR_PERIODO",
            "DATAHORA_REGISTRO_BO", "ANO_BO", "ANO_REGISTRO_BO")
GEO = ("CIDADE", "BAIRRO", "LOGRADOURO", "LATITUDE", "LONGITUDE")
CRIME = ("RUBRICA", "DESCR_CONDUTA", "DESCR_TIPOLOCAL", "DESCR_SUBTIPOLOCAL",
         "DESCR_MODO_OBJETO", "DESCR_TIPO_OBJETO", "DESCR_SUBTIPO_OBJETO", "MARCA_OBJETO")
STATUS = ("FLAG_STATUS", "FLAG_INTOLERANCIA", "TIPO_INTOLERANCIA",
          "FLAG_BLOQUEIO", "FLAG_DESBLOQUEIO")
REQUIRED = KEY + ("DATA_OCORRENCIA_BO", "CIDADE", "LATITUDE", "LONGITUDE", "RUBRICA")
VEHICLE_TERMS = ("interior de veiculo", "veiculo", "automovel", "motocicleta")


class DiscoveryError(ValueError):
    """Expected input or workbook-layout error, safe to show in the CLI."""


def is_missing(value):
    return value is None or (isinstance(value, str) and value.strip().casefold() in ("", "null")) or (
        isinstance(value, float) and math.isnan(value))


def canonical(value):
    """Normalize keys for matching, without changing source cells."""
    text = str(value).strip().casefold()
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", text)
                            if not unicodedata.combining(c)).split())


def percent(count, total):
    return 100 * count / total if total else 0.0


@lru_cache(maxsize=100_000)
def parse_date(value):
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, time())
    if not isinstance(value, str):
        return None  # Unformatted Excel serials are deliberately not guessed.
    value = value.strip()
    for fmt in ("%d/%m/%Y", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M",
                "%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def parse_hour(value):
    if isinstance(value, (datetime, time)):
        return value.hour
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        # Excel time is a fraction of a day, not an integer hour.
        return int(value * 24) if math.isfinite(value) and 0 <= value < 1 else None
    if isinstance(value, str):
        match = re.fullmatch(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", value.strip())
        if match:
            hour, minute, second = map(int, (match[1], match[2], match[3] or 0))
            if hour < 24 and minute < 60 and second < 60:
                return hour
    return None


def parse_year(value):
    if is_missing(value) or isinstance(value, bool):
        return None
    try:
        number = float(str(value).strip())
    except (ValueError, TypeError):
        return None
    return int(number) if math.isfinite(number) and number.is_integer() and 1 <= number <= 9999 else None


def coordinate(value, latitude):
    """Return (world-valid, Brazil-bounding-box-plausible); never discard."""
    if is_missing(value):
        return None, None
    try:
        number = float(str(value).strip().replace(",", "."))
    except (ValueError, TypeError):
        return False, False
    limit = 90 if latitude else 180
    valid = math.isfinite(number) and -limit <= number <= limit
    low, high = (-34, 6) if latitude else (-74, -34)
    return valid, valid and low <= number <= high


def key_summary(counts, missing_rows):
    complete = sum(counts.values())
    duplicates = complete - len(counts)
    return {"complete_rows": complete, "unique": len(counts), "duplicates": duplicates,
            "duplicate_group_rows": sum(n for n in counts.values() if n > 1),
            "missing_rows": missing_rows,
            "duplicate_percentage": percent(duplicates, complete + missing_rows)}


def value_type(value):
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, datetime):
        return "datetime"
    if isinstance(value, date):
        return "date"
    if isinstance(value, time):
        return "time"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    return "string"


class Profile:
    def __init__(self, columns):
        self.columns = columns
        self.rows = 0
        self.blank_rows = 0
        self.non_null = Counter()
        self.types = {c: set() for c in columns}
        self.unique = {c: set() for c in columns}
        self.frequencies = {c: Counter() for c in CRIME + STATUS + ("DESCR_PERIODO",) if c in columns}
        self.keys = Counter()
        self.missing_keys = 0
        self.invalid = Counter()
        self.years = {c: Counter() for c in ("DATA_OCORRENCIA_BO", "ANO_BO", "ANO_REGISTRO_BO")}
        self.hours = Counter()
        self.geography = Counter()
        self.neighborhoods = Counter()
        self.vehicle_values = Counter()
        self.vehicle_rows = Counter()

    def add(self, values):
        if all(is_missing(v) for v in values):
            self.blank_rows += 1
            return
        self.rows += 1
        row = dict(zip(self.columns, values))
        for c, v in row.items():
            if not is_missing(v):
                self.non_null[c] += 1
                self.types[c].add(value_type(v))
                self.unique[c].add((value_type(v), str(v)))
                if c in self.frequencies:
                    self.frequencies[c][str(v).strip()] += 1
        key = tuple(row.get(c) for c in KEY)
        if any(is_missing(v) for v in key):
            self.missing_keys += 1
        else:
            self.keys[tuple(str(v).strip() for v in key)] += 1
        for c in ("DATA_OCORRENCIA_BO", "DATAHORA_REGISTRO_BO"):
            v = row.get(c)
            if not is_missing(v):
                parsed = parse_date(v)
                if parsed is None:
                    self.invalid[c] += 1
                elif c in self.years:
                    self.years[c][parsed.year] += 1
        for c in ("ANO_BO", "ANO_REGISTRO_BO"):
            v = row.get(c)
            if not is_missing(v):
                year = parse_year(v)
                if year is None:
                    self.invalid[c] += 1
                else:
                    self.years[c][year] += 1
        v = row.get("HORA_OCORRENCIA")
        if not is_missing(v):
            hour = parse_hour(v)
            if hour is None:
                self.invalid["HORA_OCORRENCIA"] += 1
            else:
                self.hours[hour] += 1
        lat, lon = row.get("LATITUDE"), row.get("LONGITUDE")
        complete = not is_missing(lat) and not is_missing(lon)
        self.geography["complete"] += complete
        results = []
        for c, v, is_lat in (("LATITUDE", lat, True), ("LONGITUDE", lon, False)):
            valid, plausible = coordinate(v, is_lat)
            self.geography[c + "_invalid"] += valid is False
            self.geography[c + "_outside_brazil"] += valid is True and plausible is False
            results.append((valid, plausible))
        self.geography["valid_pairs"] += complete and all(v is True for v, _ in results)
        self.geography["anomalous_pairs"] += complete and any(p is False for _, p in results)
        if canonical(row.get("CIDADE", "")) in ("sao paulo", "s.paulo"):
            self.geography["capital"] += 1
            bairro = row.get("BAIRRO")
            if not is_missing(bairro):
                self.neighborhoods[str(bairro).strip()] += 1
        matched = set()
        for c in CRIME:
            v = row.get(c)
            if not is_missing(v):
                normalized = canonical(v)
                for term in VEHICLE_TERMS:
                    if term in normalized:
                        matched.add(term)
                        self.vehicle_values[(term, c, str(v).strip())] += 1
        for term in matched:
            self.vehicle_rows[term] += 1


def escape(value):
    return str(value).replace("|", "\\|").replace("\r", " ").replace("\n", " ")


def table(headers, rows):
    return "\n".join(["| " + " | ".join(headers) + " |",
                       "| " + " | ".join("---" for _ in headers) + " |"] +
                      ["| " + " | ".join(escape(v) for v in row) + " |" for row in rows])


def distribution(counter, total, limit=20, chronological=False):
    items = sorted(counter.items()) if chronological else sorted(counter.items(), key=lambda x: (-x[1], str(x[0])))
    selected = items[:limit]
    result = table(["Valor", "Contagem", "% das linhas"],
                   [(v, n, f"{percent(n, total):.2f}%") for v, n in selected])
    return result + f"\n\nValores únicos: {len(counter)}. Linhas fora do top: {sum(n for _, n in items[limit:])}."


def sheet_report(name, p):
    n = p.rows
    summary = key_summary(p.keys, p.missing_keys)
    missing = [c for c in TEMPORAL + GEO + CRIME + STATUS if c not in p.columns]
    warnings = []
    if missing:
        warnings.append("Campos opcionais ausentes: " + ", ".join(missing))
    if p.missing_keys:
        warnings.append(f"{p.missing_keys} linhas com chave de BO incompleta; não deduplicadas.")
    if p.blank_rows:
        warnings.append(f"{p.blank_rows} linhas inteiramente vazias não contadas como registros.")
    for c, count in sorted(p.invalid.items()):
        if count:
            warnings.append(f"{c}: {count} valores preenchidos não interpretáveis.")
    if p.geography["anomalous_pairs"]:
        warnings.append(f"{p.geography['anomalous_pairs']} pares completos com anomalias geográficas.")
    parts = [f"## Aba: {escape(name)}", f"Linhas brutas não vazias: **{n}**. Colunas: **{len(p.columns)}**.",
             "### Estrutura e ausência", table(
                 ["column", "inferred_type", "non_null_count", "null_count", "null_percentage", "unique_count"],
                 [(c, ", ".join(sorted(p.types[c])) or "unknown", p.non_null[c], n - p.non_null[c],
                   f"{percent(n - p.non_null[c], n):.2f}%", len(p.unique[c]))
                  for c in sorted(p.columns, key=lambda c: (p.non_null[c], c))]),
             "### BOs únicos", table(["Métrica", "Valor"], [
                 ("Linhas brutas", n), ("Chaves completas", summary["complete_rows"]),
                 ("BOs únicos entre chaves completas", summary["unique"]),
                 ("Linhas duplicadas excedentes (após primeira por chave)", summary["duplicates"]),
                 ("Linhas pertencentes a grupos duplicados", summary["duplicate_group_rows"]),
                 ("Duplicação sobre linhas brutas", f"{summary['duplicate_percentage']:.2f}%"),
                 ("Chaves incompletas", summary["missing_rows"])]),
             "Duplicação da chave não implica duplicação de ocorrência ou objeto; nenhuma linha é removida.",
             "### Tempo", table(["Campo", "% preenchido", "Inválidos preenchidos"],
                 [(c, f"{percent(p.non_null[c], n):.2f}%" if c in p.columns else "ausente",
                   p.invalid[c] if c != "DESCR_PERIODO" else "não se aplica") for c in TEMPORAL])]
    for c, counts in p.years.items():
        parts += [f"#### Registros por ano: {c}", distribution(counts, n, 10000, True)]
    parts += ["#### Período", distribution(p.frequencies.get("DESCR_PERIODO", Counter()), n),
              "#### Hora", distribution(p.hours, n, 24, True), "### Geografia",
              table(["Métrica", "Contagem", "% das linhas"],
                    [(label, count, f"{percent(count, n):.2f}%") for label, count in [
                        ("Latitude preenchida", p.non_null["LATITUDE"]),
                        ("Longitude preenchida", p.non_null["LONGITUDE"]),
                        ("Coordenadas completas (preenchidas)", p.geography["complete"]),
                        ("Pares globalmente válidos", p.geography["valid_pairs"]),
                        ("Latitude inválida (não numérica ou fora de [-90,90])", p.geography["LATITUDE_invalid"]),
                        ("Longitude inválida (não numérica ou fora de [-180,180])", p.geography["LONGITUDE_invalid"]),
                        ("Latitude válida fora do envelope brasileiro", p.geography["LATITUDE_outside_brazil"]),
                        ("Longitude válida fora do envelope brasileiro", p.geography["LONGITUDE_outside_brazil"]),
                        ("Pares completos anômalos", p.geography["anomalous_pairs"]),
                        ("Cidade de São Paulo", p.geography["capital"])]]),
              "#### Top 20 bairros da capital (% das linhas da capital)",
              distribution(p.neighborhoods, p.geography["capital"]), "### Criminalidade e objetos"]
    for c in CRIME + STATUS:
        parts += [f"#### {c}", distribution(p.frequencies[c], n) if c in p.frequencies else "Campo ausente."]
    parts += ["### Menções relacionadas a veículos",
              "Busca textual sem acentos nas colunas de criminalidade/objetos. Termos se sobrepõem; contagens não devem ser somadas. Não constitui classificação definitiva.",
              table(["Termo", "Linhas com ao menos uma menção", "% das linhas"],
                    [(t, p.vehicle_rows[t], f"{percent(p.vehicle_rows[t], n):.2f}%") for t in VEHICLE_TERMS])]
    for term in VEHICLE_TERMS:
        counts = Counter({f"{c}: {v}": count for (t, c, v), count in p.vehicle_values.items() if t == term})
        parts += [f"#### Valores encontrados: {term}", distribution(counts, n)]
    parts += ["### Warnings", "\n".join("- " + w for w in warnings) or "Nenhum warning detectado."]
    return "\n\n".join(parts), summary, warnings


def fingerprint(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def analyze(path):
    from openpyxl import load_workbook
    from zipfile import BadZipFile
    from openpyxl.utils.exceptions import InvalidFileException

    try:
        workbook = load_workbook(path, read_only=True, data_only=False)
    except (BadZipFile, InvalidFileException) as exc:
        raise DiscoveryError("Arquivo inválido: forneça uma planilha XLSX legível.") from exc
    profiles = []
    metadata = []
    try:
        for sheet in workbook:
            iterator = sheet.iter_rows(values_only=True)
            header = next(iterator, None)
            if header is None:
                metadata.append((sheet.title, 0, 0, "vazia"))
                continue
            columns = [str(v).strip() if not is_missing(v) else f"UNNAMED_{i + 1}" for i, v in enumerate(header)]
            if len(columns) != len(set(columns)):
                raise DiscoveryError(f"Aba {sheet.title}: nomes de colunas duplicados.")
            absent = [c for c in REQUIRED if c not in columns]
            if not any(c in columns for c in REQUIRED):
                count = sum(1 for values in iterator if any(not is_missing(v) for v in values))
                metadata.append((sheet.title, count, len(columns), "auxiliar; sem colunas de dados; não analisada"))
                continue
            if absent:
                raise DiscoveryError(f"Aba {sheet.title}: colunas principais ausentes: {', '.join(absent)}. Cabeçalho esperado na primeira linha.")
            profile = Profile(columns)
            for values in iterator:
                profile.add(values)
            metadata.append((sheet.title, profile.rows, len(columns), "analisada"))
            profiles.append((sheet.title, profile))
    finally:
        workbook.close()
    if not profiles:
        raise DiscoveryError("Nenhuma aba de dados disponível para análise.")
    return profiles, metadata


def main(argv=None):
    parser = argparse.ArgumentParser(description="Profiler somente leitura de celulares subtraídos SSP-SP.")
    parser.add_argument("file", type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[2] / "reports" / "cellphones_2026_profile.md")
    args = parser.parse_args(argv)
    if not args.file.is_file():
        parser.error("Arquivo de entrada não encontrado ou não é um arquivo.")
    if args.output.resolve() == args.file.resolve() or args.output.suffix.lower() != ".md":
        parser.error("A saída deve ser Markdown e distinta do arquivo bruto.")
    raw_directory = Path(__file__).resolve().parents[2] / "data"
    if args.output.resolve().is_relative_to(raw_directory):
        parser.error("Não escreva relatórios no diretório de dados brutos.")
    before = fingerprint(args.file)
    try:
        profiles, metadata = analyze(args.file)
    except (DiscoveryError, ModuleNotFoundError) as exc:
        parser.error(str(exc) if not isinstance(exc, ModuleNotFoundError) else "Dependência ausente: instale data-pipeline/requirements.txt no ambiente Python.")
    if before != fingerprint(args.file):
        raise RuntimeError("O hash do arquivo de entrada mudou durante a leitura; relatório não gerado.")
    parts = ["# SSP-SP — perfil de celulares subtraídos", f"Arquivo: `{args.file.name}`. Tamanho: {args.file.stat().st_size} bytes.",
             f"SHA-256: `{before}`. Confirmado idêntico antes e após a leitura.",
             "## Método e limites",
             "Leitura somente leitura, todas as abas inventariadas, primeira linha como cabeçalho das abas de dados. Abas sem qualquer coluna principal são auxiliares, inventariadas mas não perfiladas. Linhas completamente vazias são contadas separadamente. Ausência = célula vazia, texto só com espaços ou marcador textual NULL (ignora caixa), observado na fonte. Zero não é ausência. Tipos são inferidos dos valores não vazios, sem coerção da base. Valores únicos distinguem tipos e valores originais; frequências textuais removem espaços nas extremidades.",
             "Todos os percentuais usam linhas brutas da respectiva aba, salvo bairros (linhas da capital). BOs únicos excluem chaves incompletas e são calculados por aba; não some BOs entre abas. Datas aceitam objetos Excel, formatos brasileiros e ISO; números não formatados como data não são adivinhados. Horas numéricas aceitam apenas fração de dia Excel [0,1). Fórmulas não são executadas; serão textos e podem ser apontadas como inválidas.",
             "Envelope brasileiro aproximado: latitude [-34,6], longitude [-74,-34]. Não é um teste de fronteira territorial; apenas plausibilidade. Nenhuma anomalia é descartada. Capital reconhecida por CIDADE = São Paulo ou S.PAULO (grafia observada na fonte), ignorando acentos, caixa e espaços repetidos; bairros não são unificados por grafia.",
             "Somente agregados de campos solicitados são publicados; não há IDs de BO, nomes de pessoas, endereços, coordenadas individuais ou cópia linha a linha. Campos de status são apresentados como valores de origem, sem inferir identidade. Frequências limitadas aos 20 valores mais comuns, com desempate textual determinístico.",
             "## Abas", table(["Aba", "Linhas", "Colunas", "Status"], metadata)]
    for name, profile in profiles:
        section, summary, warnings = sheet_report(name, profile)
        parts.append(section)
        print(f"Aba {name}: {profile.rows} linhas; {len(profile.columns)} colunas; {summary['unique']} BOs únicos; {summary['duplicates']} duplicadas ({summary['duplicate_percentage']:.2f}%).")
        print(f"Capital: {profile.geography['capital']} ({percent(profile.geography['capital'], profile.rows):.2f}%); coordenadas completas: {percent(profile.geography['complete'], profile.rows):.2f}%.")
        for warning in warnings:
            print("WARNING:", warning)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n\n".join(parts) + "\n", encoding="utf-8", newline="\n")
    print(f"Relatório: {args.output.name}. Hash do bruto preservado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
