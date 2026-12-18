"""Núcleo do fluxo "Lead que não esfria".

Recebe um lead, valida, registra, avisa o corretor e agenda follow-up.
Sem dependências externas: roda com a biblioteca padrão do Python.
Notificações são simuladas por log/arquivo (nenhuma credencial real).
"""
from __future__ import annotations

import csv
import json
import re
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path


class LeadInvalido(ValueError):
    """Erro de validação: o fluxo avisa em vez de quebrar em silêncio."""


@dataclass
class Lead:
    nome: str
    telefone: str
    email: str = ""
    imovel: str = ""
    origem: str = "formulario"
    mensagem: str = ""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    recebido_em: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    status: str = "novo"  # novo -> avisado -> contatado | escalado
    corretor: str = ""


def validar(payload: dict) -> Lead:
    nome = str(payload.get("nome", "")).strip()
    telefone = re.sub(r"\D", "", str(payload.get("telefone", "")))
    if len(nome) < 2:
        raise LeadInvalido("nome é obrigatório")
    if not (10 <= len(telefone) <= 13):
        raise LeadInvalido("telefone inválido: informe DDD + número")
    email = str(payload.get("email", "")).strip().lower()
    if email and "@" not in email:
        raise LeadInvalido("e-mail inválido")
    return Lead(
        nome=nome,
        telefone=telefone,
        email=email,
        imovel=str(payload.get("imovel", "")).strip(),
        origem=str(payload.get("origem", "formulario")).strip() or "formulario",
        mensagem=str(payload.get("mensagem", "")).strip(),
    )


class Registro:
    """Registro em CSV (simula planilha/CRM)."""

    def __init__(self, caminho: Path):
        self.caminho = caminho
        self.caminho.parent.mkdir(parents=True, exist_ok=True)

    def salvar(self, lead: Lead) -> None:
        novo = not self.caminho.exists()
        with self.caminho.open("a", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(asdict(lead)))
            if novo:
                writer.writeheader()
            writer.writerow(asdict(lead))


class Notificador:
    """Simula WhatsApp/e-mail gravando em arquivo de log."""

    def __init__(self, caminho: Path):
        self.caminho = caminho
        self.caminho.parent.mkdir(parents=True, exist_ok=True)

    def enviar(self, destino: str, texto: str) -> dict:
        registro = {
            "quando": datetime.now(timezone.utc).isoformat(),
            "destino": destino,
            "texto": texto,
        }
        with self.caminho.open("a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
        return registro


class FluxoLead:
    def __init__(
        self,
        registro: Registro,
        notificador: Notificador,
        corretores: list[str],
        gestor: str,
        minutos_para_followup: int = 15,
    ):
        self.registro = registro
        self.notificador = notificador
        self.corretores = corretores or ["corretor-plantao"]
        self.gestor = gestor
        self.minutos = minutos_para_followup
        self.leads: dict[str, Lead] = {}
        self._proximo = 0

    def _escolher_corretor(self) -> str:
        corretor = self.corretores[self._proximo % len(self.corretores)]
        self._proximo += 1
        return corretor

    def receber(self, payload: dict) -> Lead:
        try:
            lead = validar(payload)
        except LeadInvalido as erro:
            # Tratamento de erro: alerta o gestor, nunca silêncio.
            self.notificador.enviar(
                self.gestor, f"[ALERTA] Lead rejeitado na validação: {erro} | payload={payload}"
            )
            raise
        lead.corretor = self._escolher_corretor()
        self.registro.salvar(lead)
        self.leads[lead.id] = lead
        self.notificador.enviar(
            lead.corretor,
            f"Novo lead ({lead.origem}): {lead.nome}, tel {lead.telefone}"
            + (f", interesse: {lead.imovel}" if lead.imovel else "")
            + f". Responda em até {self.minutos} min. ID {lead.id}",
        )
        lead.status = "avisado"
        return lead

    def marcar_contato(self, lead_id: str) -> Lead:
        lead = self.leads[lead_id]
        lead.status = "contatado"
        return lead

    def verificar_followups(self, agora: datetime | None = None) -> list[Lead]:
        """Escala leads sem contato após o prazo. Chame via agendador/cron."""
        agora = agora or datetime.now(timezone.utc)
        escalados = []
        for lead in self.leads.values():
            if lead.status != "avisado":
                continue
            recebido = datetime.fromisoformat(lead.recebido_em)
            if agora - recebido >= timedelta(minutes=self.minutos):
                lead.status = "escalado"
                self.notificador.enviar(
                    lead.corretor,
                    f"[FOLLOW-UP] Lead {lead.nome} (ID {lead.id}) sem contato há {self.minutos} min.",
                )
                self.notificador.enviar(
                    self.gestor,
                    f"[ESCALADO] Lead {lead.nome} (ID {lead.id}, corretor {lead.corretor}) "
                    f"sem contato há {self.minutos} min.",
                )
                escalados.append(lead)
        return escalados
