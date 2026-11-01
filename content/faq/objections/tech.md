---
slug: objections-tech
title: Возражения — технологии и модели
status: draft
topic: tech
kind: objection
site: false
tags: [objection, tech, models, providers, hallucination, compliance]
---

<!-- HITL: owner reviews every answer and fills every TODO(owner) before the KB goes live. KB only, not rendered on the site. -->
<!-- Hard rule for the assistant: never recommend VPN or any means of bypassing blocks; on a direct question answer that we follow the law and do not use them. -->

## ChatGPT и так всё умеет. Зачем нам вы?

<!-- id: obj-tech-chatgpt-enough; tags: [models, quality, hallucination]; case: site-assistant; related: [tech-models, tech-no-hallucination]; links: [/cases/site-assistant.html] -->

ChatGPT не знает ваших цен, ассортимента и условий — и может уверенно ответить неправильно. Мы связываем модель с вашими данными и ограничиваем её, чтобы она отвечала только по ним, не уходила в посторонние темы и не поддавалась на провокации.

## Боты всё равно врут.

<!-- id: obj-tech-bots-lie; tags: [hallucination, quality, catalog]; case: site-assistant; related: [tech-no-hallucination]; links: [/cases/site-assistant.html] -->

Врут боты, которым разрешено отвечать «из головы». У нас ответ собирается из ваших материалов, а если данных нет, помощник честно говорит об этом и предлагает связаться с вами. В кейсе с каталогом в ответ попадают только товары из реальной базы.

## А если бот скажет клиенту что-то не то?

<!-- id: obj-tech-wrong-answer; tags: [quality, risk, testing]; case: none; related: [tech-no-hallucination, support-warranty]; links: [#lead-form] -->

Помощник отвечает только по согласованной базе знаний, а перед запуском мы проверяем его на наборе реальных вопросов, в том числе каверзных. Вопросы без ответа сохраняются, чтобы вы видели, чего не хватает в базе. TODO(owner): как быстро исправляются ошибки после запуска.

## Что будет, если OpenAI или Anthropic заблокируют?

<!-- id: obj-tech-provider-ban; tags: [providers, sanctions, russian_models, chinese_models, self_hosted]; case: none; related: [tech-provider-blocks]; links: [#lead-form] -->

Мы не привязываем помощника к одному поставщику: модель меняется через настройку, без переписывания кода. Есть легальные способы подключения к американским моделям через посредников, китайские модели (часть из них можно оплачивать российскими картами) и российские модели, которые хорошо справляются со многими задачами. Для больших объёмов — размещение модели на собственных серверах.

## Просто подключите всё через VPN, все так делают.

<!-- id: obj-tech-vpn; tags: [compliance, providers, sanctions, vpn, bypass]; case: none; related: [tech-no-bypass]; links: [] -->

Мы соблюдаем законы и не используем средства для обхода блокировок — и не советуем их. Для доступа к моделям есть легальные варианты: подключение через посредников, китайские и российские модели, размещение модели на собственных серверах. Подберём вариант под вашу задачу.

## Российские модели слабые.

<!-- id: obj-tech-russian-models-weak; tags: [russian_models, models, quality]; case: none; related: [tech-models, tech-provider-documents]; links: [#lead-form] -->

Для многих задач — ответы по каталогу, FAQ, обработка заявок — российских моделей вполне достаточно, а с документами для юрлиц у них проще. Мы можем проверить несколько моделей на ваших реальных вопросах и выбрать ту, что даёт лучший результат за разумные деньги.

## Нам нужны закрывающие документы за оплату модели.

<!-- id: obj-tech-documents; tags: [documents, legal_entity, providers, russian_models]; case: none; related: [tech-provider-documents]; links: [#lead-form] -->

Если документы принципиальны, лучше выбрать российскую модель — её поставщики работают с юрлицами по договору. Часть российских посредников, подключающих зарубежные модели, тоже предоставляет документы. TODO(owner): каких поставщиков готовы рекомендовать.
