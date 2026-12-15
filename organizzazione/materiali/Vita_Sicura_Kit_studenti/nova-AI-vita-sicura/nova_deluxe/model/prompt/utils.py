import re
from nova_deluxe.utils.settings import get_settings, Settings
from nova_deluxe.model.prompt.dynamic_prompt import AGENT_KNOWLEDGE_BASE
from nova_deluxe.model.rag.products_registry import all_product_supported


def build_customized_prompt_parts(available_agents: list[str], current_agent: str) -> tuple[str, str]:

    agent_functions_list = []
    for agent_name in available_agents:
        if agent_name in AGENT_KNOWLEDGE_BASE:
            agent_functions_list.append(AGENT_KNOWLEDGE_BASE[agent_name]["function_description"])

    agent_functions_str = "\n".join(agent_functions_list)

    cross_questions_list = []

    triggered_questions = AGENT_KNOWLEDGE_BASE.get(current_agent, {}).get("cross_questions", [])

    for question_data in triggered_questions:

        if question_data["target_agent"] in available_agents:
            cross_questions_list.append(question_data["text"])

    cross_questions_str = "\n\n".join(cross_questions_list)

    return agent_functions_str, cross_questions_str


def get_list_of_supported_product(graph_type: str, settings: Settings = None) -> str:
    product_settings_map = all_product_supported

    product_descriptions = []
    for product_key, product_settings in product_settings_map.items():
        # Nome leggibile (display_name, altrimenti spazi prima delle maiuscole) + famiglia prodotto
        formatted_name = product_settings.display_name or re.sub(r'(?<!^)(?=[A-Z])', ' ', str(product_key))
        if product_settings.famiglia:
            formatted_name = f"{formatted_name} ({product_settings.famiglia})"

        # Get description if available, otherwise use empty string
        description = product_settings.description if product_settings.description else ""

        # Format the product entry
        if description:
            product_entry = f"{formatted_name}: {description}"
        else:
            product_entry = formatted_name

        product_descriptions.append(product_entry)

    return '* ' + '\n* '.join(product_descriptions)
