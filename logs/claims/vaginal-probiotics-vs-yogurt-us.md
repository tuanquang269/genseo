# MB1201-1 claim check — 2026-12-02

Format: claim | source URL | fetched+confirmed Y/N

1. CDC does not support probiotic products as replacement or adjunctive BV therapy on reviewed evidence | https://www.cdc.gov/std/treatment-guidelines/bv.htm | Y — fetched CDC guidance.
2. CDC recommends treatment for symptomatic BV and reevaluation if symptoms recur | https://www.cdc.gov/std/treatment-guidelines/bv.htm | Y.
3. CDC recommends treating symptomatic BV during pregnancy | https://www.cdc.gov/std/treatment-guidelines/bv.htm | Y.
4. Yogurt standard requires L. delbrueckii subsp. bulgaricus and S. thermophilus starter cultures | https://www.law.cornell.edu/cfr/text/21/131.200 | Y — fetched regulation.
5. Live-culture labeling has viability criteria; post-culturing inactivation requires does-not-contain-live-cultures wording | https://www.law.cornell.edu/cfr/text/21/131.200 | Y.
6. Benefits cannot be assumed to transfer between probiotic types | https://www.nccih.nih.gov/health/probiotics-usefulness-and-safety | Y.
7. Severe illness and compromised immunity increase probiotic safety concerns | https://www.nccih.nih.gov/health/probiotics-usefulness-and-safety | Y.
8. Yogurt trial compared live L. acidophilus yogurt with pasteurized yogurt, randomized 46, seven completed entire protocol | https://pubmed.ncbi.nlm.nih.gov/8930233/ | Y — primary abstract fetched through Europe PMC EXT_ID:8930233 API.
9. Yogurt authors concluded enriched yogurt may have reduced BV episodes; not evidence for every yogurt or FloraFresh | https://pubmed.ncbi.nlm.nih.gov/8930233/ | Y — primary abstract, explicit limited applicability.
10. Lactin-V trial randomized 228 participants after vaginal metronidazole, using vaginal L. crispatus CTV-05 | https://pubmed.ncbi.nlm.nih.gov/32402161/ | Y — primary abstract fetched through Europe PMC EXT_ID:32402161 API.
11. Lactin-V recurrence at 12 weeks was 30% vs 45% placebo | https://pubmed.ncbi.nlm.nih.gov/32402161/ | Y — primary abstract.
12. Neither cited trial tested FloraFresh oral gummies | https://pubmed.ncbi.nlm.nih.gov/32402161/ ; https://pubmed.ncbi.nlm.nih.gov/8930233/ | Y — preparations verified in both abstracts.
13. FloraFresh contains SNZ-1969 Bacillus coagulans, vitamin C and pineapple fruit powder with bromelain | https://cdn.shopify.com/s/files/1/0810/1563/6283/files/4_f2751c83-d6bf-44ed-8f21-c51d7ee1f4e7.png?v=1793094688 | Y — fetched and visually read ingredient graphic; cross-checked approved Supplement Facts transcription in scripts/florafresh_rules.py and docs/FLORAFRESH_FORMULA_GUARD.md. Graphic's conflicting sugar-free badge rejected.
14. FloraFresh label record includes maltitol and isomalt; do not describe as sugar-free | https://wellnessnest.co/products/florafresh-vaginal-probiotics-gummies | Y for approved local label record ONLY — scripts/florafresh_rules.py --brief read; Kevin-confirmed label transcription identified in docs/FLORAFRESH_FORMULA_GUARD.md. Current PDP copy is NOT supporting evidence. Draft explicitly attributes this to approved label record. No dose claims included.
15. FloraFresh price $49.99 and available | https://wellnessnest.co/products/florafresh-vaginal-probiotics-gummies.js | Y — live JSON price 4999, available true.
16. Product and two collection links plus related BV article exist | https://wellnessnest.co/collections/womens-essentials-collection ; https://wellnessnest.co/collections/best-seller ; https://wellnessnest.co/blogs/news/probiotics-for-bv-do-they-actually-work-us-2026 | Y — browser-UA HTTP 200; draft gate checks product and author.

Research limitations: WebSearch returned no results; no SERP rankings or PAA discovery claimed. NIH ODS fetch returned 403; its claims not used. The misnamed FloraFresh Fact.png is testimonials, not a Supplement Facts panel; not cited for formula. Public ingredient graphic contains misleading sugar-free marketing, explicitly rejected in favor of approved label record. No testimonials, efficacy badges, sales counts, sugar amounts or dosing claims copied.

Template:EDITORIAL (ticket designation). Images: ima2 $0 subscription (standing approval), four QC PASS, visually checked. Persona seq 203; no picker warnings. No first-hand treatment claims.
