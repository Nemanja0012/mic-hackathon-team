# Deploy a team server with the SEM twins

One script turns a fresh Ubuntu 24.04 VM into a shared server for challenge 3.23:

- GeminiSEM twins from EDMORE (one twin is one microscope, so give each pair its own),
- one MCP server per twin, for Claude Code and other agents,
- JupyterLab, where scripts run next to the twins,
- nginx in front of everything, with a Let's Encrypt certificate and one basic-auth password.

No domain is needed. The script uses sslip.io, where `twin1.1-2-3-4.sslip.io` resolves to `1.2.3.4`.
The twins' own ports (EM API, pages, MCP, Jupyter) listen on 127.0.0.1 only, so they are not reachable from outside.

## 1. Create the VM

What we used: Linode (Akamai), Shared CPU 8 GB, 4 vCPU, 160 GB, Ubuntu 24.04, about $0.072 per hour
(about $5 for three days, prices checked on 15 Dec 2026).

Sizing, from our measurements:

| | Memory | Time |
|---|---|---|
| One idle twin | 200 to 460 MB | |
| One S3-c frame, 2048 x 1536, harness | 1.9 GB peak | 130 s |
| `tests/test_sem.py` | | 2.5 min |

With 8 GB, two or three people can render big frames at the same time. If that is too tight, resize the VM to 16 GB
(Linode: Resize, a few minutes of downtime, everything is kept) and run the script again with more twins.

Add your SSH key when you create the VM. Any provider with Ubuntu 24.04 works.

## 2. Open ports 22, 80 and 443

If the provider has its own firewall in front of the VM (Linode Cloud Firewall, AWS security group), it must allow
TCP 22, 80 and 443. Port 80 is needed for the certificate. Other ports are not needed: everything is on 443.
The script also sets up `ufw` on the VM with the same three ports.

## 3. Run the script

```sh
scp infra/sem-server/setup.sh root@<server-ip>:
ssh root@<server-ip> 'TWINS=2 bash setup.sh'
```

It takes about 5 minutes. At the end it prints the addresses and checks that every service is running.
Settings are at the top of `setup.sh` (`TWINS` from 1 to 4, `DOMAIN`, the EDMORE and MLM3_Challenges commits).
The script is safe to run again, for example with `TWINS=3`: it keeps the password and the certificate.

## 4. Share access

The password is in `/root/mh3-credentials.txt` on the server:

```sh
ssh root@<server-ip> cat /root/mh3-credentials.txt
```

Send the addresses and the password to the team in chat. Never put them in this repo, a PR or an issue.
How the team uses the server: see `docs/TEAM_SERVER.md`.

## Web app (optional)

The team web app (`server/` and `client/`) can run on the same VM, at `https://app.<domain>`, behind the same
login as everything else.

Resources (8 GB VM): two twins use up to 3 GB each at peak, so the app service is limited to 2 GB and 2 parallel jobs.
Change them with `APP_MEM` and `APP_WORKERS`. The app listens on `127.0.0.1:8600` (`APP_PORT`). The script stops if
that port is taken.

First time, from your computer (the repository is private, so the code is copied over ssh, not cloned):

```sh
infra/sem-server/deploy-app.sh root@<server-ip>      # copies the code; says the service does not exist yet
scp infra/sem-server/setup.sh root@<server-ip>:
ssh root@<server-ip> 'TWINS=2 WEBAPP=1 bash setup.sh'
```

`WEBAPP=1` installs Node, makes a separate Python environment for the app (`/opt/mh3/app-venv`, so the twins'
packages are untouched), builds the client, adds the service `mh3-webapp`, adds `app.<domain>` to nginx and the
certificate, and raises nginx's upload limit to the app's limit (`APP_UPLOAD_MB`, default 500, plus 10).

After a change to the app, run `infra/sem-server/deploy-app.sh root@<server-ip>` again. It copies the last commit,
reinstalls dependencies, rebuilds the client and restarts the service. Job results are kept in `/opt/mh3/app-data`.

```sh
systemctl status mh3-webapp
journalctl -u mh3-webapp -f
```

Status: written on 15 Dec 2026 and **not yet run on a server**. The nginx config it generates was checked offline, and
with `WEBAPP=0` it is identical to before.

## Day-to-day admin (as root)

```sh
systemctl status sem-twin@1 sem-mcp@1 mh3-jupyter      # state
journalctl -u sem-twin@1 -f                             # logs
systemctl restart sem-twin@1                            # fresh twin (MCP 1 restarts with it)
htpasswd -B /etc/nginx/htpasswd-mh3 alice               # one more user (or a new password for team)
```

## 5. Delete the VM when done

A powered-off VM is still billed on Linode and most other providers. Delete it.

## Known limits

- JupyterLab gives everyone with the password a shell as user `mh3`. Fine for a team, but do not share the password
  outside it.
- The twins' page and MCP have a `ground_truth` tool and a `/truth` endpoint. Good for learning the twin, not allowed in
  a solution: the secret seeds have no truth.
- Every twin saves its page acquisitions in the same `images/` folder of the EDMORE checkout.
- Tested once, on 15 Dec 2026, on Linode Ubuntu 24.04 (fresh setup by hand, then this script over it, then a restart
  of one twin from the generated service file). A run on a brand-new VM was not tested.
