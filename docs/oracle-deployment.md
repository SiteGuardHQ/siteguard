# Oracle backend deployment

The existing Ubuntu pilot runs SiteGuard and its monitoring timer using systemd.
The root-owned /usr/local/sbin/siteguard-deploy script checks GitHub every five
minutes for the latest successful manual run of the Approve Oracle backend
deployment workflow on main. No deployment SSH key is required.

## Routine releases

1. Review the intended changes on main.
2. Open Actions > Approve Oracle backend deployment > Run workflow, select main,
   and run it. Only a successful test run is eligible for deployment.
3. Verify the revision on the server with `git -C ~/siteguard rev-parse HEAD`.
   Inspect `sudo journalctl -u siteguard-deploy.service -n 30 --no-pager`.
4. Verify the public health and monitoring endpoints, and ensure the private
   endpoints remain blocked.

The script checks ancestry, tracked local changes and its file allowlist.
It attempts code rollback if the backend health check fails. This is not a
database rollback or a comprehensive application/security test. Dependency
updates, schema changes and service/proxy configuration require separate
review and manual deployment. Review the root-owned deployer before changing it;
repository updates do not automatically replace the installed copy.

To pause deployment polling, run
`sudo systemctl disable --now siteguard-deploy.timer`. This does not stop the
backend or monitoring timer. Keep customer registration disabled until the
private pilot has passed its security checks. Restrict GitHub write and workflow
approval access to trusted maintainers.
