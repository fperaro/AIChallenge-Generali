from io import StringIO
import logging

logger = logging.getLogger("nova_core_logger")


def formatting_context(context):
    """Formatta i chunk recuperati (lista di (Document, score)) nel formato atteso dai prompt RAG.

    I chunk con `footer` (edizione) riportano il blocco <METADATA>
    usato dai prompt per la sezione RIFERIMENTI.
    """

    formatted_context = StringIO()
    definitions = {}

    for chunk in context:
        meta = chunk[0].metadata
        page_content = chunk[0].page_content

        if not meta.get("footer"):
            #continue
            formatted_context.write(
                f"<PAGE_CONTENT>\n{page_content}\n")
            continue

        meta.setdefault("solution", "")

        formatted_context.write(
            f"<PAGE_CONTENT>\n{page_content}\n<METADATA>\n"
            f"Numero Pagina: {meta.get('page_number', '')}\n"
            f"Titolo: {meta.get('header', '')}\n"
            f"Edizione: {meta.get('footer', '')}\n"
            f"Sezione: {meta.get('title', '')}\n"
            f"Articolo: {meta.get('article', '')}\n"
            f"Soluzione: {meta.get('solution', '')}\n"
            f"Keywords: {meta.get('keywords', '')}\n"
            f"Documento: {meta.get('filename', '')}\n"
            "\n"
        )

        if meta.get('definizioni'):
            definitions.update(meta['definizioni'])

    if definitions:
        formatted_context.write(f"Definizioni: {definitions}\n\n<---------->\n")

    return formatted_context.getvalue()
