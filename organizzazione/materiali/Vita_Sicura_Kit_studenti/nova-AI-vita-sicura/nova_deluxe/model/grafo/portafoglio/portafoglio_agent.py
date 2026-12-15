from nova_deluxe.model.schemas.grafo_schemas.agent import DataOdiernaAgent


class PortafoglioAgent(DataOdiernaAgent):
    """
    Agente per le richieste sul portafoglio e sull'agenda del consulente, senza un
    cliente specifico: ricerche di clienti con filtri, campagne attive, appuntamenti.
    Usa i tool MCP per cdagente (cerca_clienti_portafoglio, get_campagne_portafoglio,
    get_appuntamenti_*), quindi gli serve la data di oggi.
    """
