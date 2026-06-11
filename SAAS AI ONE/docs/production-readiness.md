# AI ONE — Production Readiness Checklist (Module 0)

Gebruik deze checklist vóór de eerste productie-release van Module 0.
Elke sectie correspondeert met een WBS-item uit Fase 0.

---

## Database & Auth (WBS 0.1.2)

- [ ] Supabase project aangemaakt (niet de gratis tier — gebruik Pro voor productie-SLAs)
- [ ] Migratie `001_initial_schema.sql` uitgevoerd
- [ ] RLS getest: log in als twee verschillende tenants en controleer dat elke tenant alleen zijn eigen data ziet
- [ ] `handle_new_user()` trigger getest: signup → tenant + profile worden automatisch aangemaakt
- [ ] Email confirmatie ingeschakeld in Supabase Authentication settings
- [ ] Redirect URL ingesteld: `https://jouw-domein.nl/auth/callback`

## Multi-tenancy (WBS 0.2.2)

- [ ] JWT secret uit Supabase dashboard ingevuld als `JWT_SECRET` in backend
- [ ] Handmatig getest: token van tenant A werkt niet voor data van tenant B (403)
- [ ] Subscription check werkt: trial/active → toegang; inactive/canceled → 403

## Stripe billing (WBS 0.4.1 – 0.4.3)

- [ ] Stripe account in **live mode** (niet test mode)
- [ ] Producten en prijzen aangemaakt in Stripe dashboard
- [ ] `STRIPE_PRICE_ID_STARTER` en `STRIPE_PRICE_ID_PRO` ingevuld in backend env vars
- [ ] Webhook endpoint geregistreerd: `https://jouw-backend.railway.app/api/v1/billing/webhook`
- [ ] Webhook events geselecteerd: checkout.session.completed, customer.subscription.*, invoice.payment_failed
- [ ] `STRIPE_WEBHOOK_SECRET` (`whsec_...`) ingevuld in backend env vars
- [ ] End-to-end test: Stripe test checkout doorlopen → `stripe_status` = active in Supabase

## Frontend deployment (WBS 0.5.1)

- [ ] Vercel project gekoppeld aan GitHub repository
- [ ] Root directory ingesteld op `frontend`
- [ ] Alle `NEXT_PUBLIC_*` env vars ingevuld in Vercel dashboard
- [ ] `NEXT_PUBLIC_APP_URL` = productie-URL (bijv. `https://ai-one.nl`)
- [ ] Custom domein geconfigureerd in Vercel (optioneel)
- [ ] Eerste productie-deploy succesvol
- [ ] Security headers actief — controleer met [securityheaders.com](https://securityheaders.com)

## Backend deployment (WBS 0.5.2)

- [ ] Railway of Render project aangemaakt
- [ ] Root directory ingesteld op `backend`
- [ ] `ENVIRONMENT=production` ingesteld (schakelt Swagger UI uit)
- [ ] `NEXT_PUBLIC_APP_URL` ingesteld = Vercel productie-URL (voor CORS)
- [ ] Health check reageert: `GET /api/v1/health` → 200
- [ ] Logs controleren na deploy op opstartfouten

## CI/CD (WBS 0.6.1)

- [ ] GitHub Actions CI draait groen op de main branch
- [ ] Branch protection rule ingeschakeld: merge naar main vereist groene CI

## Smoke test na go-live

Voer dit handmatig uit na de eerste productie-deploy:

1. **Registratie**: ga naar `/auth/register`, maak een account aan
2. **Email confirmatie**: bevestig de email, wordt doorgestuurd naar `/onboarding`
3. **Onboarding**: vul werkruimtenaam in, wordt doorgestuurd naar `/dashboard`
4. **Upgrade**: ga naar `/dashboard/upgrade`, selecteer een plan
5. **Checkout**: doorloop Stripe Checkout (gebruik Stripe test card `4242 4242 4242 4242`)
6. **Webhook**: controleer in Supabase of `stripe_status` = `active` is voor de tenant
7. **Toegang**: ga terug naar dashboard — geen upgrade-prompt meer zichtbaar
8. **Auth guard**: open een incognito venster en ga naar `/dashboard` → redirect naar `/auth/login`

---

*Checklist voltooid op: ___________*
*Goedgekeurd door: ___________*
