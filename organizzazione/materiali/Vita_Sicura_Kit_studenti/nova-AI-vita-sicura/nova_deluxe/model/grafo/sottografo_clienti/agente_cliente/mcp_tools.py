# Typing imports
from typing import (
    Annotated, Optional
)
from langgraph.prebuilt import InjectedState
from langchain_core.tools import tool

from nova_deluxe.model.grafo.sottografo_clienti.agente_cliente import mcp_tools_fun, tools_fun

import logging
logger = logging.getLogger('nova_core_logger')


@tool
def get_target_market_cliente(user_cdagente: Annotated[str, InjectedState("user_cdagente")], codice_cliente: str):
    """
        Funzione che preso in input il codice_cliente del cliente ritorna il target market
        dell'ultimo profilo raccolto: profilo e propensione al rischio, orizzonte
        temporale, preferenze di sostenibilità (ESG) e livello di conoscenza ed
        esperienza finanziaria.
        Args:
            codice_cliente : codice_cliente del cliente

        Returns:
            target_market_json: json con il target market del cliente
    """

    return mcp_tools_fun.get_target_market_cliente_fun(codice_cliente, user_cdagente)


@tool
def get_bisogni_cliente(user_cdagente: Annotated[str, InjectedState("user_cdagente")], codice_cliente: str):
    """
        Funzione che preso in input il codice_cliente del cliente ritorna l'ultimo profilo
        di dialogo: bisogni espressi e obiettivi per area (persona, patrimonio,
        investimento, previdenza, risparmio), risorse economiche dichiarate
        (reddito, liquidità, attività finanziarie, immobili) e nucleo familiare.
        Args:
            codice_cliente : codice_cliente del cliente

        Returns:
            bisogni_json: json con bisogni e risorse economiche del cliente
    """

    return mcp_tools_fun.get_bisogni_cliente_fun(codice_cliente, user_cdagente)


@tool
def get_portafoglio_cliente(user_cdagente: Annotated[str, InjectedState("user_cdagente")], codice_cliente: str):
    """
        Funzione che preso in input il codice_cliente del cliente ritorna il portafoglio
        polizze in vigore e uscite: elenco dettagliato (numero, prodotto, stato, ruolo
        del cliente, assicurato, premio, rateazione, decorrenza, scadenza, capitali) e
        totali aggregati (polizze in vigore e uscite, premio in vigore).
        Args:
            codice_cliente : codice_cliente del cliente

        Returns:
            portafoglio_json: json con il portafoglio polizze del cliente
    """

    return mcp_tools_fun.get_portafoglio_cliente_fun(codice_cliente, user_cdagente)


@tool
def get_alert_cliente(user_cdagente: Annotated[str, InjectedState("user_cdagente")], codice_cliente: str):
    """
        Funzione che preso in input il codice_cliente del cliente ritorna le criticità
        sul cliente: arretrati di pagamento, priorità di scadenza, eventuale proroga
        o salto rata e KPI semaforo di rischio.
        Args:
            codice_cliente : codice_cliente del cliente

        Returns:
            alert_json: json con gli alert del cliente
    """

    return mcp_tools_fun.get_alert_cliente_fun(codice_cliente, user_cdagente)


@tool
def get_nbo_cliente(user_cdagente: Annotated[str, InjectedState("user_cdagente")], codice_cliente: str):
    """
        Funzione che preso in input il codice_cliente del cliente ritorna il Next Best
        Offer (prodotti e aree di bisogno consigliati), i bisogni per area
        (risparmio, investimento, previdenza, protezione patrimonio/beni/persona,
        assistenza e soccorso) e i flag di vendita abilitata.
        Args:
            codice_cliente : codice_cliente del cliente

        Returns:
            nbo_json: json con il next best offer del cliente
    """

    return mcp_tools_fun.get_nbo_cliente_fun(codice_cliente, user_cdagente)


@tool
def get_campagne_attive_cliente(user_cdagente: Annotated[str, InjectedState("user_cdagente")], codice_cliente: str):
    """
        Funzione che preso in input il codice_cliente del cliente ritorna le campagne
        marketing attive sul cliente: nome campagna e offerta, periodo, canale,
        stato e azione target e, se presente, l'ultimo esito registrato.
        Args:
            codice_cliente : codice_cliente del cliente

        Returns:
            campagne_json: json con le campagne attive sul cliente
    """

    return mcp_tools_fun.get_campagne_attive_cliente_fun(codice_cliente, user_cdagente)


@tool
def get_anagrafica_cliente(user_cdagente: Annotated[str, InjectedState("user_cdagente")], codice_cliente: str):
    """
        Funzione che preso in input il codice_cliente del cliente ritorna l'anagrafica:
        nome, data e luogo di nascita, residenza, professione, profilo IDD, orizzonte
        temporale, capacità di sostenere perdite, fasce di reddito e patrimonio,
        preferenze di sostenibilità, date di ultima e prossima visita e IBAN di
        pagamento delle polizze.
        Args:
            codice_cliente : codice_cliente del cliente

        Returns:
            anagrafica_json: json con l'anagrafica del cliente
    """

    return mcp_tools_fun.get_anagrafica_cliente_fun(codice_cliente, user_cdagente)


# Stesso nome del tool dell'app consulente: con client_data_source="mcp" sostituisce get_brief_cliente
# nel client_agent e il prompt del brief resta invariato.
@tool("get_brief_cliente")
def get_brief_cliente_mcp(token: Annotated[str, InjectedState("token")],
                          user_id: Annotated[str, InjectedState("user_id")],
                          logging_context: Annotated[str, InjectedState("logging_context")],
                          user_cdagente: Annotated[str, InjectedState("user_cdagente")],
                          codice_cliente: str):
    """
        Funzione che preso in input il codice_cliente del cliente ritorna un json con le
        informazioni per il brief del cliente: anagrafica, target market, portafoglio
        polizze, alert, Next Best Offer, campagne attive, ultimi appuntamenti passati,
        appuntamenti futuri e note.
        Args:
            codice_cliente : codice_cliente del cliente

        Returns:
            brief_cliente_json: json con informazioni relative al cliente
    """

    return tools_fun.get_brief_cliente_mcp_fun(token, codice_cliente, user_id, logging_context, user_cdagente)


@tool
def get_appuntamenti_settimana(user_cdagente: Annotated[str, InjectedState("user_cdagente")],
                               data_riferimento: Optional[str] = None,
                               codice_cliente: Optional[str] = None):
    """
        Funzione che ritorna gli appuntamenti in agenda dell'utente (il consulente)
        nella settimana da lunedì a domenica che contiene data_riferimento; se
        data_riferimento non viene passata, ritorna la settimana corrente.
        Per ogni appuntamento sono presenti tipo, stato, codice_soggetto del cliente,
        orari, luogo, motivazione, note ed esito.
        Args:
            data_riferimento: data nel formato YYYY-MM-DD di cui prendere la settimana,
                              oppure None per la settimana corrente
            codice_cliente: codice_cliente del cliente, da passare SOLO se la domanda riguarda un
                 cliente specifico per avere solo gli appuntamenti con lui; None per
                 l'agenda completa del consulente

        Returns:
            appuntamenti_json: json con gli appuntamenti della settimana
    """

    return mcp_tools_fun.get_appuntamenti_settimana_fun(user_cdagente, data_riferimento, codice_cliente)


@tool
def get_appuntamenti_passati(user_cdagente: Annotated[str, InjectedState("user_cdagente")],
                             data_da: Optional[str] = None,
                             data_a: Optional[str] = None,
                             codice_cliente: Optional[str] = None):
    """
        Funzione che ritorna gli appuntamenti passati dell'utente (il consulente) tra
        data_da e data_a incluse, con il relativo esito e il cliente associato.
        Se le date non vengono passate considera gli ultimi 30 giorni fino a ieri.
        Args:
            data_da: data di inizio nel formato YYYY-MM-DD, oppure None
            data_a: data di fine nel formato YYYY-MM-DD, oppure None
            codice_cliente: codice_cliente del cliente, da passare SOLO se la domanda riguarda un
                 cliente specifico per avere solo gli appuntamenti con lui; None per
                 l'agenda completa del consulente

        Returns:
            appuntamenti_json: json con gli appuntamenti passati e il conteggio degli esiti
    """

    return mcp_tools_fun.get_appuntamenti_passati_fun(user_cdagente, data_da, data_a, codice_cliente)


@tool
def get_appuntamenti_futuri(user_cdagente: Annotated[str, InjectedState("user_cdagente")],
                            data_da: Optional[str] = None,
                            data_a: Optional[str] = None,
                            codice_cliente: Optional[str] = None):
    """
        Funzione che ritorna gli appuntamenti in agenda dell'utente (il consulente)
        tra data_da e data_a incluse. Se le date non vengono passate considera da oggi
        ai prossimi 90 giorni.
        Args:
            data_da: data di inizio nel formato YYYY-MM-DD, oppure None
            data_a: data di fine nel formato YYYY-MM-DD, oppure None
            codice_cliente: codice_cliente del cliente, da passare SOLO se la domanda riguarda un
                 cliente specifico per avere solo gli appuntamenti con lui; None per
                 l'agenda completa del consulente

        Returns:
            appuntamenti_json: json con gli appuntamenti futuri
    """

    return mcp_tools_fun.get_appuntamenti_futuri_fun(user_cdagente, data_da, data_a, codice_cliente)


# Tool sul portafoglio del consulente (nessun cliente specifico): usati da portafoglio_agent
@tool
def cerca_clienti_portafoglio(user_cdagente: Annotated[str, InjectedState("user_cdagente")],
                              mesi_senza_visita: Optional[int] = None,
                              mesi_senza_profilo: Optional[int] = None,
                              comune: Optional[str] = None,
                              via: Optional[str] = None,
                              campagna: Optional[str] = None,
                              solo_in_campagna: bool = False,
                              priorita_scadenza: Optional[str] = None,
                              solo_con_nbo: bool = False,
                              ordina_per: Optional[str] = None,
                              limite: Optional[int] = None):
    """
        Funzione che cerca nel portafoglio dell'utente (il consulente) i clienti che
        rispettano i filtri indicati, combinati in AND. Per ogni cliente ritorna nome,
        cognome, data di nascita, indirizzo, comune, date di ultima visita, ultimo
        profilo, ultimo e prossimo appuntamento, priorità di scadenza, prodotti
        consigliati (NBO) e campagne attive con il loro stato.
        Args:
            mesi_senza_visita: clienti non visitati da più di N mesi (inclusi i mai visitati)
            mesi_senza_profilo: clienti con profilo di dialogo più vecchio di N mesi (inclusi i mai profilati)
            comune: comune di residenza dei clienti (es. "Capaci")
            via: parte del nome della via di residenza (es. "fratelli poggini")
            campagna: parte del nome della campagna (es. "winback", "Cross Selling", "Previdenza Fine Anno")
            solo_in_campagna: True per avere solo i clienti con almeno una campagna attiva
            priorita_scadenza: "A" (alta), "M" (media) o "B" (bassa)
            solo_con_nbo: True per avere solo i clienti con un prodotto consigliato
            ordina_per: "ultima_visita" (visitati meno di recente per primi, default),
                        "priorita" (priorità di scadenza più alta per prima) o "nome"
            limite: numero massimo di clienti da restituire (default 30, massimo 100)

        Returns:
            clienti_json: json con numero di clienti trovati, flag troncato ed elenco clienti
    """

    return mcp_tools_fun.cerca_clienti_portafoglio_fun(
        user_cdagente,
        mesi_senza_visita=mesi_senza_visita,
        mesi_senza_profilo=mesi_senza_profilo,
        comune=comune,
        via=via,
        campagna=campagna,
        solo_in_campagna=solo_in_campagna,
        priorita_scadenza=priorita_scadenza,
        solo_con_nbo=solo_con_nbo,
        ordina_per=ordina_per,
        limite=limite,
    )


@tool
def get_campagne_portafoglio(user_cdagente: Annotated[str, InjectedState("user_cdagente")]):
    """
        Funzione che ritorna le campagne commerciali attive sui clienti del portafoglio
        dell'utente (il consulente), con il numero di clienti per campagna e per stato
        (es. "Da lavorare", "Da contattare", "Visitato positivo"). Per l'elenco dei
        clienti di una campagna usare cerca_clienti_portafoglio con il parametro campagna.

        Returns:
            campagne_json: json con le campagne attive nel portafoglio
    """

    return mcp_tools_fun.get_campagne_portafoglio_fun(user_cdagente)
