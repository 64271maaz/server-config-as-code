# Repair plan for two differences

Status: WRITTEN, NOT RUN. These commands are for review. They were not run on any real server.

## Repair 1: feed cron on api-02 (most dangerous)

Finding: api-02 has the two feed-sync cron jobs in user `kathavan`. The baseline says the api role has no crontab, and feed jobs must run on one server only (feed-01). Both servers import every episode twice.

Fix: remove the `kathavan` crontab on api-02 only. Leave feed-01 unchanged.

```yaml
- name: Remove feed-sync cron from api-02
  hosts: api-02
  become: true
  tasks:
    - name: Back up kathavan crontab
      ansible.builtin.shell: crontab -u kathavan -l > /root/kathavan-crontab-backup.txt 2>/dev/null || true
      changed_when: false

    - name: Remove kathavan crontab
      ansible.builtin.command: crontab -u kathavan -r
```

Verify after the change: `crontab -u kathavan -l` should say "no crontab for kathavan".

## Repair 2: former employee account sanjib (api-01, api-02)

Finding: `sanjib` (UID 1104, sudo) is active on api-01 and api-02. Debasish removed the account from api-03, api-04, web-01 and web-02 on 2026-10-31, but not from these two.

Fix: lock the account, archive the home directory, then remove the account.

```yaml
- name: Remove former employee sanjib
  hosts: api-01:api-02
  become: true
  tasks:
    - name: Lock sanjib account
      ansible.builtin.user:
        name: sanjib
        password_lock: true

    - name: Archive sanjib home directory
      ansible.builtin.archive:
        path: /home/sanjib
        dest: /root/sanjib-home-backup-{{ inventory_hostname }}.tgz
      ignore_errors: true

    - name: Remove sanjib account and home
      ansible.builtin.user:
        name: sanjib
        state: absent
        remove: true
```

Verify after the change: `getent passwd sanjib` returns nothing, and `sudo -l -U sanjib` fails.

## How to test (without a real server)

1. Check syntax: `ansible-playbook --syntax-check repair.yml`
2. Dry run against a test VM with the same OS (Ubuntu 22.04) and a copy of the snapshot state, using `--check`: `ansible-playbook -i test-inventory.ini repair.yml --check`
3. Never run against the production inventory until the change is approved.

## Approval

Both repairs need an approved change record. The account removal needs the platform lead (Debasish) to confirm that sanjib's access must end and that no other system depends on his account.