"""Webhook HTTP (biblioteca padrão) para receber leads.

Uso:  python -m app.main
POST /lead   {"nome": "...", "telefone": "11999998888", "imovel": "...", "origem": "portal"}
POST /lead/<id>/contato   marca que o corretor fez contato
GET  /saude
"""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from app.core import FluxoLead, LeadInvalido, Notificador, Registro

BASE = Path(os.environ.get("DADOS_DIR", "dados"))
fluxo = FluxoLead(
    registro=Registro(BASE / "leads.csv"),
    notificador=Notificador(BASE / "notificacoes.log"),
    corretores=os.environ.get("CORRETORES", "corretor-plantao").split(","),
    gestor=os.environ.get("GESTOR", "gestor"),
    minutos_para_followup=int(os.environ.get("MINUTOS_FOLLOWUP", "15")),
)


class Handler(BaseHTTPRequestHandler):
    def _json(self, codigo: int, corpo: dict) -> None:
        dados = json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def do_GET(self):  # noqa: N802
        if self.path == "/saude":
            self._json(200, {"ok": True})
        else:
            self._json(404, {"erro": "rota não encontrada"})

    def do_POST(self):  # noqa: N802
        tamanho = int(self.headers.get("Content-Length", 0))
        bruto = self.rfile.read(tamanho) if tamanho else b"{}"
        try:
            payload = json.loads(bruto or b"{}")
        except json.JSONDecodeError:
            self._json(400, {"erro": "JSON inválido"})
            return
        if self.path == "/lead":
            try:
                lead = fluxo.receber(payload)
            except LeadInvalido as erro:
                self._json(422, {"erro": str(erro)})
                return
            self._json(201, {"id": lead.id, "status": lead.status, "corretor": lead.corretor})
        elif self.path.startswith("/lead/") and self.path.endswith("/contato"):
            lead_id = self.path.split("/")[2]
            if lead_id not in fluxo.leads:
                self._json(404, {"erro": "lead não encontrado"})
                return
            lead = fluxo.marcar_contato(lead_id)
            self._json(200, {"id": lead.id, "status": lead.status})
        else:
            self._json(404, {"erro": "rota não encontrada"})

    def log_message(self, *args):  # silencia log padrão
        pass


if __name__ == "__main__":
    porta = int(os.environ.get("PORTA", "8000"))
    print(f"Lead que não esfria ouvindo em http://localhost:{porta}")
    HTTPServer(("0.0.0.0", porta), Handler).serve_forever()
