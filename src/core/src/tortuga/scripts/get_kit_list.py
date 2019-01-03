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

from tortuga.cli.tortugaCli import TortugaCli
from tortuga.objects.kit import Kit
from tortuga.wsapi.kitWsApi import KitWsApi


class GetKitListCli(TortugaCli):
    """
    Get kit command line interface.
    """

    def parseArgs(self, usage: Optional[str] = None):
        self.addOptionGroup('Display Options', '')

        self.addOptionToGroup(
            'Display Options',
            '--os',
            help='Display OS kits only',
            action='store_true',
            default=False,
            dest='osonly'
        )

        self.addOptionToGroup(
            'Display Options',
            '--all',
            help='Display all kits (including failed installs)',
            action='store_true',
            default=False,
            dest='all'
        )

        super().parseArgs(usage=usage)

    def runCommand(self):
        self.parseArgs(usage=_("""
Returns the list of kits available in the system.
"""))

        args = self.getArgs()

        api = KitWsApi(username=self.getUsername(),
                       password=self.getPassword(),
                       baseurl=self.getUrl(),
                       verify=self._verify)

        kit_list = api.getKitList(installed_only=(not args.all))
        if args.osonly:
            kit_list = [kit for kit in kit_list if kit.getIsOs()]

        kit_list.sort(key=lambda kit: kit.getName())

        for kit in kit_list:
            status = ''
            if args.all:
                if kit.getStatus() == Kit.STATUS_UNKNOWN:
                    status = ' (Unknown)'
                elif kit.getStatus() == Kit.STATUS_INSTALLED:
                    status = ' (Installed)'
                elif kit.getStatus() == Kit.STATUS_UNINSTALLED:
                    status = ' (Not installed)'
                elif kit.getStatus() == Kit.STATUS_INVALID:
                    msg = ''
                    if kit.getStatusMessage():
                        msg = ': {}'.format(kit.getStatusMessage())
                    status = ' (Invalid{})'.format(msg)

            print('{}{}'.format(str(kit), status))


def main():
    GetKitListCli().run()
