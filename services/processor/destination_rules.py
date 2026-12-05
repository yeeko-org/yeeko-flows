from infrastructure.box.models import Destination
from django.db.models import QuerySet

from infrastructure.member.models.member import Member


class EndDestinationNotFound(Exception):
    def __init__(self):
        super().__init__("Destination not found")


def destination_find(
        destinations: QuerySet[Destination], member: Member,
        platform_name: str, raise_exception: bool = True
) -> Destination | None:

    destinations_list = list(destinations)
    # A lone conditional destination still has to meet its rules.
    if len(destinations_list) == 1 and destinations_list[0].is_default:
        return destinations_list[0]

    default_destination = None

    for destination in destinations:

        if destination.is_default:
            default_destination = destination
            evalue = False
        else:
            evalue = destination.evalue_condition_rules(member, platform_name)

        if evalue:
            return destination

    default_destination = default_destination

    if not default_destination and raise_exception:
        raise EndDestinationNotFound()
    return default_destination
