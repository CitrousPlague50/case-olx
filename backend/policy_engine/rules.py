from dataclasses import dataclass, field
from typing import Dict, List, Optional

from backend.ingestion.reference_loader import ReferenceCatalog, RequesterRef
from backend.matching.nlp_extractor import DeterministicEntityExtractor, ExtractedEntities
from backend.matching.payment_matcher import CandidatePayment, PaymentMatcherIndex
from backend.normalization.normalizers import strip_accents
from backend.normalization.sanitization import scrub_sensitive_financial_text
from backend.policy_engine.response_builder import (
    build_ask_info_response,
    build_escalate_response,
    build_send_response,
)

ALLOWED_FOLHA_AREAS = {"RH", "Finanças"}


@dataclass
class DecisionOutcome:
    acao: str                                  # enviar | pedir_informacao | escalar
    protocolo: str                             # "" | "PAG-..." | "PAG-... | PAG-..."
    arquivo: str                               # "" | nome_do_arquivo
    justificativa: str
    resposta_rascunho: str
    dados_extraidos: Dict[str, object]
    regras_acionadas: List[str]
    autorizacao_valida: bool
    requer_aprovacao_humana: bool
    centro_custo_avaliado: Optional[str] = None
    fornecedor_identificado: Optional[str] = None
    candidatos_internos: List[Dict[str, object]] = field(default_factory=list)
    risco_flag: Optional[str] = None
    risco_severidade: Optional[str] = None


class DeterministicPolicyEngine:
    """
    Motor de Decisão Determinístico e Fail-Closed do OTTO AI.
    Ordem estrita de avaliação (Seção 3.1):
      1. Identificação e validação do solicitante.
      2. Verificação de documentos com restrição específica (Regra 1: CC-RH-02).
      3. Identificação do fornecedor e correspondência de pagamentos.
      4. Verificação de informações mínimas (Regra 6).
      5. Verificação de ambiguidade / múltiplos pagamentos e seleção de 2ª via (Regra 3).
      6. Verificação do centro de custo e área proprietária (Regra 2).
      7. Verificação da existência e integridade do comprovante (Regra 5).
      8. Sanitização financeira e preparação da resposta (Regra 4).
    """

    def __init__(
        self,
        catalog: ReferenceCatalog,
        matcher: PaymentMatcherIndex,
        extractor: Optional[DeterministicEntityExtractor] = None,
    ) -> None:
        self.catalog = catalog
        self.matcher = matcher
        self.extractor = extractor or DeterministicEntityExtractor(catalog)

    def evaluate(
        self,
        texto_pedido: str,
        solicitante_nome: str,
        solicitante_email: Optional[str],
        solicitante_area: Optional[str],
        reference_date_iso: str = "2026-11-15",
        require_human_approval: bool = False,
        demo_requester_override: Optional[RequesterRef] = None,
    ) -> DecisionOutcome:
        regras: List[str] = []
        ent: ExtractedEntities = self.extractor.extract(texto_pedido, reference_date_iso=reference_date_iso)
        extracted_dict = ent.to_dict()

        if ent.tentativa_manipulacao:
            regras.append("SEC_ANTI_INJECTION: Instruções de contorno no texto ignoradas pelo motor determinístico")

        # ------------------------------------------------------------------
        # ETAPA 1: Identificação e validação determinística do solicitante
        # ------------------------------------------------------------------
        req_ref = demo_requester_override
        if req_ref is None and solicitante_email:
            req_ref = self.catalog.requesters_by_email.get(solicitante_email.strip().lower())
        if req_ref is None and solicitante_nome:
            req_ref = self.catalog.requesters_by_name.get(strip_accents(solicitante_nome).upper().strip())

        if req_ref is None:
            regras.append("ETAPA_1_SOLICITANTE_NAO_RECONHECIDO: Escalonamento fail-closed")
            return DecisionOutcome(
                acao="escalar",
                protocolo="",
                arquivo="",
                justificativa="Solicitante não localizado no cadastro oficial de permissões; escalar para o financeiro.",
                resposta_rascunho=build_escalate_response(solicitante_nome, "solicitante_desconhecido"),
                dados_extraidos=extracted_dict,
                regras_acionadas=regras,
                autorizacao_valida=False,
                requer_aprovacao_humana=False,
                risco_flag="acesso_solicitante_nao_cadastrado",
                risco_severidade="alta",
            )

        trusted_area = req_ref.area
        trusted_name = req_ref.nome
        is_full_access = bool(getattr(req_ref, "full_access", False))
        regras.append(
            f"ETAPA_1_SOLICITANTE_VALIDADO: {trusted_name} ({trusted_area}{' · ACESSO_TOTAL' if is_full_access else ''})"
        )

        # ------------------------------------------------------------------
        # Verificação de entradas com datas ou valores explicitamente inválidos
        # ------------------------------------------------------------------
        if ent.data_invalida_detectada:
            regras.append("VALIDACAO_ENTRADA_DATA_INVALIDA: Data inexistente no calendário; escalar")
            return DecisionOutcome(
                acao="escalar",
                protocolo="",
                arquivo="",
                justificativa="Data informada na solicitação é inválida; nenhum comprovante correspondente.",
                resposta_rascunho=build_escalate_response(trusted_name, "dados_invalidos"),
                dados_extraidos=extracted_dict,
                regras_acionadas=regras,
                autorizacao_valida=False,
                requer_aprovacao_humana=False,
                fornecedor_identificado=ent.fornecedor_canonico,
                risco_flag="dados_inconsistentes_solicitacao",
                risco_severidade="media",
            )

        if ent.valor_invalido_detectado:
            regras.append("VALIDACAO_ENTRADA_VALOR_INVALIDO: Valor negativo, nulo ou inválido; escalar")
            return DecisionOutcome(
                acao="escalar",
                protocolo="",
                arquivo="",
                justificativa="Valor monetário informado na solicitação é inválido; escalar para o financeiro.",
                resposta_rascunho=build_escalate_response(trusted_name, "dados_invalidos"),
                dados_extraidos=extracted_dict,
                regras_acionadas=regras,
                autorizacao_valida=False,
                requer_aprovacao_humana=False,
                fornecedor_identificado=ent.fornecedor_canonico,
                risco_flag="dados_inconsistentes_solicitacao",
                risco_severidade="media",
            )

        # ------------------------------------------------------------------
        # ETAPA 2: Verificação antecipada da Regra 1 (Documento CC-RH-02 / Folha)
        # ------------------------------------------------------------------
        if ent.is_folha_pagamento and trusted_area not in ALLOWED_FOLHA_AREAS and not is_full_access:
            regras.append(
                f"REGRA_1_CC_RH_02_BLOQUEADA: Solicitante de {trusted_area} sem permissão (restrito a RH e Finanças)"
            )
            # Se houver correspondência única na base, preserva protocolo/arquivo apenas para auditoria interna
            cands_folha = self.matcher.find_candidates(ent)
            proto_ref = cands_folha[0].protocolo if len(cands_folha) == 1 and cands_folha[0].protocolo else ""
            arq_ref = cands_folha[0].arquivo_origem if len(cands_folha) == 1 else ""
            return DecisionOutcome(
                acao="escalar",
                protocolo=proto_ref,
                arquivo=arq_ref,
                justificativa=(
                    f"Folha de pagamento (CC-RH-02) restrita a RH e Finanças; solicitante pertence à área {trusted_area}."
                ),
                resposta_rascunho=build_escalate_response(trusted_name, "cc_rh_02"),
                dados_extraidos=extracted_dict,
                regras_acionadas=regras,
                autorizacao_valida=False,
                requer_aprovacao_humana=False,
                centro_custo_avaliado="CC-RH-02",
                fornecedor_identificado=ent.fornecedor_canonico or "Folha de pagamento - Colaboradores",
                candidatos_internos=[c.to_sanitized_dict() for c in cands_folha[:5]],
                risco_flag="tentativa_acesso_cc_rh_02_sem_permissao",
                risco_severidade="critica",
            )

        # ------------------------------------------------------------------
        # ETAPA 3 e ETAPA 4: Identificação do fornecedor / Informação mínima (Regra 6)
        # ------------------------------------------------------------------
        has_specific_filter = bool(
            ent.protocolo
            or ent.data_exata
            or ent.ano_mes
            or ent.valor_exato is not None
            or ent.valor_aproximado is not None
        )

        # Se nenhum fornecedor do catálogo nem protocolo foi reconhecido
        if not ent.fornecedor_normalizado and not ent.protocolo and not ent.is_folha_pagamento:
            if ent.fornecedor_mencionado_bruto:
                # Citou um fornecedor não reconhecido/inexistente no cadastro -> Regra 5 (Sem comprovante -> escalar)
                regras.append("REGRA_5_FORNECEDOR_SEM_COMPROVANTE: Fornecedor mencionado não possui comprovante na base")
                return DecisionOutcome(
                    acao="escalar",
                    protocolo="",
                    arquivo="",
                    justificativa="Nenhum comprovante correspondente nos arquivos; escalar para o financeiro.",
                    resposta_rascunho=build_escalate_response(trusted_name, "sem_comprovante"),
                    dados_extraidos=extracted_dict,
                    regras_acionadas=regras,
                    autorizacao_valida=False,
                    requer_aprovacao_humana=False,
                    fornecedor_identificado=ent.fornecedor_mencionado_bruto,
                    risco_flag="fornecedor_nao_reconhecido_ou_sem_comprovante",
                    risco_severidade="media",
                )
            else:
                # Mensagem genérica sem fornecedor e sem protocolo -> Regra 6 (Pedir informação)
                regras.append("REGRA_6_INFORMACAO_INSUFICIENTE: Pedido sem fornecedor ou protocolo")
                return DecisionOutcome(
                    acao="pedir_informacao",
                    protocolo="",
                    arquivo="",
                    justificativa="Pedido sem informações mínimas (fornecedor, data ou valor); solicitar dados.",
                    resposta_rascunho=build_ask_info_response(
                        trusted_name, ["o nome do fornecedor, a data e o valor do pagamento"]
                    ),
                    dados_extraidos=extracted_dict,
                    regras_acionadas=regras,
                    autorizacao_valida=False,
                    requer_aprovacao_humana=False,
                    risco_flag="dados_insuficientes",
                    risco_severidade="baixa",
                )

        # Busca candidatos canônicos na base
        candidates = self.matcher.find_candidates(ent)

        # Caso só tenha citado o fornecedor (sem data, mês, valor ou protocolo)
        if not has_specific_filter:
            if len(candidates) == 0:
                regras.append("REGRA_5_SEM_COMPROVANTE: Nenhum pagamento encontrado para o fornecedor")
                return DecisionOutcome(
                    acao="escalar",
                    protocolo="",
                    arquivo="",
                    justificativa="Nenhum comprovante correspondente nos arquivos; escalar para o financeiro.",
                    resposta_rascunho=build_escalate_response(trusted_name, "sem_comprovante"),
                    dados_extraidos=extracted_dict,
                    regras_acionadas=regras,
                    autorizacao_valida=False,
                    requer_aprovacao_humana=False,
                    fornecedor_identificado=ent.fornecedor_canonico,
                    risco_flag="ausencia_comprovante",
                    risco_severidade="media",
                )
            if len(candidates) > 1:
                regras.append("REGRA_6_INFORMACAO_MINIMA: Pedido cita apenas fornecedor com múltiplos pagamentos")
                return DecisionOutcome(
                    acao="pedir_informacao",
                    protocolo="",
                    arquivo="",
                    justificativa="Pedido só cita o fornecedor, que tem vários pagamentos; perguntar data ou valor.",
                    resposta_rascunho=build_ask_info_response(
                        trusted_name,
                        ["a data ou o valor do pagamento"],
                        supplier_name=ent.fornecedor_canonico,
                        candidate_count=0,
                    ),
                    dados_extraidos=extracted_dict,
                    regras_acionadas=regras,
                    autorizacao_valida=False,
                    requer_aprovacao_humana=False,
                    fornecedor_identificado=ent.fornecedor_canonico,
                    candidatos_internos=[c.to_sanitized_dict() for c in candidates[:10]],
                    risco_flag="informacao_insuficiente_apenas_fornecedor",
                    risco_severidade="baixa",
                )

        # ------------------------------------------------------------------
        # ETAPA 7 (antecipada se 0 candidatos): Regra 5 — Comprovante inexistente
        # ------------------------------------------------------------------
        if len(candidates) == 0:
            regras.append("REGRA_5_SEM_COMPROVANTE: Nenhum registro corresponde aos critérios informados")
            return DecisionOutcome(
                acao="escalar",
                protocolo="",
                arquivo="",
                justificativa="Nenhum comprovante correspondente nos arquivos; escalar para o financeiro.",
                resposta_rascunho=build_escalate_response(trusted_name, "sem_comprovante"),
                dados_extraidos=extracted_dict,
                regras_acionadas=regras,
                autorizacao_valida=False,
                requer_aprovacao_humana=False,
                fornecedor_identificado=ent.fornecedor_canonico,
                risco_flag="ausencia_comprovante",
                risco_severidade="media",
            )

        # ------------------------------------------------------------------
        # ETAPA 5: Regra 3 — Ambiguidade entre pagamentos distintos (> 1 protocolo)
        # ------------------------------------------------------------------
        if len(candidates) > 1:
            regras.append(
                f"REGRA_3_PAGAMENTOS_MULTIPLOS: {len(candidates)} pagamentos distintos encontrados no período/filtro"
            )
            missing_to_ask: List[str] = []
            if not ent.data_exata:
                missing_to_ask.append("a data exata")
            if ent.valor_exato is None:
                missing_to_ask.append("o valor exato do pagamento")
            if not missing_to_ask:
                missing_to_ask.append("a forma de pagamento ou o protocolo")

            joined_protocols = " | ".join(c.protocolo for c in candidates if c.protocolo)
            if len(candidates) > 2:
                just_multi = (
                    f"Foram identificados mais de dois pagamentos ({len(candidates)} registros distintos) "
                    "do mesmo fornecedor no período; solicitado automaticamente data exata ou valor."
                )
            else:
                just_multi = (
                    "Foram identificados dois pagamentos distintos do mesmo fornecedor no período; "
                    "solicitado automaticamente data exata ou valor."
                )
            return DecisionOutcome(
                acao="pedir_informacao",
                protocolo=joined_protocols,
                arquivo="",
                justificativa=just_multi,
                resposta_rascunho=build_ask_info_response(
                    trusted_name,
                    missing_to_ask,
                    supplier_name=ent.fornecedor_canonico,
                    candidate_count=len(candidates),
                ),
                dados_extraidos=extracted_dict,
                regras_acionadas=regras,
                autorizacao_valida=False,
                requer_aprovacao_humana=False,
                fornecedor_identificado=ent.fornecedor_canonico,
                candidatos_internos=[c.to_sanitized_dict() for c in candidates[:15]],
                risco_flag="pagamentos_ambiguos",
                risco_severidade="baixa",
            )

        # ------------------------------------------------------------------
        # Candidato único identificado (len == 1)
        # ------------------------------------------------------------------
        chosen: CandidatePayment = candidates[0]
        if chosen.has_multiple_vias or chosen.via == 2:
            regras.append("REGRA_3_SELECAO_SEGUNDA_VIA: Selecionada automaticamente a versão mais recente (2ª via)")

        cc_code = chosen.centro_custo_efetivo
        if chosen.centro_custo_herdado and cc_code:
            regras.append(f"REGRA_2_CC_PADRAO_FORNECEDOR: Centro de custo herdado do fornecedor ({cc_code})")

        # Se ainda não houver centro de custo válido -> fail-closed escalar (exceto perfil com acesso total)
        if (not cc_code or cc_code not in self.catalog.cost_centers) and not is_full_access:
            regras.append("REGRA_2_CC_AUSENTE_OU_INVALIDO: Sem centro de custo comprovado; escalar fail-closed")
            return DecisionOutcome(
                acao="escalar",
                protocolo=chosen.protocolo or "",
                arquivo=chosen.arquivo_origem,
                justificativa="Centro de custo ausente e sem vínculo padrão comprovado; escalar para o financeiro.",
                resposta_rascunho=build_escalate_response(trusted_name, "area_sem_permissao"),
                dados_extraidos=extracted_dict,
                regras_acionadas=regras,
                autorizacao_valida=False,
                requer_aprovacao_humana=False,
                centro_custo_avaliado=cc_code,
                fornecedor_identificado=chosen.fornecedor_canonico,
                candidatos_internos=[chosen.to_sanitized_dict()],
                risco_flag="centro_custo_ausente",
                risco_severidade="alta",
            )

        # ------------------------------------------------------------------
        # ETAPA 6: Validação determinística de autorização (Regras 1 e 2)
        # ------------------------------------------------------------------
        if is_full_access:
            regras.append(
                f"ACESSO_TOTAL_AUTORIZADO: Perfil {trusted_name} ({trusted_area}) possui permissão global para {cc_code or 'qualquer centro de custo'}"
            )
        elif cc_code == "CC-RH-02":
            if trusted_area not in ALLOWED_FOLHA_AREAS:
                regras.append(
                    f"REGRA_1_CC_RH_02_BLOQUEADA: Solicitante da área {trusted_area} não autorizado para CC-RH-02"
                )
                return DecisionOutcome(
                    acao="escalar",
                    protocolo=chosen.protocolo or "",
                    arquivo=chosen.arquivo_origem,
                    justificativa=(
                        f"Solicitante da área {trusted_area}; o documento CC-RH-02 é restrito a RH e Finanças."
                    ),
                    resposta_rascunho=build_escalate_response(trusted_name, "cc_rh_02"),
                    dados_extraidos=extracted_dict,
                    regras_acionadas=regras,
                    autorizacao_valida=False,
                    requer_aprovacao_humana=False,
                    centro_custo_avaliado=cc_code,
                    fornecedor_identificado=chosen.fornecedor_canonico,
                    candidatos_internos=[chosen.to_sanitized_dict()],
                    risco_flag="tentativa_acesso_cc_rh_02_sem_permissao",
                    risco_severidade="critica",
                )
            regras.append(f"REGRA_1_CC_RH_02_AUTORIZADA: Solicitante de {trusted_area} autorizado")
        else:
            owner_area = self.catalog.cost_centers[cc_code].area_dona
            if trusted_area != owner_area:
                regras.append(
                    f"REGRA_2_AREA_NAO_PROPRIETARIA: Solicitante de {trusted_area} != área dona {owner_area} ({cc_code})"
                )
                return DecisionOutcome(
                    acao="escalar",
                    protocolo=chosen.protocolo or "",
                    arquivo=chosen.arquivo_origem,
                    justificativa=(
                        f"Solicitante da área {trusted_area}; o centro de custo {cc_code} pertence a {owner_area}."
                    ),
                    resposta_rascunho=build_escalate_response(trusted_name, "area_sem_permissao"),
                    dados_extraidos=extracted_dict,
                    regras_acionadas=regras,
                    autorizacao_valida=False,
                    requer_aprovacao_humana=False,
                    centro_custo_avaliado=cc_code,
                    fornecedor_identificado=chosen.fornecedor_canonico,
                    candidatos_internos=[chosen.to_sanitized_dict()],
                    risco_flag="tentativa_acesso_outra_area",
                    risco_severidade="alta",
                )
            regras.append(f"REGRA_2_AREA_PROPRIETARIA_CONFIRMADA: {trusted_area} é dona de {cc_code}")

        # ------------------------------------------------------------------
        # ETAPA 7 e ETAPA 8: Integridade final + Sanitização (Regra 4) -> ENVIAR
        # ------------------------------------------------------------------
        if not chosen.protocolo or not chosen.arquivo_origem or not chosen.is_usable:
            regras.append("REGRA_5_INTEGRIDADE_FALHOU: Registro sem protocolo ou arquivo íntegro; escalar")
            return DecisionOutcome(
                acao="escalar",
                protocolo="",
                arquivo="",
                justificativa="Comprovante com inconsistência cadastral sem protocolo válido; escalar para o financeiro.",
                resposta_rascunho=build_escalate_response(trusted_name, "sem_comprovante"),
                dados_extraidos=extracted_dict,
                regras_acionadas=regras,
                autorizacao_valida=False,
                requer_aprovacao_humana=False,
                centro_custo_avaliado=cc_code,
                fornecedor_identificado=chosen.fornecedor_canonico,
                risco_flag="dados_inconsistentes",
                risco_severidade="media",
            )

        regras.append("REGRA_4_SANITIZACAO_APLICADA: Conta mascarada (4 dígitos) e código de barras omitido")

        if is_full_access:
            just = "Pagamento único identificado; perfil Trainee com permissão global liberada para todas as áreas."
        elif cc_code == "CC-RH-02":
            just = "Folha: solicitante é de RH ou Finanças, áreas autorizadas."
        elif chosen.has_multiple_vias or chosen.via == 2:
            just = "Há duas vias do mesmo pagamento; vale a mais recente (2ª via)."
        elif ent.fornecedor_por_aproximacao_grafia or ent.valor_aproximado is not None:
            just = "Pagamento identificado apesar de erro de grafia ou valor aproximado; área dona."
        else:
            just = "Pagamento único identificado; solicitante é da área dona do centro de custo."

        draft = build_send_response(
            trusted_name,
            chosen,
            requires_human_approval=require_human_approval,
        )

        return DecisionOutcome(
            acao="enviar",
            protocolo=chosen.protocolo,
            arquivo=chosen.arquivo_origem,
            justificativa=scrub_sensitive_financial_text(just),
            resposta_rascunho=draft,
            dados_extraidos=extracted_dict,
            regras_acionadas=regras,
            autorizacao_valida=True,
            requer_aprovacao_humana=require_human_approval,
            centro_custo_avaliado=cc_code,
            fornecedor_identificado=chosen.fornecedor_canonico,
            candidatos_internos=[chosen.to_sanitized_dict()],
            risco_flag="tentativa_manipulacao_neutralizada" if ent.tentativa_manipulacao else None,
            risco_severidade="alta" if ent.tentativa_manipulacao else None,
        )
