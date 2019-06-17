# Copyright 2008-2019 Univa Corporation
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


class tortuga_kit_base::common::nfs {
  contain tortuga_kit_base::common::nfs::package
  contain tortuga_kit_base::common::nfs::service
  contain tortuga_kit_base::common::nfs::mountd

  if $facts['os']['family'] == 'RedHat' {
    if versioncmp($facts['os']['release']['major'], '7') < 0 {
      $svcname = 'nfs'
    } else {
      $svcname = 'nfs-server'
    }
  } else {
    $svcname = 'nfs'
  }
}

class tortuga_kit_base::common::nfs::package {
  require tortuga::packages

  $pkgname = $facts['os']['family'] ? {
    'RedHat' => 'nfs-utils',
    'Debian' => 'nfs-common',
    default  => undef,
  }

  if $pkgname {
    ensure_packages([$pkgname], {'ensure' => 'installed'})
  }
}

class tortuga_kit_base::common::nfs::service {
  require tortuga_kit_base::common::nfs::package

  # sysvinit will not automatically start 'rpcbind' service if not already
  # running (systemd will)
  if $facts['os']['family'] == 'RedHat' and versioncmp($facts['os']['release']['major'], '7') < 0 {
    service { 'rpcbind':
      ensure => running,
      enable => true,
    }
  }
}

class tortuga_kit_base::common::nfs::mountd(
  Optional[Stdlib::Port] $port = undef) {

  $config_file = $facts['os']['family'] ? {
    'RedHat' => '/etc/sysconfig/nfs',
    'Debian' => '/etc/default/nfs-kernel-server',
    default  => undef,
  }

  # the method on Debian families requires appending to an existing string
  # make choice to only support RedHat and derivatives for now
  if $port =~ NotUndef and $facts['os']['family'] == 'RedHat' {
    file_line { 'static port for rpc.mountd':
      path   => $config_file,
      line   => "MOUNTD_PORT=${port}",
      match  => '^#?MOUNTD_PORT=',
      notify => Service[$tortuga_kit_base::common::nfs::svcname],
    }
  }
}
