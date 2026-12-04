
import json
import time

from django.core.files.base import ContentFile
from pydantic import BaseModel, field_serializer
from typing import Any, Optional

from infrastructure.talk.models import BuiltReply, Interaction


class MessageBase(BaseModel):
    message_id: str
    timestamp: int
    context_id: Optional[str] = None

    class Config:
        arbitrary_types_allowed = True

    def valid_time_interval(self, is_status=False, raise_exception=True):
        max_time = 60000 if is_status else 30000
        timestamp_server = int(time.time())
        long_time_interval = self.timestamp > timestamp_server + max_time

        if long_time_interval and raise_exception:
            raise Exception("YA TE PASASTE, ES MUCHO TIEMPO")
        return long_time_interval


class InteractionMessage(MessageBase):
    interaction: Optional[Interaction] = None

    def model_dump(self, *args, **kwargs) -> dict[str, Any]:
        original_dump = super().model_dump(*args, **kwargs)
        if self.interaction:
            original_dump["interaction"] = str(self.interaction)
        return original_dump

    def record_interaction(self, api_record, member_account, raw_data_in) -> bool:
        """Devuelve True si la interacción es nueva. `mid` es la PK y Meta
        reenvía el mismo webhook cuando no recibe un 2xx a tiempo, así que un
        reenvío debe reconocerse (y descartarse), no reventar por duplicado."""
        self.interaction, created = Interaction.objects.get_or_create(
            mid=self.message_id,
            defaults={
                "interaction_type_id": "default",
                "member_account": member_account,
                "timestamp": self.timestamp,
                "api_record_out": api_record,  # salida del servidor
                "raw_data_in": raw_data_in,
                "raw_data": json.loads(self.model_dump_json()),
            },
        )
        return created

    @field_serializer('interaction')
    def serialize_dt(self, interaction: Interaction | None, _info):
        if isinstance(interaction, Interaction):
            return interaction.mid
        return interaction


class TextMessage(InteractionMessage):
    text: str

    def record_interaction(self, api_record, member_account):
        return super().record_interaction(api_record, member_account, self.text)


class InteractiveMessage(InteractionMessage):
    payload: str
    title: Optional[str]
    built_reply: Optional[BuiltReply] = None

    def get_built_reply(self):
        try:
            self.built_reply = BuiltReply.objects.get(uuid=self.payload)
        except BuiltReply.DoesNotExist:
            self.built_reply = None

    def record_interaction(self, api_record, member_account):
        return super().record_interaction(api_record, member_account, self.payload)

    @field_serializer('built_reply')
    def serialize_built_reply(self, built_reply: BuiltReply | None, _info):
        # `model_dump_json()` (record_interaction) no sabe serializar el objeto
        # ORM BuiltReply; lo dejamos como su uuid. Sin esto, el tap real de un
        # botón (interactive button_reply) revienta con PydanticSerializationError.
        if isinstance(built_reply, BuiltReply):
            return str(built_reply.uuid)
        return built_reply


class WaFormReplyMessage(InteractionMessage):
    """Incoming WhatsApp Flows ("WaForm") completion (``nfm_reply``).

    ``flow_token`` correlates back to the ``BuiltReply`` created when the
    form was sent; ``selected`` holds the chosen option ids and
    ``selected_dependent`` those of the dependent list, if the Flow has one.
    """
    flow_token: str
    selected: list = []
    selected_dependent: list = []
    response: dict = {}

    def record_interaction(self, api_record, member_account):
        return super().record_interaction(
            api_record, member_account, json.dumps(self.response))


class EventMessage(MessageBase):
    status: str
    emoji: Optional[str]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._interaction = Interaction.objects.get(mid=self.message_id)

        """
        se puede generar el evento desde aqui, pero revisar si no se calcularan algunas otras acciones
        """

    @property
    def interaction(self):
        if not hasattr(self, "_interaction"):
            self._interaction = Interaction.objects.get(mid=self.message_id)
        return self._interaction


class MediaMessage(InteractionMessage):
    media_type: str
    mime_type: str
    sha256: str
    media_id: str

    caption: str | None = None
    filename: str | None = None
    voice: bool | None = None

    origin_content: Any
    origin_name: str | None = None

    def save_content(self):
        if not self.interaction:
            return
        if not self.origin_content:
            return
        if not self.origin_name:
            self.origin_name = f"{self.message_id}.{self.mime_type.split('/')[1]}"

        file = ContentFile(self.origin_content, name=self.origin_name)

        self.interaction.media_in_type = self.media_type
        self.interaction.media_in.save(self.origin_name, file, save=True)

    def record_interaction(self, api_record, member_account):
        _record_interaction = super()\
            .record_interaction(
                api_record, member_account,
                f"{self.media_type}: {self.caption}"
                if self.caption else self.media_type
        )

        self.save_content()

        return _record_interaction
