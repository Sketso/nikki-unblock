# CN-free updater (opt-in)

The package ships a local updater for the seven GeoSite groups used by the
CN-free Nikki profile: ads, GitHub, Twitter/X, Facebook, TikTok, AI (the separate
category-ai-!cn group), and Telegram. It does not replace the default profiles
or start a timer when installing Nipret.

Use `nikki-unblock-cnfree check` to validate the update without installing it,
`nikki-unblock-cnfree refresh` for one run and `nikki-unblock-cnfree enable` for
a daily 04:45 (router local time) update. `disable` removes the task. This
updater requires an existing CN-free runtime profile: exactly the seven
`RULE-SET,nipret-cnfree-…` rules and the corresponding inline providers in
Nikki's mixin, with no remaining GEOSITE rules. Unsupported profiles are
refused rather than modified. No package is installed on demand: curl, ucode
with fs, yq and an existing Nikki/Mihomo are required.

The updater streams past unselected database records, including CN, and
removes the downloaded database before it hands the selection to Mihomo.
The seven full groups (including regex records) are preserved and validated
against the locally generated config. Identical versions do not restart
Nikki. On a changed version, the previous mixin remains available for an
automatic rollback if the service fails its health check.

## Installation and upgrades

A new installation without a previous version or DNS migration marker records
`legacy_setup=0` in the Nipret section. This skips the old cron jobs, rule
migrations, mixin generation and DNS migration on installation and later
upgrades. Existing installations retain the legacy path. The standard LuCI
post-install hook can still reload rpcd. Opening the panel can separately
initialize Nikki rules and managed nodes.

For an existing, configured installation under change control, back up the
package and actual files first. Simulate the local APK upgrade with
`apk add --simulate --no-network --scripts=no --allow-untrusted /path/to/file.apk`
after verifying its digest. If upgrading only this package, repeat without
`--simulate`. Check for a pending `/etc/uci-defaults/90-nikki-unblock` before
the upgrade and stop if present. Move the newly installed defaults file to
the private backup before reboot. Skipping hooks also skips the panel's own
snapshot and last_ver update. Verify file modes, the active configuration,
cron and the complete ordered rule list. An APK downgrade alone does not
restore locally edited package files.

The updater needs an explicit subcommand. A low-memory check fails before
scheduling. The rollback watchdog uses a 100-second timeout and restores
the previous mixin only if the failed candidate is still in place.
