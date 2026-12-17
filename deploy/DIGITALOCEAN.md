# Recommended hosting: DigitalOcean + a Kenyan domain

Selected on 4 November 2026 for this existing Python/SQLite/Docker application.

## Recommended starting setup

- DigitalOcean Basic Droplet: regular CPU, 2 GiB RAM, 1 vCPU, 50 GiB SSD. Published base price: USD 12/month, excluding optional services and applicable taxes.
- Ubuntu LTS image, Docker Engine and Compose plugin.
- Frankfurt (fra1) as an initial region. Measure latency on Kenyan networks before launch; no claim that this is the fastest route for every ISP.
- Domain suggestion: fanyailekitu254.co.ke, registered through Truehost. Availability and ownership have not been verified.
- Truehost's published standard .co.ke table lists KES 999 registration and KES 1,500 annual renewal. Checkout promotions and totals may differ.
- The existing Compose stack runs Caddy HTTPS, Gunicorn API, the background worker and persistent local SQLite together.

## Account steps

The owner must create/verify the DigitalOcean and registrar accounts, configure billing, and register an available domain. No purchase, server creation or domain registration has happened in this workspace.

Create the Droplet with an SSH public key. Keep the private key private. Enable provider monitoring and configure a cloud firewall:
- SSH TCP 22 from your administration IP only.
- HTTP TCP 80 and HTTPS TCP 443 for visitors.
- Do not expose the API's 3000 port or database files.

Provider backups, encrypted off-server database copies, email/SMS delivery and monitoring alerts have separate costs/configuration. A provider machine snapshot is not a substitute for a verified SQLite backup.

## DNS and configuration

After the domain is registered and a Droplet public IPv4 exists, add an A record:

| Type | Name | Value |
| --- | --- | --- |
| A | @ | The Droplet's public IPv4 |

Use the root domain as the canonical address initially. Do not add an IPv6 AAAA record until IPv6 is configured and tested on the server.

In the server's private .env, use the ACTUAL registered domain:

```dotenv
APP_DOMAIN=fanyailekitu254.co.ke
APP_ORIGIN=https://fanyailekitu254.co.ke
PAYMENT_MODE=disabled
AUTO_PAYOUTS=0
```

These domain values are examples until availability and registration are confirmed. Keep payment collection and automatic payouts disabled while configuring DNS, HTTPS and acceptance tests.

Follow ../LAUNCH.md for the remaining operator identity, policies, provider credentials, backups, monitoring and acceptance requirements. Caddy obtains HTTPS after valid DNS and reachable ports; the domain has not been activated here.

## Deployment handoff

Once the accounts, registered domain and server are ready, provide the registered domain and public server IP through the normal conversation. Configure SSH access through your normal secure local setup; never paste passwords, API tokens or a private key into chat.

The current session has no DigitalOcean connector or authenticated hosting access. Deployment needs access to the selected server before commands can be run there. The Docker recipe has not been exercised on a DigitalOcean host.

## Official references

- Droplet pricing: https://www.digitalocean.com/pricing/droplets
- Regions: https://docs.digitalocean.com/platform/regional-availability/
- Truehost domain pricing: https://truehost.co.ke/cloud/domain/pricing
- Docker on Ubuntu: https://docs.docker.com/engine/install/ubuntu/
