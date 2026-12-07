"""Render a review-only nftables policy. Never changes the host firewall."""
import argparse
import ipaddress

BLOCKED = (
    "0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8",
    "169.254.0.0/16", "172.16.0.0/12", "192.0.0.0/24",
    "192.0.2.0/24", "192.88.99.0/24", "192.168.0.0/16",
    "198.18.0.0/15", "198.51.100.0/24", "203.0.113.0/24",
    "224.0.0.0/4", "240.0.0.0/4",
)

def render(uid, resolver, host_public_ip, extra_denied=()):
    if type(uid) is not int or not 1 <= uid < 4294967295:
        raise ValueError("Dedicated non-root checker UID required")
    resolver = ipaddress.IPv4Address(resolver)
    host = ipaddress.IPv4Address(host_public_ip)
    if not host.is_global or host.is_multicast or host.is_reserved:
        raise ValueError("Actual server public IPv4 required")
    blocked = [ipaddress.IPv4Network(x) for x in BLOCKED]
    blocked.append(ipaddress.IPv4Network(f"{host}/32"))
    blocked.extend(ipaddress.IPv4Network(x, strict=True) for x in extra_denied)
    if not resolver.is_global or resolver.is_multicast or resolver.is_reserved or any(resolver in n for n in blocked):
        raise ValueError("Select an approved public IPv4 DNS resolver outside denied ranges")
    denied = ", ".join(str(x) for x in ipaddress.collapse_addresses(blocked))
    return f"""# Review-only candidate. Install only after host-specific validation.
# UID must belong exclusively to siteguard-checker.
table inet siteguard_checker {{
    chain restricted {{
        meta nfproto ipv6 counter drop
        fib daddr type local counter drop
        oifname "lo" counter drop
        ip daddr {{ {denied} }} counter drop
        ip daddr {resolver} udp dport 53 counter accept
        ip daddr {resolver} tcp dport 53 counter accept
        ip daddr {resolver} counter drop
        meta nfproto ipv4 tcp dport {{ 80, 443 }} counter accept
        counter drop
    }}
    chain outbound {{
        type filter hook output priority 10; policy accept;
        meta skuid {uid} jump restricted
    }}
}}
"""

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--uid", required=True, type=int)
    parser.add_argument("--resolver", required=True)
    parser.add_argument("--host-public-ip", required=True)
    parser.add_argument("--deny", action="append", default=[], help="Additional operator/internal IPv4 CIDR; repeat as needed")
    args = parser.parse_args()
    try:
        print(render(args.uid,args.resolver,args.host_public_ip,args.deny), end="")
    except ValueError as exc:
        parser.error(str(exc))

if __name__ == "__main__":
    main()
