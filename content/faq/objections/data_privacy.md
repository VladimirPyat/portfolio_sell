---
slug: objections-data-privacy
title: Возражения — данные и конфиденциальность
status: draft
topic: data_privacy
kind: objection
site: false
tags: [objection, data_privacy, pd, confidentiality, providers]
---

<!-- HITL: owner reviews every answer and fills every TODO(owner) before the KB goes live. KB only, not rendered on the site. -->

## Наши данные утекут в OpenAI или за рубеж?

<!-- id: obj-data-leak-abroad; tags: [confidentiality, providers, models, russian_models, self_hosted]; case: none; related: [data_privacy-client-materials, tech-provider-blocks]; links: [#lead-form] -->

Помощнику для каталога или FAQ обычно не нужны персональные и чувствительные данные — мы их и не передаём. Если данные не должны покидать Россию, можно использовать российские модели или разместить модель на собственных серверах. Вариант выбираем до начала работ исходя из ваших требований. По умолчанию предлагаем те модели, которые по нашим тестам дают лучшее соотношение цены и качества.

## Мы не хотим передавать вам базу клиентов.

<!-- id: obj-data-no-client-base; tags: [confidentiality, pd, materials]; case: none; related: [data_privacy-client-materials, process-inputs]; links: [#lead-form] -->

И не нужно. Помощнику по каталогу, услугам или FAQ нужны описания товаров и услуг, цены и ответы на типовые вопросы — данные ваших клиентов для этого не требуются.

## Вы будете использовать наши данные или показывать наш проект другим?

<!-- id: obj-data-reuse; tags: [confidentiality, portfolio, ip_rights]; case: none; related: [legal-ip-rights, legal-nda]; links: [#lead-form] -->

Ваши материалы используются только для вашего проекта. Иногда мы просим разрешения показать кейс на своем сайте как демо, это делается только с согласия Заказчика. При необходимости можем подписать отдельный договор о неразглашении, удалить все ваши данные после завершения проекта. Однако рекомендуем в таком случае обязательно сохранять всё это у себя, на случай, если в будущем захотите доработать решение.

## Чат сохраняет мои вопросы — это слежка?

<!-- id: obj-data-chat-logs; tags: [chat, pd, logs, history, policy]; case: none; related: [data_privacy-chat, data_privacy-policy]; links: [/policy.html] -->

Нет. История диалога нужна помощнику, чтобы понимать уточнения, хранится обезличенно — без IP-адреса и контактов — и удаляется примерно через два часа. Вопросы, на которые помощник не нашёл ответа, мы сохраняем обезличенно до 30 дней, чтобы иметь возможность найти ответ. Телефоны, email и Telegram маскируются ещё до отправки в языковую модель, однако мы настоятельно просим не писать эти данные в чат, отправлять только через контакты. Подробнее — в [политике обработки персональных данных](/policy.html).

## Нам по 152-ФЗ такое нельзя.

<!-- id: obj-data-152fz; tags: [pd, compliance, hosting, russian_models]; case: none; related: [data_privacy-lead-data, tech-hosting]; links: [#lead-form] -->
 
Для большинства помощников персональные данные не нужны вовсе: бот отвечает по описаниям товаров и услуг, а заявки собирает отдельная форма. Если обработка персональных данных всё же требуется, подберём вариант с размещением в России — российские модели или модель на ваших серверах. TODO(owner): какие варианты размещения готовы предложить.
