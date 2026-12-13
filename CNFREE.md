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
