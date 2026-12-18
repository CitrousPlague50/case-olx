from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional
import pandas as pd

from backend.normalization.normalizers import (
    normalize_cnpj,
    normalize_cost_center,
    normalize_supplier_key,
    strip_accents,
)


@dataclass
class SupplierRef:
    razao_social: str
    nome_normalizado: str
    cnpj: str
    centro_custo_padrao: str


@dataclass
class CostCenterRef:
    codigo: str
    descricao: str
    area_dona: str
    restrito: bool
    regra_restricao: Optional[str]


@dataclass
class RequesterRef:
    nome: str
    nome_normalizado: str
    email: str
    area: str
    id_slack: Optional[str]
    is_demo_only: bool = False
    full_access: bool = False


class ReferenceCatalog:
    """Catálogo em memória carregado de centros_de_custo.xlsx."""

    def __init__(
        self,
        cost_centers: Dict[str, CostCenterRef],
        suppliers_by_cnpj: Dict[str, SupplierRef],
        suppliers_by_name: Dict[str, SupplierRef],
        suppliers_list: List[SupplierRef],
        requesters_by_email: Dict[str, RequesterRef],
        requesters_by_slack: Dict[str, RequesterRef],
        requesters_by_name: Dict[str, RequesterRef],
    ):
        self.cost_centers = cost_centers
        self.suppliers_by_cnpj = suppliers_by_cnpj
        self.suppliers_by_name = suppliers_by_name
        self.suppliers_list = suppliers_list
        self.requesters_by_email = requesters_by_email
        self.requesters_by_slack = requesters_by_slack
        self.requesters_by_name = requesters_by_name
        # Índice auxiliar de prefixo de 40 caracteres (para TXT largura fixa truncado em 40 chars)
        self.suppliers_by_prefix40: Dict[str, List[SupplierRef]] = {}
        for s in suppliers_list:
            raw_up = strip_accents(s.razao_social).upper()[:40].strip()
            key40 = normalize_supplier_key(raw_up)
            self.suppliers_by_prefix40.setdefault(key40, []).append(s)

    @classmethod
    def from_excel(cls, excel_path: Path) -> "ReferenceCatalog":
        df_cc = pd.read_excel(excel_path, sheet_name="centros_de_custo")
        df_forn = pd.read_excel(excel_path, sheet_name="fornecedores")
        df_sol = pd.read_excel(excel_path, sheet_name="solicitantes")

        cost_centers: Dict[str, CostCenterRef] = {}
        for _, row in df_cc.iterrows():
            code = normalize_cost_center(row["codigo"])
            if not code:
                continue
            rest_raw = str(row["restrito"]).strip()
            is_rest = rest_raw.lower() != "não" and rest_raw.lower() != "nao"
            cost_centers[code] = CostCenterRef(
                codigo=code,
                descricao=str(row["descricao"]).strip(),
                area_dona=str(row["area_dona"]).strip(),
                restrito=is_rest,
                regra_restricao=rest_raw if is_rest else None,
            )

        suppliers_by_cnpj: Dict[str, SupplierRef] = {}
        suppliers_by_name: Dict[str, SupplierRef] = {}
        suppliers_list: List[SupplierRef] = []
        for _, row in df_forn.iterrows():
            razao = str(row["razao_social"]).strip()
            cnpj_norm, _ = normalize_cnpj(row["cnpj"])
            cnpj_final = cnpj_norm or str(row["cnpj"]).strip()
            cc_padrao = normalize_cost_center(row["centro_custo_padrao"]) or ""
            norm_name = normalize_supplier_key(razao)
            sref = SupplierRef(
                razao_social=razao,
                nome_normalizado=norm_name,
                cnpj=cnpj_final,
                centro_custo_padrao=cc_padrao,
            )
            suppliers_list.append(sref)
            suppliers_by_cnpj[cnpj_final] = sref
            suppliers_by_name[norm_name] = sref

        requesters_by_email: Dict[str, RequesterRef] = {}
        requesters_by_slack: Dict[str, RequesterRef] = {}
        requesters_by_name: Dict[str, RequesterRef] = {}
        for _, row in df_sol.iterrows():
            nome = str(row["nome"]).strip()
            email_addr = str(row["email"]).strip().lower()
            area = str(row["area"]).strip()
            slack_id = str(row["id_slack"]).strip() if pd.notna(row["id_slack"]) else None
            norm_n = strip_accents(nome).upper().strip()
            rref = RequesterRef(
                nome=nome,
                nome_normalizado=norm_n,
                email=email_addr,
                area=area,
                id_slack=slack_id,
                is_demo_only=False,
            )
            requesters_by_email[email_addr] = rref
            if slack_id:
                requesters_by_slack[slack_id] = rref
            requesters_by_name[norm_n] = rref

        return cls(
            cost_centers=cost_centers,
            suppliers_by_cnpj=suppliers_by_cnpj,
            suppliers_by_name=suppliers_by_name,
            suppliers_list=suppliers_list,
            requesters_by_email=requesters_by_email,
            requesters_by_slack=requesters_by_slack,
            requesters_by_name=requesters_by_name,
        )

    def resolve_supplier(self, raw_name: Optional[str], cnpj_norm: Optional[str]) -> Optional[SupplierRef]:
        if cnpj_norm and cnpj_norm in self.suppliers_by_cnpj:
            return self.suppliers_by_cnpj[cnpj_norm]
        if raw_name:
            nkey = normalize_supplier_key(raw_name)
            if nkey in self.suppliers_by_name:
                return self.suppliers_by_name[nkey]
            if nkey in self.suppliers_by_prefix40 and len(self.suppliers_by_prefix40[nkey]) == 1:
                return self.suppliers_by_prefix40[nkey][0]
        return None
