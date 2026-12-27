import logging

from gns_api.ipam import Ipam

from net_tools.models import EndpointOwner

logger = logging.getLogger(__name__)


class IpamHandler:
    ipam = Ipam()

    @classmethod
    def get_vlan_name(cls, ip_addr: str) -> str:
        data = cls.ipam.get_location_name(ip_addr)["data"]
        if not data:
            return EndpointOwner.UNKNOWN
        location_name, subnet = data[0]["name"], data[0]["subnet"]
        vlan_name = cls.ipam.get_vlan_name(location_name, subnet)
        return vlan_name
