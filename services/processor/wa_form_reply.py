from typing import Optional

from infrastructure.box.models import Piece
from infrastructure.talk.models import BuiltReply
from infrastructure.xtra.models import Extra
from services.processor.piece import PieceProcessor
from services.request.message_model import WaFormReplyMessage
from services.response.abstract import ResponseAbc


class WaFormReplyProcessor:
    """Handle a WhatsApp Flows ("WaForm") completion (``nfm_reply``).

    Looks up the ``BuiltReply`` that ``MultipleSelectBehavior`` created
    (via ``flow_token``), writes the chosen ids into the target JSON
    extra as a list, and advances to the destination piece. No separate
    confirmation step: writing and advancing happen in one shot.
    """

    def __init__(
            self, message: WaFormReplyMessage, response: ResponseAbc
    ) -> None:
        self.message = message
        self.response = response

    def process(self) -> None:
        built_reply = BuiltReply.objects.filter(
            uuid=self.message.flow_token, is_for_write=True).first()
        if not built_reply:
            self.response.add_error(
                {"processor": "wa_form_reply",
                 "error": "BuiltReply no encontrado",
                 "flow_token": self.message.flow_token}
            )
            return

        params = built_reply.params or {}

        extra = self._get_extra(params.get("extra"))
        if not extra:
            return

        selected = self._merged_selection(params.get("gateway_option"))
        self._validate_count(params, selected)

        self.response.set_trigger(
            built_reply, is_direct=True,
            interaction_in=self.message.interaction)

        self.response.add_extra_value(
            extra, selected, self.message.interaction, origin="payload")

        self._process_destination(params.get("dest_piece_pk"))

    def _get_extra(self, extra_name: Optional[str]) -> Optional[Extra]:
        if not extra_name:
            self.response.add_error(
                {"processor": "wa_form_reply",
                 "error": "El BuiltReply no tiene 'extra' en params"}
            )
            return None

        extra = Extra.objects.filter(
            name=extra_name, space=self.response.sender.account.space,
            deleted=False,
        ).first()
        if not extra:
            self.response.add_error(
                {"processor": "wa_form_reply",
                 "error": f"No se encontró el extra '{extra_name}'"}
            )
        return extra

    def _merged_selection(self, gateway_option: Optional[str]) -> list:
        """One list: the main ids plus the dependent ones, without the
        gateway, which only reveals the dependent list.

        The Flow still returns the dependent ids when the person ticked
        some and then unticked the gateway (the list hides, its values
        stay), so they count only while the gateway is selected."""
        selected = list(self.message.selected)
        if not gateway_option or gateway_option not in selected:
            return selected
        merged = [s for s in selected if s != gateway_option]
        merged += [s for s in self.message.selected_dependent
                   if s not in merged]
        return merged

    def _validate_count(self, params: dict, selected: list) -> None:
        # Non-blocking: the published Flow already enforces required/min/max
        # client-side; this is a server-side safety net that only logs.
        count = len(selected)
        min_items = params.get("min") or 0
        max_items = params.get("max")

        if count < min_items or (max_items is not None and count > max_items):
            self.response.add_error(
                {"processor": "wa_form_reply",
                 "error": "Cantidad de opciones fuera de rango",
                 "count": count, "min": min_items, "max": max_items}
            )

    def _process_destination(self, dest_piece_pk) -> None:
        piece = Piece.objects.filter(pk=dest_piece_pk, deleted=False).first()
        if not piece:
            self.response.add_error(
                {"processor": "wa_form_reply",
                 "error": "Pieza destino no encontrada",
                 "dest_piece_pk": dest_piece_pk}
            )
            return

        PieceProcessor(piece, self.response).process()
