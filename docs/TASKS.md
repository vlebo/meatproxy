# Community platform: open tasks

Only what is open or partial. Done work is in git history and the user-facing changelog
(`frontend/src/data/changelog.ts`). HaaS has its own list in `haas/TASKS.md`.

## Public identity
- [~] Privacy / terms: truthful drafts with operator placeholders; need operator + legal review

## Production readiness
- [x] GitHub Actions CI (community, HaaS), a weekly scan and a tag-triggered release workflow (docs/RELEASING.md)
- [ ] Automated accessibility audit (axe) and Lighthouse runs
- [ ] Load test
- [ ] Drop the retired `suggestions` table (remove the `Suggestion` model, add a migration), but only in the deploy
  *after* production runs a release without the feature: a rollback to older code still reads that table

## Expansion (see [expansion.md](expansion.md))
- [ ] Phase 3 · MeatConfessions, then MeatBoard
- [ ] Phase 4 · MeatWire

## Roadmap ideas (deliberately not in V1)
MeatBoard (moderated anonymous, expiring threads), MeatWire (live chat),
MeatConfessions, MeatGames, MeatRadio, MeatZine, MeatMarket, Human Library, MeatCTL,
Infrastructure as Meat, certifications, events. Live chat and anonymous posting need their own moderation and
abuse design before they ship.
