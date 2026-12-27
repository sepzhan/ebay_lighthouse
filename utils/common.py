import logging

from django.conf import settings

from network.models import WlcPeer

logger = logging.getLogger(__name__)


def get_peer_wlc(wlc: str) -> str | None:
    """
    Get the peer WLC name from the WLC name
    :param wlc: WLC name
    :return: peer WLC name
    """
    peer_qs = WlcPeer.objects.filter(wlc_name=wlc)
    first_peer = peer_qs.first()
    if first_peer is not None:
        return first_peer.peer_name
    logger.error(f"{settings.WLC_PEER_SYNC_EMAIL_SEND_TAG} can not find WLC peer for {wlc}")
    return None
