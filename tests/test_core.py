import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core import FluxoLead, LeadInvalido, Notificador, Registro, validar


@pytest.fixture()
def fluxo(tmp_path):
    return FluxoLead(
        registro=Registro(tmp_path / "leads.csv"),
        notificador=Notificador(tmp_path / "notificacoes.log"),
        corretores=["ana", "bruno"],
        gestor="gestor",
        minutos_para_followup=15,
    )


PAYLOAD = {
    "nome": "Maria Exemplo",
    "telefone": "(11) 99999-8888",
    "email": "maria@exemplo.com",
    "imovel": "Apartamento 2 quartos — Centro",
    "origem": "portal",
}


def test_validacao_ok():
    lead = validar(PAYLOAD)
    assert lead.telefone == "11999998888"
    assert lead.status == "novo"


def test_validacao_rejeita_sem_telefone():
    with pytest.raises(LeadInvalido):
        validar({"nome": "Maria", "telefone": "123"})


def test_receber_registra_e_avisa(fluxo, tmp_path):
    lead = fluxo.receber(PAYLOAD)
    assert lead.status == "avisado"
    assert lead.corretor == "ana"
    assert "Maria Exemplo" in (tmp_path / "leads.csv").read_text(encoding="utf-8")
    assert "Novo lead" in (tmp_path / "notificacoes.log").read_text(encoding="utf-8")


def test_rodizio_de_corretores(fluxo):
    assert fluxo.receber(PAYLOAD).corretor == "ana"
    assert fluxo.receber(PAYLOAD).corretor == "bruno"


def test_erro_alerta_gestor(fluxo, tmp_path):
    with pytest.raises(LeadInvalido):
        fluxo.receber({"nome": "", "telefone": ""})
    assert "[ALERTA]" in (tmp_path / "notificacoes.log").read_text(encoding="utf-8")


def test_followup_escala_sem_contato(fluxo, tmp_path):
    lead = fluxo.receber(PAYLOAD)
    depois = datetime.now(timezone.utc) + timedelta(minutes=16)
    escalados = fluxo.verificar_followups(agora=depois)
    assert [l.id for l in escalados] == [lead.id]
    log = (tmp_path / "notificacoes.log").read_text(encoding="utf-8")
    assert "[FOLLOW-UP]" in log and "[ESCALADO]" in log


def test_sem_escalacao_apos_contato(fluxo):
    lead = fluxo.receber(PAYLOAD)
    fluxo.marcar_contato(lead.id)
    depois = datetime.now(timezone.utc) + timedelta(minutes=60)
    assert fluxo.verificar_followups(agora=depois) == []
