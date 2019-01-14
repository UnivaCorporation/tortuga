# Copyright 2008-2018 Univa Corporation
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from typing import Optional

from tortuga.db.models.hardwareProfile import HardwareProfile
from tortuga.db.models.network import Network
from tortuga.db.models.nic import Nic
from tortuga.db.models.node import Node
from tortuga.db.models.softwareProfile import SoftwareProfile
from tortuga.db.nodesDbHandler import NodesDbHandler
from tortuga.exceptions.nicNotFound import NicNotFound
from tortuga.exceptions.nodeNotFound import NodeNotFound
from tortuga.exceptions.nodeAlreadyExists import NodeAlreadyExists
from tortuga.exceptions.commandFailed import CommandFailed
from .utility import get_attached_nic

from .resourceAdapter import ResourceAdapter


class PXEBootResourceAdapter(ResourceAdapter):
    """
    Resource adapter class for PXE boot enabled resource adapters
    """

    def __init__(self, addHostSession: Optional[str] = None):
        super().__init__(addHostSession=addHostSession)

        self._bhm = self.osObject.getOsBootHostManager(self._cm)
        self._nodesDbHandler = NodesDbHandler()

    def writeLocalBootConfiguration(self, node: Node,
                                    hardwareprofile: HardwareProfile,
                                    softwareprofile: SoftwareProfile) -> None:
        """
        Write PXE boot configuration files and add DHCP lease.

        :raises NicNotFound:
        """

        nic = self.__get_node_provisioning_nic(node, hardwareprofile)

        # Write out the PXE file
        self._bhm.writePXEFile(
            self.session, node, hardwareprofile=hardwareprofile,
            softwareprofile=softwareprofile, localboot=False)

        # Add a DHCP lease
        self._bhm.addDhcpLease(node, nic)

    def __get_node_provisioning_nic(
            self, node: Node, hardwareprofile: HardwareProfile) -> Nic:
        """
        Return Nic on provisioning network

        :raises NicNotFound:
        """

        prov_network = self.__get_provisioning_network(hardwareprofile)
        if not prov_network:
            # network not defined for hardware profile provisioning nic;
            # this should never happen...
            self.getLogger().warning(
                'Hardware profile [%s] provisioning network is undefined',
                hardwareprofile.name,
            )

            raise NicNotFound

        # Find the nic attached to the newly added node that is on
        # the same network as the provisioning nic.
        nic = get_attached_nic(node.nics, prov_network)
        if not nic:
            self.getLogger().warning(
                'Node [%s] does not have nic attached to network [%s/%s]',
                node.name,
                prov_network.address,
                prov_network.netmask,
            )

            raise NicNotFound

        if not nic.mac:
            self.getLogger().warning(
                'MAC address not defined for nic (ip=[%s]) on node [%s]',
                nic.ip,
                node.name
            )

            raise NicNotFound

        return nic

    def __get_provisioning_network(self, hardwareprofile: HardwareProfile) \
            -> Network:
        """
        Validate hardware profile and return provisioning Network.

        :raises NicNotFound:
        """

        if not hardwareprofile.nics:
            # Hardware profile has no provisioning NICs defined. This
            # shouldn't happen...

            self.getLogger().warning(
                'No provisioning nics defined in hardware profile [%s]',
                hardwareprofile.name
            )

            raise NicNotFound

        # Determine the provisioning nic for the hardware profile
        return hardwareprofile.nics[0].network

    def removeLocalBootConfiguration(self, node: Node) -> None:
        """Return PXE boot configuration files and DHCP lease."""

        self._bhm.rmPXEFile(node)

        self._bhm.removeDhcpLease(node)

    def validate_start_arguments(self, addNodesRequest: dict,
                                 dbHardwareProfile: HardwareProfile,
                                 dbSoftwareProfile: SoftwareProfile) -> None: \
            # pylint: disable=unused-argument,no-self-use
        '''
        :raises CommandFailed:
        :raises NodeAlreadyExists:
        '''

        if dbSoftwareProfile is None:
            raise CommandFailed(
                "Software profile must be provided when adding nodes"
                " to this hardware profile")

        if dbHardwareProfile.location != 'local':
            # Only ensure that required installer components are enabled when
            # hardware profile is marked as 'local'.
            return

        if not dbHardwareProfile.nics:
            raise CommandFailed(
                'Hardware profile [%s] does not have a provisioning'
                ' network defined' % dbHardwareProfile.name
            )

        # ensure 'dhcpd' component is enabled
        self.__is_dhcp_component_enabled(dbHardwareProfile, raise_exc=True)

        name_expected = dbHardwareProfile.nameFormat == '*'

        nodeDetails = addNodesRequest['nodeDetails'] \
            if 'nodeDetails' in addNodesRequest and \
            addNodesRequest['nodeDetails'] else None

        # extract host name from addNodesRequest
        name = nodeDetails[0]['name'] \
            if nodeDetails and 'name' in nodeDetails[0] else None

        mac_addr = None

        if nodeDetails and 'nics' in nodeDetails[0]:
            for nic in nodeDetails[0]['nics']:
                if 'mac' in nic:
                    mac_addr = nic['mac']
                    break

        # check if name is expected in nodeDetails
        if not nodeDetails and name_expected and not name:
            raise CommandFailed(
                'Name and MAC address must be specified for nodes'
                ' in hardware profile [%s]' % dbHardwareProfile.name
            )

        if not nodeDetails and not mac_addr:
            raise CommandFailed(
                'MAC address must be specified for nodes in'
                ' hardware profile [%s]' % dbHardwareProfile.name
            )

        # if host name specified, ensure host does not already exist
        if name:
            try:
                NodesDbHandler().getNode(self.session, name)

                raise NodeAlreadyExists('Node [%s] already exists' % name)
            except NodeNotFound:
                # node does not already exist
                pass

    def __is_dhcp_component_enabled(self, hardwareprofile, *,
                                    raise_exc: bool = False) -> bool:
        """
        Return bool indicating if dhcp component is enabled, optionally
        raise CommandFailed exception if 'raise_exc' is True.

        :raises CommandFailed:
        """

        # use hardware profile provisioning network to determine installer
        # node, if set. Otherwise, look it up...
        installer = hardwareprofile.nics[0].node \
            if hardwareprofile.nics else \
            self._nodesDbHandler.getNode(self.session, self._cm.getInstaller())

        components = [c for c in installer.softwareprofile.components
                      if c.name == 'dhcpd']

        if not components and raise_exc:
            raise CommandFailed(
                'dhcpd component must be enabled on the'
                ' installer in order to provision local nodes')

        return bool(components)
