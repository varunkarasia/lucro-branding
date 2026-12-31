# Server configuration mirror

Reference copies of the files that live, untracked, in `/opt/frappe_docker`
on the ERP VPS (a clone of upstream [frappe/frappe_docker]). If the server is
ever rebuilt from scratch: clone frappe_docker, copy these in, write a real
`.env` from `env.example`, run `build.sh`, then bring the stack up with the
compose command in `../ci/deploy.sh`.

| file                 | lives at                                            |
|----------------------|-----------------------------------------------------|
| `apps.json`          | `/opt/frappe_docker/apps.json`                      |
| `build.sh`           | `/opt/frappe_docker/build.sh`                       |
| `compose.lucro.yaml` | `/opt/frappe_docker/overrides/compose.lucro.yaml`   |
| `env.example`        | `/opt/frappe_docker/.env` (with the real values)    |

**The real `.env` holds the DB password — it must never be committed.**
This repo is public.

If you change a file here, copy it to the server too (and vice versa):
they do not sync themselves.

[frappe/frappe_docker]: https://github.com/frappe/frappe_docker
