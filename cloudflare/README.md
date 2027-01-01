# Rusvine Cloudflare migration (in progress)

Original Python source remains on main and backup branch `backup-before-cloudflare-migration-2027-01-01`.

## D1 setup required
Create a Cloudflare D1 database named `rusvine-db`, apply `cloudflare/migrations/0001_initial.sql`, then add a Worker D1 binding named `DB`. Set Worker secrets/vars `BOT_TOKEN`, `ADMIN_ID`, and `WEBHOOK_SECRET`.

This initial port includes webhook secret validation, D1 user registration, manual subscription approval/rejection, subscription status, admin pending/users/statistics, strategy preference toggles, and global pause/resume. Signal scanning, all strategy calculations, chart rendering, TP/SL tracking and full performance reports still need porting. Do not switch the production bot yet.
