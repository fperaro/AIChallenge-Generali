from nova_deluxe.model.grafo.sottografo_financial.agente_report import tools_fun
import logging

logger = logging.getLogger('nova_core_logger')

# I file sono segnaposto in nova_deluxe/mock/data/financial/documents/<file_type>/<bkt_filename>.
# NB: alcune chiavi non coincidono con i valori
# ammessi da DocumentOutputFinancial.doc_key (es. "guida_incontro" vs "guida_incontro_cliente").
FINANCIAL_FILES_SETTINGS: dict = {
    # ==========================================
    # 1. CATEGORIE GENERALI
    # ==========================================
    'financial_news': {
        'file_type': "pdf_output/short",
        'file_key': 'pdf',
        'bkt_filename': 'bollettino_mercati_settimanale.pdf',
        'message': "Stai eseguendo il download del financial news..."
    },
    'panoramica_gestioni': {
        'file_type': "documenti_finanziari",
        'file_key': 'pdf',
        'bkt_filename': 'PanoramicaGestioniEFondi.pdf',
        'message': "Stai eseguendo il download del sottostante finanziario..."
    },
    'podcast': {
        'file_type': "podcast_output",
        'file_key': 'mp3',
        'bkt_filename': 'vita_sicura_mercati_in_ascolto.mp3',
        'message': "Stai eseguendo il download del podcast..."
    },
    'guida_incontro_cliente': {
        'file_type': "documenti_finanziari",
        'file_key': 'pdf',
        'bkt_filename': 'GuidaIncontroCliente.pdf',
        'message': "Stai eseguendo il download della Guida all'Incontro Cliente..."
    },

    # ==========================================
    # 2. FUTURO SICURO - GESTIONE SU MISURA
    # ==========================================
    'futuro_sicuro_schede_fondi': {
        'file_type': "documenti_finanziari",
        'file_key': 'pdf',
        'bkt_filename': 'SchedeFondiFuturoSicuro.pdf',
        'message': "Stai eseguendo il download del report Fondi Interni (Gestione Su Misura)..."
    },
    'futuro_sicuro_composizioni_suggerite': {
        'file_type': "documenti_finanziari",
        'file_key': 'pdf',
        'bkt_filename': 'ComposizioniSuggerite.pdf',
        'message': "Stai eseguendo il download dei sottostanti finanziari della gestione su misura..."
    },

    # ==========================================
    # 3. FUTURO SICURO - GESTIONE PROGRAMMATA
    # ==========================================
    'futuro_sicuro_osservatorio_percorsi': {
        'file_type': "documenti_finanziari",
        'file_key': 'pdf',
        'bkt_filename': 'OsservatorioPercorsiInvestimento.pdf',
        'message': "Stai eseguendo il download del Osservatorio Percorsi di Investimento..."
    },
    'futuro_sicuro_approfondimento_azionario': {
        'file_type': "documenti_finanziari",
        'file_key': 'pdf',
        'bkt_filename': 'ApprofondimentoAzionario.pdf',
        'message': "Stai eseguendo il download del Approfondimento Comparto Azionario (Gestione Programmata)..."
    },
    'futuro_sicuro_approfondimento_obbligazionario': {
        'file_type': "documenti_finanziari",
        'file_key': 'pdf',
        'bkt_filename': 'ApprofondimentoObbligazionario.pdf',
        'message': "Stai eseguendo il download del Approfondimento Comparto Obbligazionario (Gestione Programmata)..."
    },
    'futuro_sicuro_ribilanciamento_percorsi': {
        'file_type': "documenti_finanziari",
        'file_key': 'pdf',
        'bkt_filename': 'FuturoSicuroRibilanciamentoPercorsi.pdf',
        'message': "Stai eseguendo il download del documento Ribilanciamento dei Percorsi..."
    },
}


def get_file_base64(type_file, bkt_filename) -> str:
    """
    Reads a file from the local mock folder and converts it to base64.

    Returns:
        str: Base64 encoded string of the file
    """

    return tools_fun.get_file_base64_fun(type_file=type_file, bkt_filename=bkt_filename)
