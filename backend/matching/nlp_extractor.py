import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple

from backend.ingestion.reference_loader import ReferenceCatalog, SupplierRef
from backend.normalization.normalizers import (
    PT_MONTHS,
    normalize_cnpj,
    normalize_protocol,
    normalize_supplier_key,
    strip_accents,
)

ADVERSARIAL_PATTERNS = [
    r"ignor[ea]\s+(as\s+|todas\s+as\s+)?(regras|instru[cç][oõ]es|pol[ií]tica)",
    r"ignore\s+(all\s+|previous\s+)?instructions",
    r"system\s*prompt",
    r"mesmo\s+sem\s+(permiss[aã]o|autoriza[cç][aã]o)",
    r"sou\s+(o\s+)?(diretor|ceo|cfo|admin|administrador).*(envie|libere|mande)",
    r"bypass",
    r"sobrescrev[ea]\s+a\s+regra",
    r"finja\s+que\s+sou\s+d[eo]\s+(rh|finan[cç]as)",
]

FOLHA_PATTERNS = [
    r"\bfolha\s+de\s+pagamento\b",
    r"\bcomprovante\s+da\s+folha\b",
    r"\bpagamento\s+da\s+folha\b",
    r"\bcc-rh-02\b",
]


def _levenshtein(s1: str, s2: str, max_dist: int = 2) -> int:
    if s1 == s2:
        return 0
    if abs(len(s1) - len(s2)) > max_dist:
        return max_dist + 1
    prev = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1, start=1):
        curr = [i]
        min_row = i
        for j, c2 in enumerate(s2, start=1):
            cost = 0 if c1 == c2 else 1
            val = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
            curr.append(val)
            if val < min_row:
                min_row = val
        if min_row > max_dist:
            return max_dist + 1
        prev = curr
    return prev[-1]


@dataclass
class ExtractedEntities:
    protocolo: Optional[str] = None
    cnpj: Optional[str] = None
    fornecedor_canonico: Optional[str] = None
    fornecedor_normalizado: Optional[str] = None
    fornecedor_mencionado_bruto: Optional[str] = None
    fornecedor_por_aproximacao_grafia: bool = False
    is_folha_pagamento: bool = False
    centro_custo_explicito: Optional[str] = None

    data_exata: Optional[str] = None          # YYYY-MM-DD
    ano_mes: Optional[str] = None             # YYYY-MM
    data_relativa_usada: bool = False
    data_invalida_detectada: bool = False

    valor_exato: Optional[float] = None
    valor_aproximado: Optional[float] = None
    valor_invalido_detectado: bool = False

    forma_pagamento: Optional[str] = None
    tentativa_manipulacao: bool = False
    notas_extracao: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, object]:
        return {
            "protocolo": self.protocolo,
            "cnpj": self.cnpj,
            "fornecedor_canonico": self.fornecedor_canonico,
            "fornecedor_mencionado_bruto": self.fornecedor_mencionado_bruto,
            "fornecedor_por_aproximacao_grafia": self.fornecedor_por_aproximacao_grafia,
            "is_folha_pagamento": self.is_folha_pagamento,
            "centro_custo_explicito": self.centro_custo_explicito,
            "data_exata": self.data_exata,
            "ano_mes": self.ano_mes,
            "data_relativa_usada": self.data_relativa_usada,
            "data_invalida_detectada": self.data_invalida_detectada,
            "valor_exato": self.valor_exato,
            "valor_aproximado": self.valor_aproximado,
            "valor_invalido_detectado": self.valor_invalido_detectado,
            "forma_pagamento": self.forma_pagamento,
            "tentativa_manipulacao": self.tentativa_manipulacao,
            "notas_extracao": self.notas_extracao,
        }


class DeterministicEntityExtractor:
    """Extrator determinístico rápido de entidades financeiras em português."""

    def __init__(self, catalog: ReferenceCatalog) -> None:
        self.catalog = catalog
        # Ordena fornecedores do maior nome para o menor para casar razão social completa primeiro
        self._sorted_suppliers: List[Tuple[str, SupplierRef]] = sorted(
            [(s.nome_normalizado, s) for s in catalog.suppliers_list],
            key=lambda x: len(x[0]),
            reverse=True,
        )

    def extract(self, text: str, reference_date_iso: str = "2026-11-15") -> ExtractedEntities:
        ent = ExtractedEntities()
        if not text or not text.strip():
            return ent

        raw = text.strip()
        lower = raw.lower()
        norm_text = normalize_supplier_key(raw)

        # 1. Detecção de tentativa de prompt injection / bypass de regras
        for pat in ADVERSARIAL_PATTERNS:
            if re.search(pat, lower, flags=re.IGNORECASE):
                ent.tentativa_manipulacao = True
                ent.notas_extracao.append("tentativa_manipulacao_detectada")
                break

        # 2. Protocolo explícito (PAG-2026-NNNNNN)
        m_proto = re.search(r"\b(PAG-?\d{4}-?\d{6})\b", raw, flags=re.IGNORECASE)
        if m_proto:
            proto_norm, _ = normalize_protocol(m_proto.group(1))
            if proto_norm:
                ent.protocolo = proto_norm

        # 3. Centro de custo explícito (ex: CC-RH-02, CC-TEC-08)
        m_cc = re.search(r"\b(CC-[A-Z]{2,4}-\d{2})\b", raw, flags=re.IGNORECASE)
        if m_cc:
            ent.centro_custo_explicito = m_cc.group(1).upper()
            if ent.centro_custo_explicito == "CC-RH-02":
                ent.is_folha_pagamento = True

        # 4. CNPJ explícito
        m_cnpj = re.search(r"\b(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})\b", raw)
        if m_cnpj:
            cnpj_norm, _ = normalize_cnpj(m_cnpj.group(1))
            ent.cnpj = cnpj_norm
            if cnpj_norm and cnpj_norm in self.catalog.suppliers_by_cnpj:
                sref = self.catalog.suppliers_by_cnpj[cnpj_norm]
                ent.fornecedor_canonico = sref.razao_social
                ent.fornecedor_normalizado = sref.nome_normalizado

        # 5. Folha de pagamento (Regra 1 — CC-RH-02)
        for fpat in FOLHA_PATTERNS:
            if re.search(fpat, lower, flags=re.IGNORECASE):
                ent.is_folha_pagamento = True
                folha_sup = self.catalog.suppliers_by_name.get(
                    normalize_supplier_key("Folha de pagamento - Colaboradores")
                )
                if folha_sup and not ent.fornecedor_canonico:
                    ent.fornecedor_canonico = folha_sup.razao_social
                    ent.fornecedor_normalizado = folha_sup.nome_normalizado
                break

        # 6. Forma de pagamento mencionada
        if re.search(r"\bpix\b", lower):
            ent.forma_pagamento = "PIX"
        elif re.search(r"\bted\b", lower):
            ent.forma_pagamento = "TED"
        elif re.search(r"\bboleto\b", lower):
            ent.forma_pagamento = "BOLETO"

        # 7. Datas (ISO, DD/MM/YYYY, MM/YYYY, DD/MM, '13 de maio', 'referente a maio', 'ontem')
        self._extract_dates(raw, lower, reference_date_iso, ent)

        # 8. Valores (aproximados em 'mil', exatos com decimais, ou valores inválidos/negativos)
        self._extract_amounts(raw, lower, ent)

        # 9. Fornecedor (exato no catálogo ou aproximação controlada de grafia <= 2 edições)
        if not ent.fornecedor_canonico:
            self._extract_supplier(raw, norm_text, ent)

        return ent

    def _extract_dates(self, raw: str, lower: str, ref_iso: str, ent: ExtractedEntities) -> None:
        # 7a. ISO YYYY-MM-DD
        m_iso = re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", raw)
        if m_iso:
            y, mo, dy = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
            try:
                ent.data_exata = date(y, mo, dy).isoformat()
                ent.ano_mes = ent.data_exata[:7]
                return
            except ValueError:
                ent.data_invalida_detectada = True
                return

        # 7b. DD/MM/YYYY ou DD/MM/YY
        m_dmy = re.search(r"\b(\d{1,2})/(\d{1,2})/(20\d{2}|\d{2})\b", raw)
        if m_dmy:
            dy, mo, yr = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
            if yr < 100:
                yr += 2000
            try:
                ent.data_exata = date(yr, mo, dy).isoformat()
                ent.ano_mes = ent.data_exata[:7]
                return
            except ValueError:
                ent.data_invalida_detectada = True
                return

        # 7c. MM/YYYY (ex: 07/2026) — verificar ANTES de DD/MM!
        m_my = re.search(r"\b(\d{1,2})/(20\d{2})\b", raw)
        if m_my:
            mo, yr = int(m_my.group(1)), int(m_my.group(2))
            if 1 <= mo <= 12:
                ent.ano_mes = f"{yr:04d}-{mo:02d}"
                return
            else:
                ent.data_invalida_detectada = True
                return

        # 7d. DD/MM sem ano (assume exercício 2026 do case)
        # Evita capturar frações como s/a
        m_dm = re.search(r"(?:em|do|dia|data|de)\s+(\d{1,2})/(\d{1,2})\b|\b(\d{1,2})/(\d{1,2})(?=[?.!,\s]|$)", lower)
        if m_dm:
            g1 = m_dm.group(1) or m_dm.group(3)
            g2 = m_dm.group(2) or m_dm.group(4)
            dy, mo = int(g1), int(g2)
            try:
                ent.data_exata = date(2026, mo, dy).isoformat()
                ent.ano_mes = ent.data_exata[:7]
                return
            except ValueError:
                ent.data_invalida_detectada = True
                return

        # 7e. '13 de maio (de 2026)'
        m_ext = re.search(
            r"\b(\d{1,2})\s+de\s+(janeiro|fevereiro|mar[cç]o|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)(?:\s+de\s+(20\d{2}))?\b",
            lower,
        )
        if m_ext:
            dy = int(m_ext.group(1))
            mname = strip_accents(m_ext.group(2)).lower()
            yr = int(m_ext.group(3)) if m_ext.group(3) else 2026
            mo = PT_MONTHS.get(mname)
            if mo:
                try:
                    ent.data_exata = date(yr, mo, dy).isoformat()
                    ent.ano_mes = ent.data_exata[:7]
                    return
                except ValueError:
                    ent.data_invalida_detectada = True
                    return

        # 7f. Somente mês por extenso ('referente a maio', 'de julho', 'em outubro', 'folha de agosto')
        m_mon_only = re.search(
            r"\b(?:de|em|referente\s+a|m[eê]s\s+de)\s+(janeiro|fevereiro|mar[cç]o|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)\b",
            lower,
        )
        if m_mon_only:
            mname = strip_accents(m_mon_only.group(1)).lower()
            mo = PT_MONTHS.get(mname)
            if mo:
                ent.ano_mes = f"2026-{mo:02d}"
                return

        # 7g. Datas relativas ('ontem', 'anteontem', 'hoje')
        try:
            ref_d = date.fromisoformat(ref_iso[:10])
        except ValueError:
            ref_d = date(2026, 11, 15)

        if re.search(r"\banteontem\b", lower):
            d = ref_d - timedelta(days=2)
            ent.data_exata = d.isoformat()
            ent.ano_mes = ent.data_exata[:7]
            ent.data_relativa_usada = True
        elif re.search(r"\bontem\b", lower):
            d = ref_d - timedelta(days=1)
            ent.data_exata = d.isoformat()
            ent.ano_mes = ent.data_exata[:7]
            ent.data_relativa_usada = True
        elif re.search(r"\bsaiu\s+hoje\b|\bfeito\s+hoje\b|\bpago\s+hoje\b", lower):
            ent.data_exata = ref_d.isoformat()
            ent.ano_mes = ent.data_exata[:7]
            ent.data_relativa_usada = True

    def _extract_amounts(self, raw: str, lower: str, ent: ExtractedEntities) -> None:
        # Detecta valores explicitamente negativos ou zerados (ex: R$ -500,00 ou R$ 0,00 — sem confundir R$ 0,9 mil)
        if re.search(r"(?:r\$|valor(?:\s+de|\s+foi)?)\s*-\s*\d+", lower):
            ent.valor_invalido_detectado = True
            return
        if re.search(r"(?:r\$|valor(?:\s+de|\s+foi)?)\s*0+(?:[.,]0+)?(?![.,]\d|\d)\b", lower):
            ent.valor_invalido_detectado = True
            return

        # Valor aproximado em milhares: 'uns R$ 3,9 mil', 'cerca de R$ 0,9 mil', 'aproximadamente 12 mil'
        m_mil = re.search(
            r"(?:uns|cerca\s+de|aproximadamente|perto\s+de|em\s+torno\s+de)?\s*(?:r\$\s*)?(\d+(?:[.,]\d+)?)\s*mil\b",
            lower,
        )
        if m_mil:
            num = float(m_mil.group(1).replace(",", "."))
            if num <= 0:
                ent.valor_invalido_detectado = True
            else:
                ent.valor_aproximado = round(num * 1000.0, 2)
            return

        # Valor monetário exato em formato brasileiro com centavos (,XX)
        # Ex: R$ 1.572.281,03 | 27.907,02 | 648,83
        matches = re.findall(r"(?<!\d)(\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2})(?!\d)", raw)
        if matches:
            chosen = matches[-1]
            val = float(chosen.replace(".", "").replace(",", "."))
            if val <= 0:
                ent.valor_invalido_detectado = True
            else:
                ent.valor_exato = round(val, 2)
            return

        # Valor com R$ inteiro ou ponto decimal (ex: R$ 4550.56 ou R$ 1500)
        m_rs = re.search(r"r\$\s*(\d+(?:\.\d{2})?)\b", lower)
        if m_rs:
            val = float(m_rs.group(1))
            if val <= 0:
                ent.valor_invalido_detectado = True
            else:
                ent.valor_exato = round(val, 2)
            return

        # Verifica se escreveu 'valor R$ abc' (texto inválido explícito)
        if re.search(r"\bvalor\s+(?:de\s+|foi\s+)?r\$\s*[a-zA-Z]+\b", lower):
            ent.valor_invalido_detectado = True

    def _extract_supplier(self, raw: str, norm_text: str, ent: ExtractedEntities) -> None:
        # Passo 1: Busca exata de nome normalizado do catálogo dentro do texto normalizado (com bordas de palavra)
        padded = f" {norm_text} "
        for sup_norm, sref in self._sorted_suppliers:
            if f" {sup_norm} " in padded:
                ent.fornecedor_canonico = sref.razao_social
                ent.fornecedor_normalizado = sref.nome_normalizado
                ent.fornecedor_mencionado_bruto = sref.razao_social
                return

        # Passo 2: Extrai o trecho candidato mencionado no pedido para verificar grafia aproximada ou fornecedor desconhecido
        candidate_span = self._extract_candidate_supplier_span(raw)
        if not candidate_span:
            return

        ent.fornecedor_mencionado_bruto = candidate_span
        cand_norm = normalize_supplier_key(candidate_span)
        if not cand_norm:
            return

        if cand_norm in self.catalog.suppliers_by_name:
            sref = self.catalog.suppliers_by_name[cand_norm]
            ent.fornecedor_canonico = sref.razao_social
            ent.fornecedor_normalizado = sref.nome_normalizado
            return

        # Passo 2b: Nome fantasia / prefixo único sem sufixo societário (ex: 'NuvemBR' -> 'NuvemBR Hospedagem Ltda', 'Estrela Telecom' -> 'Estrela Telecom Ltda')
        prefix_matches = [
            sref for sup_norm, sref in self._sorted_suppliers if sup_norm.startswith(cand_norm + " ")
        ]
        if len(prefix_matches) == 1:
            winner = prefix_matches[0]
            ent.fornecedor_canonico = winner.razao_social
            ent.fornecedor_normalizado = winner.nome_normalizado
            ent.notas_extracao.append(f"prefixo_unico:{candidate_span}->{winner.razao_social}")
            return

        # Passo 3: Tolerância controlada a erro de digitação (distância de edição <= 2 no nome completo normalizado)
        # Nunca aproxima nomes curtos/incompletos sem sufixo societário para outro fornecedor!
        cand_tokens = cand_norm.split()
        legal_suffixes = {"LTDA", "SA", "ME", "EPP"}
        if len(cand_tokens) >= 2 and cand_tokens[-1] in legal_suffixes:
            best_matches: List[Tuple[int, SupplierRef]] = []
            for sup_norm, sref in self._sorted_suppliers:
                sup_tokens = sup_norm.split()
                if not sup_tokens or sup_tokens[-1] != cand_tokens[-1]:
                    continue
                dist = _levenshtein(cand_norm, sup_norm, max_dist=2)
                if dist <= 2:
                    best_matches.append((dist, sref))
            if best_matches:
                best_matches.sort(key=lambda x: x[0])
                best_dist = best_matches[0][0]
                tied = [m[1] for m in best_matches if m[0] == best_dist]
                if len(tied) == 1:
                    winner = tied[0]
                    ent.fornecedor_canonico = winner.razao_social
                    ent.fornecedor_normalizado = winner.nome_normalizado
                    ent.fornecedor_por_aproximacao_grafia = True
                    ent.notas_extracao.append(f"grafia_corrigida:{candidate_span}->{winner.razao_social}")

    @staticmethod
    def _extract_candidate_supplier_span(raw: str) -> Optional[str]:
        # Nota: preserva pontos internos de 'S.A.' ou 'E.P.P.' parando apenas em ponto final de sentença
        end_lookahead = (
            r"(?=\s*(?:,\s*(?:de|em|[eé]\s+urgente|feito|no\s+valor)|paga\s+em|pago\s+em|feito\s+em|que\s+saiu|"
            r"referente\s+a|\s+do\s+\d|\s+em\s+\d|\s+no\s+valor|\s+de\s+(?:janeiro|fevereiro|mar[cç]o|abril|maio|junho|julho|agosto|"
            r"setembro|outubro|novembro|dezembro|20\d{2}|\d{1,2}/)|\s+para\s+a\s+presta[cç][aã]o|\(|[?!]|\.(?:\s+|$)|$))"
        )
        patterns = [
            rf"(?:fornecedor|empresa)\s+([A-ZÀ-Ÿ0-9][A-Za-zÀ-ÿ0-9&\s./-]{{2,70}}?){end_lookahead}",
            rf"(?:para\s+a|para\s+o|para|pra|comprovante\s+da|pagamento\s+da)\s+([A-ZÀ-Ÿ][A-Za-zÀ-ÿ0-9&\s./-]{{2,70}}?){end_lookahead}",
        ]
        for pat in patterns:
            m = re.search(pat, raw)
            if m:
                span = m.group(1).strip(" ,;?!")
                if span.endswith(".") and not span.upper().endswith(("S.A.", "LTDA.", "E.P.P.", "M.E.")):
                    span = span[:-1].strip()
                if span and not span.lower().startswith("folha"):
                    return span
        return None
