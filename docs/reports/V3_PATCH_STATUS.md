# V3 focused hardening patch

This change addresses inline OTP delivery, rejected-attempt rollback, OTP lock order and purpose binding, basic OTP request limits, database and Redis deadlines, price refresh isolation, worker scheduling, reminder N+1 queries, SSE connection release, public-table RLS and hot-path indexes, dark palette and Render blueprint removal.

Release gate remains pending: real PostgreSQL/Supabase migration, tenant-role RLS, Brevo delivery, actual login and wallet end-to-end tests, query-plan analysis, complete financial worker lease redesign, full browser regression, and performance benchmarks must be verified before declaring production readiness. RLS denies direct non-owner access by default; it does not enforce per-user isolation for an owner-connected API. Never run this migration blindly against a shared production database. No live deployment or financial transaction is authorized by this patch.
