from collections import defaultdict
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from backend.matching.nlp_extractor import ExtractedEntities
from backend.models import PaymentRecord


@dataclass
class CandidatePayment:
    protocolo: Optional[str]
    data_pagamento: Optional[str]
    ano_mes: Optional[str]
    valor: Optional[float]
    fornecedor_canonico: Optional[str]
    fornecedor_normalizado: Optional[str]
    favorecido_original: Optional[str]
    cnpj: Optional[str]
    centro_custo_efetivo: Optional[str]
    centro_custo_original: Optional[str]
    centro_custo_herdado: bool
    forma_pagamento: Optional[str]
    conta_mascarada: str
    via: int
    origem_tipo: str
    arquivo_origem: str
    aba_origem: Optional[str]
    linha_origem: Optional[int]
    has_multiple_vias: bool
    is_usable: bool
    arquivos_relacionados: List[str] = field(default_factory=list)

    def to_sanitized_dict(self) -> Dict[str, object]:
        return {
            "protocolo": self.protocolo,
            "data_pagamento": self.data_pagamento,
            "valor": self.valor,
            "fornecedor": self.fornecedor_canonico or self.favorecido_original,
            "cnpj": self.cnpj,
            "centro_custo": self.centro_custo_efetivo,
            "centro_custo_herdado": self.centro_custo_herdado,
            "forma_pagamento": self.forma_pagamento,
            "conta_mascarada": self.conta_mascarada,
            "via": self.via,
            "has_multiple_vias": self.has_multiple_vias,
            "arquivo_origem": self.arquivo_origem,
            "aba_origem": self.aba_origem,
            "linha_origem": self.linha_origem,
            "arquivos_relacionados": self.arquivos_relacionados,
        }


class PaymentMatcherIndex:
    """Índice em memória dos pagamentos canônicos utilizáveis para matching determinístico rápido."""

    def __init__(self, canonical_records: List[CandidatePayment]) -> None:
        self.by_protocol: Dict[str, CandidatePayment] = {}
        self.by_supplier_norm: Dict[str, List[CandidatePayment]] = defaultdict(list)
        self.by_cc: Dict[str, List[CandidatePayment]] = defaultdict(list)

        for rec in canonical_records:
            if rec.protocolo:
                self.by_protocol[rec.protocolo] = rec
            if rec.fornecedor_normalizado:
                self.by_supplier_norm[rec.fornecedor_normalizado].append(rec)
            if rec.centro_custo_efetivo:
                self.by_cc[rec.centro_custo_efetivo].append(rec)

    @classmethod
    def from_db(cls, db: Session) -> "PaymentMatcherIndex":
        rows = db.query(PaymentRecord).all()
        related_files_map: Dict[str, List[str]] = defaultdict(list)
        for r in rows:
            if r.protocolo:
                label = f"{r.arquivo_origem} ({r.via}ª via)"
                if label not in related_files_map[r.protocolo]:
                    related_files_map[r.protocolo].append(label)

        canonical_list: List[CandidatePayment] = []
        for r in rows:
            if not r.is_canonical_version or not r.is_usable:
                continue
            # Filtra datas fora do exercício 2026 (ex: 2027) para evitar falso casamento por valor isolado
            if not r.data_pagamento or not r.data_pagamento.startswith("2026-"):
                continue
            if not r.protocolo:
                continue
            canonical_list.append(
                CandidatePayment(
                    protocolo=r.protocolo,
                    data_pagamento=r.data_pagamento,
                    ano_mes=r.ano_mes,
                    valor=r.valor,
                    fornecedor_canonico=r.fornecedor_canonico,
                    fornecedor_normalizado=r.fornecedor_normalizado,
                    favorecido_original=r.favorecido_original,
                    cnpj=r.cnpj,
                    centro_custo_efetivo=r.centro_custo_efetivo,
                    centro_custo_original=r.centro_custo_original,
                    centro_custo_herdado=r.centro_custo_herdado,
                    forma_pagamento=r.forma_pagamento,
                    conta_mascarada=r.conta_mascarada,
                    via=r.via,
                    origem_tipo=r.origem_tipo,
                    arquivo_origem=r.arquivo_origem,
                    aba_origem=r.aba_origem,
                    linha_origem=r.linha_origem,
                    has_multiple_vias=r.has_multiple_vias,
                    is_usable=r.is_usable,
                    arquivos_relacionados=related_files_map.get(r.protocolo, [r.arquivo_origem]),
                )
            )
        return cls(canonical_list)

    def find_candidates(self, ent: ExtractedEntities) -> List[CandidatePayment]:
        # 1. Busca direta por protocolo explícito
        if ent.protocolo:
            cand = self.by_protocol.get(ent.protocolo)
            if not cand:
                return []
            if ent.fornecedor_normalizado and cand.fornecedor_normalizado != ent.fornecedor_normalizado:
                return []
            if ent.data_exata and cand.data_pagamento != ent.data_exata:
                return []
            if ent.valor_exato is not None and (cand.valor is None or abs(cand.valor - ent.valor_exato) > 0.02):
                return []
            return [cand]

        # 2. Busca por fornecedor (ou folha CC-RH-02)
        pool: List[CandidatePayment] = []
        if ent.fornecedor_normalizado:
            pool = list(self.by_supplier_norm.get(ent.fornecedor_normalizado, []))
        elif ent.is_folha_pagamento:
            pool = list(self.by_cc.get("CC-RH-02", []))

        if not pool:
            return []

        # Filtra por data exata ou competência mensal (YYYY-MM)
        if ent.data_exata:
            pool = [c for c in pool if c.data_pagamento == ent.data_exata]
        elif ent.ano_mes:
            pool = [c for c in pool if c.ano_mes == ent.ano_mes]

        # Filtra por valor exato ou valor aproximado ('uns R$ X mil')
        if ent.valor_exato is not None:
            pool = [c for c in pool if c.valor is not None and abs(c.valor - ent.valor_exato) <= 0.02]
        elif ent.valor_aproximado is not None:
            tol = max(150.0, ent.valor_aproximado * 0.06)
            pool = [c for c in pool if c.valor is not None and abs(c.valor - ent.valor_aproximado) <= tol]

        # Desempate opcional por forma de pagamento SOMENTE se houver múltiplos candidatos na mesma data/valor
        if len(pool) > 1 and ent.forma_pagamento and (ent.data_exata or ent.valor_exato is not None):
            by_method = [c for c in pool if c.forma_pagamento == ent.forma_pagamento]
            if len(by_method) >= 1:
                pool = by_method

        pool.sort(key=lambda c: c.protocolo or "")
        return pool
