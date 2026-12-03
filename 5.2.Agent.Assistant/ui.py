"""
A2UI: lets the model answer with UI (tables, cards, lists, buttons), not just text.

The model writes the UI in a compact notation inside <a2ui>...</a2ui> tags.
The A2UI SDK does the hard parts:
  PROMPT     - tells the model which components exist and how to write them
  to_parts() - checks what the model wrote and turns it into A2UI messages
               (JSON) that the React app renders with real components
"""
from a2ui.catalog_transformers import ComponentPruningTransformer
from a2ui.core import A2uiError
from a2ui.core.basic_catalog import BasicCatalog
from a2ui.core.schema import ProtocolVersion
from a2ui.inference_formats import to_message_dicts
from a2ui.parser import A2uiPart
from a2ui.processor import A2uiRequestProcessor, CatalogConfig

# The basic catalog, cut down to the components a chat answer needs
# (a shorter list also makes a shorter prompt).
catalog = CatalogConfig(BasicCatalog(ProtocolVersion.V0_9), transformers=[ComponentPruningTransformer(
    ["Text", "Image", "Icon", "Row", "Column", "List", "Card", "Tabs", "Divider", "Button"])])
processor = A2uiRequestProcessor([catalog.transformed_catalog])

PROMPT = processor.prompt_snippet + """

Build a table as a Column of Rows: one Row per table row, one Text per cell, each cell with the
same weight as the cell above it. When the user clicks a Button, you get a message like
[Clicked "action_name"] {...the action's context...}."""


def to_parts(answer):
    """Split the model's answer into text parts and UI parts.

    Returns e.g. [{"text": "Here are..."}, {"ui": [<A2UI messages>]}].
    """
    try:
        parts = processor.parse_response(answer)
    except A2uiError as error:  # the model wrote UI that the renderer would reject
        return [{"text": f"{answer}\n\n(The UI above could not be shown: {error})"}]
    return [{"ui": to_message_dicts(part.a2ui)} if isinstance(part, A2uiPart) else {"text": part.text}
            for part in parts]
