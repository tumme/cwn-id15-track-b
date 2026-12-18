# Exploratory Testing Notes · P02 VoiceOfCustomer

- Verified `/login` role chips (`staff1`, `staff2`, `reviewer1`, `admin1`) and clean redirect from `/` when unauthenticated.
- Verified `submit-urgent` checkbox visibility, batch validation errors, and immediate redirect to `/results` with live scan animation and rule explanations (`explainStatus`).
- Verified `rules-explain.test.mjs` passes 100% across exhaustive boundary grid (`node --test hw/test/rules-explain.test.mjs`).
