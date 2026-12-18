# Exploratory Testing Charters · P02 VoiceOfCustomer

1. **Charter 1 (Role Isolation & RBAC · G8/G12):** Explore `/login`, `/submit`, `/results`, `/report`, `/telemetry` across `staff1`, `staff2`, `reviewer1`, `admin1` to confirm zero cross-staff data leakage and proper 403/redirect behavior.
2. **Charter 2 (Boundary Rules & Precedence · R1–R4/G7):** Probe exact 3-point boundaries and conflicting rules (e.g. `INVALID` vs `ALERT` vs `WARN`) through UI submission and reviewer override (`G9`).
3. **Charter 3 (Urgent Queue & Resilience · G3/G11):** Submit concurrent normal + urgent batches, inspect `/telemetry` NGINX upstream distribution (`mock-ai-0` / `mock-ai-1`), and verify daily report OK-rate threshold (`60.0%`) + CSV download.
