"""Explicit Windows development LAN binding; no wildcard or public-address fallback."""

import ipaddress
import json
import subprocess
import sys

PRIVATE_NETWORKS = tuple(ipaddress.ip_network(n) for n in
                         ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16'))

# Static command, no user-controlled interpolation; .NET does not require admin.
INTERFACE_COMMAND = r'''
$ErrorActionPreference = 'Stop'
@([System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() |
  Where-Object { $_.OperationalStatus -eq 'Up' -and
    $_.NetworkInterfaceType.ToString() -in @('Ethernet', 'Wireless80211') } |
  ForEach-Object { $_.GetIPProperties().UnicastAddresses |
    Where-Object { $_.Address.AddressFamily -eq 'InterNetwork' } |
    ForEach-Object { $_.Address.ToString() } }) | ConvertTo-Json -Compress
'''


def local_lan_addresses():
    if sys.platform != 'win32':
        raise ValueError('Development LAN interface validation currently supports Windows only.')
    try:
        result = subprocess.run(
            ['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', INTERFACE_COMMAND],
            capture_output=True, text=True, check=True, timeout=10,
            creationflags=subprocess.CREATE_NO_WINDOW)
        values = json.loads(result.stdout) if result.stdout.strip() else []
        return {values} if isinstance(values, str) else set(values)
    except (OSError, subprocess.SubprocessError, ValueError, TypeError):
        raise ValueError('Could not verify local LAN interfaces.') from None


def bind_host(dev_lan_host=None):
    if dev_lan_host is None:
        return '127.0.0.1'
    try:
        address = ipaddress.IPv4Address(dev_lan_host)
    except ipaddress.AddressValueError:
        raise ValueError('Development LAN requires a literal private IPv4 address.') from None
    if not any(address in network for network in PRIVATE_NETWORKS):
        raise ValueError('Development LAN requires an RFC1918 address, never a public or wildcard bind.')
    if str(address) not in local_lan_addresses():
        raise ValueError('Development LAN address must belong to an active local Ethernet/Wi-Fi interface.')
    return str(address)
