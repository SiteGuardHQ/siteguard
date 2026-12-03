# Private owner pilot

This is a proposed deployment, not a running service. Use a Linux host with Docker Compose and Caddy installed on the host. Do not enable customer services.

1. Choose a host and domain only after approving costs. Point the domain DNS to the host. Restrict inbound traffic to HTTPS/HTTP and administrative SSH from trusted sources where possible. Do not expose ports 3000 or 8000.
2. Clone the repository. Copy .env.example to .env, restrict permissions (chmod 600 .env), and generate independent random API token and owner password (openssl rand -hex 32 for each). Never commit secrets.
3. Keep all three experimental customer flags at 0. Review sites.json and use only approved public targets. Run docker compose config --quiet and docker compose up -d --build.
4. Configure host Caddy with deploy/Caddyfile. Set SITEGUARD_DOMAIN to the chosen hostname and SITEGUARD_OWNER_HASH to the bcrypt hash produced by interactive caddy hash-password using the SAME owner password as .env. Supply these variables to the Caddy service securely. Validate the configuration with the variables present before reloading. Do not place plaintext passwords in shell history.
5. Verify HTTPS, authentication challenge on the root page, wrong password rejection, customer route rejection, dashboard data loading and that raw ports are unreachable externally. The proxy preserves the Authorization header for the existing owner API check.
6. Verify monitoring persistence across restart, configure encrypted off-host backups and test restoration before relying on the service.

Caddy obtains certificates when DNS, network reachability and certificate authority requirements are satisfied. This configuration has not been tested on a live host. No provider, domain or paid service has been selected.
