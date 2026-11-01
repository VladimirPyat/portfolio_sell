# FAQ research notes (Stage 1 pre-task)

Status: DRAFT · 2026-10-31 · writer: subagent (FAQ content task) · consumer: owner + @Planner (content contract, `kb`)

Output: `content/faq/{pricing,process,legal,data_privacy,support,tech,cases}.md` + `content/faq/overview.md` (now an index). 30 entries total. Pre-split copy of the old shell: `.trash/faq_overview_before_split_2026-10-31.md`.

## 1. Sources used (read-only web research)

Web access: WebSearch + WebFetch worked from the sandbox (no escalation needed).

RU — AI / chatbot developers and studios:
- BotKraft, «AI-чат-бот 2026: что это, как работает (RAG), сколько стоит» — https://bot-craft.ru/blog/ai-chatbot-2026/
- dima-razrab, «Заказать ИИ-агента для бизнеса» — https://dima-razrab.com/blog/zakazat-ii-agenta
- kalinkindev, «Разработка ИИ-агентов для бизнеса: цены и сроки» — https://kalinkindev.ru/blog/razrabotka-ii-agentov-dlya-biznesa/
- NeuralOps, «Разработка чат-ботов для бизнеса под ключ» (FAQ block) — https://neuralops.ru/services/chat-bot
- Wowcode Studio, «Чат бот с ИИ, нейросети» (FAQ block) — https://wowcode.pro/uslugi/razrabotka-dlya-biznesa-chat-bot-s-ii-neyroseti

RU — ordering custom development (contract, prepayment, warranty, code rights):
- InterLAB, «Гарантии при заказной разработке: что проверить в договоре» — https://interlab.app/blog/garantii-i-dogovor
- vin.team, «Чек-лист: заказ разработки без техдолга» (PDF, seen via search snippet only) — https://vin.team/files/checklist-razrabotka-bez-tehdolga.pdf
- Habr, «Как составить договор на разработку ПО: ТЗ, права на код и расчеты» — https://habr.com/ru/articles/1086682/
- Roboweb, «Как проверить студию разработки до предоплаты» — https://roboweb.team/blog/kak-proverit-studiyu-razrabotki-do-predoplaty/
- vitvet, «10 критических ошибок в контрактах» — https://vitvet.com/articles/razrabotka_po/

RU — self-employed contractor ↔ legal entities:
- ФНС (Татарстан), «Тонкости работы юрлиц и ИП с самозанятыми» — https://www.nalog.gov.ru/rn16/news/smi/9197424/
- МИФНС №46 FAQ, «Документы для юрлиц при работе с самозанятыми» — https://www.n46.ru/faq/kakie-dokumenty-nuzhno-predostavit-zakazchiku-yuridicheskomu-litsu-esli-usluga-o
- Контур, «Инструкция по работе с самозанятыми для юрлиц» — https://kontur.ru/articles/5398
- samozanyatiy.ru, «Самозанятый программист: как работать с компаниями» — https://samozanyatiy.ru/samozanyatiy-ru-samozanyatyj-programmist-kak-rabotat-s-kompaniyami/
- mos.legal, «Права на программный код: … самозанятые» — https://mos.legal/2026/08/15/komu-prinadlezhat-prava-na-programmnyj-kod/

EN — AI agencies and freelance AI developers:
- XenonDev FAQ — https://xenondev.com/faqs
- Demelos AI FAQ — https://www.demelos.com/ai-faq/
- AI Integration Australia FAQ — https://aiintegration.com.au/faq/
- IdeaSolved FAQ — https://www.ideasolved.com/en/faq
- Like a Pro AI Consulting, Terms — https://likeapro.com.au/terms.html
- Patrick Saade, «Work with me» (freelance AI engineer) — https://www.patricksaade.dev/work-with-me/
- The AI Mechanic FAQ (solo dev) — https://theaimechanic.dev/faq
- KrishivLabs FAQ — https://krishivlabs.com/faq
- IP Innominds, AI Chatbot Development FAQ — https://ipinnominds.com/faq.php
- Hire AI Dev FAQ — https://hire-ai-dev.com/faq/

No numbers, prices, terms or wording from these sources were copied into `content/faq/` — they were used only to pick which questions clients ask.

## 2. Open datasets found (names + URLs only; nothing downloaded)

| Dataset | URL | Language / size | Licence (as visible) | Relevance |
|---|---|---|---|---|
| 313Automations/smb-ai-faq | https://huggingface.co/datasets/313Automations/smb-ai-faq | EN, 25 Q&A (8 categories: getting started, chatbots, costs, privacy, implementation, choosing a partner …) | not shown on the fetched page | closest match: SMB owner questions about AI chatbots/agencies |
| 313Automations/faq-schema-examples-service-businesses | https://huggingface.co/datasets/313Automations/faq-schema-examples-service-businesses | EN, 45 buyer Q&A templates, 15 service industries | not checked | answer pattern «answer first → price drivers → next step» |
| bitext/Bitext-customer-support-llm-chatbot-training-dataset | https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset | EN, 26 872 synthetic pairs, 27 intents | not checked | generic support intents; weak fit |
| MakTek/Customer_support_faqs_dataset (mirror: molotsikano/Customer_support_faqs_dataset) | https://huggingface.co/datasets/MakTek/Customer_support_faqs_dataset | EN, 200 FAQ (e-commerce) | «open for personal and commercial use; attribution appreciated» (README) | weak fit (shipping/returns) |
| Evgeny168/ecommerce-support-russian | https://huggingface.co/datasets/Evgeny168/ecommerce-support-russian | RU, 500 instruction pairs (e-commerce support) | MIT per search summary — not verified on page | RU phrasing reference for eval; not about ordering software |
| A11Sunday/support-json-ru | https://huggingface.co/datasets/A11Sunday/support-json-ru | RU, synthetic SaaS support decisions | not checked | possible eval inspiration only |

No open dataset specifically about «ordering software / AI development» in Russian was found. For `dev/eval` the best seed is our own frozen question set written from the patterns below.

## 3. Question patterns → where they came from → FAQ entry

| Pattern | Seen in | Entry id |
|---|---|---|
| How much does it cost / what drives the price | all RU studios, Demelos, AI Integration AU, smb-ai-faq #12 | `pricing-cost` |
| How do I get an estimate; is it free | dima-razrab, Wowcode, NeuralOps, IdeaSolved | `pricing-estimate` |
| Prepayment, payment by stages, red flag «100% upfront» | dima-razrab, InterLAB, vin.team, Demelos, Roboweb | `pricing-payment` |
| Ongoing costs (model usage, hosting) after launch | kalinkindev, AI Integration AU, IdeaSolved, smb-ai-faq #13 | `pricing-running-costs` |
| How to order / process stages | kalinkindev, Wowcode, Patrick Saade | `process-order` |
| How to leave a request (and not in chat) | owner rule (pd-boundary), old overview | `process-lead-form` |
| Quick demo / MVP before full build | dima-razrab («MVP за 5–7 дней»), Hire AI Dev (test risky assumptions early) | `process-demo-evening` |
| How long does it take | all sources | `process-timeline` |
| What do you need from us to start | Patrick Saade, smb-ai-faq #19, Roboweb (materials start the clock) | `process-inputs` |
| What can I ask this assistant | task requirement (bot scope) | `process-assistant-scope` |
| Who will do the work / solo or team | The AI Mechanic, Patrick Saade, vin.team | `legal-who-status` |
| Self-employed: can a company pay you, receipts | ФНС, МИФНС №46, Контур, samozanyatiy.ru | `legal-entities` |
| Do you sign a contract | vin.team, Roboweb, Habr, Контур | `legal-contract` |
| Do you sign NDA | KrishivLabs, Hire AI Dev, IP Innominds, The AI Mechanic, Habr | `legal-nda` |
| Who owns the code | all EN freelancer FAQs, InterLAB, Roboweb, mos.legal | `legal-ip-rights` |
| Where is my data stored | AI Integration AU, IdeaSolved, NeuralOps (152-ФЗ) | `data_privacy-lead-data` |
| What happens with chat text / PD in chat | owner rule (pd-boundary), Demelos (PII redaction) | `data_privacy-chat` |
| How you handle our documents / training on our data | IdeaSolved, Demelos, Like a Pro (DPA), smb-ai-faq #15 | `data_privacy-client-materials` |
| Privacy policy / consent | site pages | `data_privacy-policy` |
| Warranty: what counts as a bug vs new work | InterLAB, Habr, Roboweb, XenonDev | `support-warranty` |
| Support after launch, keeping data current | NeuralOps, AI Integration AU, smb-ai-faq #20 | `support-after-launch` |
| Changes / new features later | KrishivLabs (scope change), InterLAB | `support-changes` |
| Does the bot make things up | smb-ai-faq #6, NeuralOps (RAG), old overview | `tech-no-hallucination` |
| Which models / stack | NeuralOps (incl. RU models for 152-ФЗ), Wowcode | `tech-models` |
| Can it run on our server / where hosted | IP Innominds, Wowcode, AI Integration AU | `tech-hosting` |
| What you don't do / integrations (CRM, 1С) | kalinkindev, dima-razrab, InterLAB («список не входит») | `tech-not-doing` |
| Examples of similar work | smb-ai-faq #25 | `cases-overview`, `cases-for-me` |
| Demo link and what the numbers mean | site case page | `cases-demo` |
| How the order/lead scout works | site case page | `cases-order-scout` |

## 4. TODO(owner) — full list (22)

pricing.md
1. `pricing-cost` — starting price «от …» or a band in ₽, if you are ready to publish it.
2. `pricing-estimate` — how fast you usually reply with an estimate.
3. `pricing-payment` — payment scheme (prepayment yes/no and size; by stages or by result); payment methods (bank transfer, invoice).
4. `pricing-running-costs` — who pays for the model and the server (client accounts or yours); any support subscription.

process.md
5. `process-order` — stages after the estimate: contract, payment, interim demos, acceptance.
6. `process-demo-evening` — paid or free; what the client must send; result format (link, video, test widget).
7. `process-timeline` — typical timelines for a simple assistant and for a project with integrations.
8. `process-inputs` — preferred material formats; which accesses are usually needed.

legal.md
9. `legal-who-status` — do you work alone or involve other contractors.
10. `legal-entities` — closing documents besides the receipt (act, invoice); any restrictions on specific clients.
11. `legal-contract` — written contract or not; whose template; what it fixes (scope, timeline, acceptance, payment).
12. `legal-nda` — do you sign NDA; before/after the first call; your template or the client's.
13. `legal-ip-rights` — transfer of exclusive rights vs licence; from when (stage payment / full payment); source code and access handover; portfolio rights.

data_privacy.md
14. `data_privacy-lead-data` — retention period for lead requests; how to request deletion.
15. `data_privacy-chat` — is chat history stored and for how long (note: `pd-boundary.mdc` says raw text is never persisted — owner to confirm wording).
16. `data_privacy-client-materials` — how materials are transferred, where they are kept during the project, deleted afterwards or not, whether data goes to external LLMs.

support.md
17. `support-warranty` — warranty period yes/no and length; what counts as a defect vs new work.
18. `support-after-launch` — support included in the project; paid support afterwards (subscription / hourly / per request); who updates the data.
19. `support-changes` — how changes are estimated and paid; minimum scope.

tech.md
20. `tech-models` — which models/providers you are ready to name publicly; can a Russian model be chosen.
21. `tech-hosting` — hosting options for client assistants (your server, client server, cloud), country, what the client must provide.
22. `tech-not-doing` — tasks you don't take (industries, project types); integrations you support (CRM, 1С, messengers).

## 5. Suggested tag vocabulary for the KB

Topics (one per file, = front matter `topic`): `pricing`, `process`, `legal`, `data_privacy`, `support`, `tech`, `cases` (+ `index` for `overview.md`).

Case slugs (entry `case:` field): `site-assistant`, `order-scout`, `none`.

Subject tags (entry `tags:`; snake_case, English):
- money: `cost`, `estimate`, `estimate_button`, `payment`, `prepayment`, `receipts`, `running_costs`
- process: `order`, `lead_form`, `contacts`, `demo`, `offer`, `timeline`, `inputs`, `materials`, `assistant_scope`
- legal: `self_employed`, `legal_entity`, `about`, `contract`, `nda`, `ip_rights`, `code`
- data: `pd`, `chat`, `redaction`, `hosting`, `deployment`, `confidentiality`, `policy`, `consent`
- support: `warranty`, `support`, `maintenance`, `data_updates`, `changes`
- tech: `hallucination`, `models`, `stack`, `integrations`, `limits`, `metrics`
- domain: `site_assistant`, `catalog`, `faq`, `leads`, `telegram`, `automation`, `cases`

Note: case slugs use kebab-case (`site-assistant`), the subject tag uses snake_case (`site_assistant`) — Planner may unify.

Page ids (for `links:` → stable ids the bot can cite):

| Page id | Site path |
|---|---|
| `home` | `/index.html` |
| `services` | `/index.html#services` |
| `contacts` | `/index.html#contacts` |
| `lead-form` | `#lead-form` (anchor appears after S0.3; page TBD by Planner) |
| `cases` | `/cases/index.html` |
| `case-order-scout` | `/cases/order-scout.html` |
| `case-site-assistant` | `/cases/site-assistant.html` |
| `about` | `/about.html` |
| `faq` | `/faq.html` |
| `policy` | `/policy.html` |
| `consent` | `/consent.html` |
| `demo-site-assistant` | `http://193.228.139.99/` (from `content/cases/site-assistant.md`) |

## 6. Notes for @Planner (content contract / kb)

- Entry format used: `## <question>` → `<!-- id: <topic>-<kebab>; tags: [..]; case: <slug|none>; links: [..] -->` → 2–5 sentence answer. Front matter: `slug`, `title`, `status: draft`, `topic`, `tags`.
- Links use root-absolute site paths (`/about.html`), while `ai_landing/` pages use relative hrefs — the landing generator must rewrite them per page depth. `#lead-form` is a bare anchor as requested; decide which page hosts it (home vs every page).
- `kb` must never show `TODO(owner)` to visitors: either skip sentences/entries containing it or answer «уточните у владельца» + contacts. Entries that are TODO-only (`legal-contract`, `legal-nda`, `legal-ip-rights`, `support-warranty`) should be excluded from the KB until filled.
- `data_privacy-chat` states that the widget masks contact-like fragments before sending — sourced from `ai_landing/js/widget.js` + `pd_redact.js` (redact-before-send). Keep in sync if the widget changes.
- `process-assistant-scope` describes intended bot scope (site, cases, AI-app development; «Оценить ТЗ» coming soon) — align with the S1 assistant prompt.
- `faq.html` still shows the old 4 entries; regeneration from `content/faq/` is a later @Coder step (not done here).
