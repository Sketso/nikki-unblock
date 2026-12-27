# Nipret 2.46.0

- Advanced → Devices: individual domain and domain-preset rules, with separate VPN/direct actions.
- Device overrides take priority over global routing and preserve the device's default route for other traffic.
- Built-in Jellyfin metadata preset (Fanart and TMDB); a NAS excluded from VPN may tunnel only those HTTP(S)/QUIC destinations.
- MAC-based client matching, dynamic DNS nftsets, DHCP address reconciliation, safe cleanup and config validation.
- Verified on OpenWrt dev and production routers with actual HTTP transfers; responsive editor tested at 320, 390, and 1366 px.

Scope: IPv4 HTTP(S) with Nikki TCP Redirect; QUIC with UDP TUN. Compatible domain-list presets are expanded when saved; the original application presets and global exclusions remain unchanged.
