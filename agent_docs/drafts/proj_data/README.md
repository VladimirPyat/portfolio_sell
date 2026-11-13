# Трудозатраты по проектам Cursor

Здесь живут исторические данные о том, сколько реально ушло на проекты: часы по дням, разбор по модулям, копии архитектурных документов. Они нужны оценщику ТЗ в этом репозитории (`portfolio_sell`), поэтому обновлять и смотреть отчёты удобнее **всегда отсюда**, а не из каждого проекта по отдельности.

Скрипты скилла (чистый Python ≥ 3.10, без зависимостей):

```bash
# из корня portfolio_sell
S=agent_docs/drafts/skills/estimate-effort/scripts
OUT=agent_docs/drafts/proj_data
```

Папка `proj_data/` в `.gitignore` (копии чужих README/architecture + отчёты). В git она не попадает.

Если скилл скопирован в `~/.cursor/skills/estimate-effort/`, агент подхватит его по имени. Работать всё равно можно этими же путями из `agent_docs/drafts/…`.

---

## Что лежит в папке

| Путь | Назначение |
|---|---|
| `projects.json` | список проектов Cursor: корень, транскрипты, `skipped`, период |
| `summary.md` | сводная таблица **часов по проектам** (без модулей) |
| `components_catalog.json` | **итог для оценщика**: по каждому проекту свой список модулей и часов |
| `<имя>/docs/` | копии `README.md`, `architecture.md`, `system_design.md` (для агента) |
| `<имя>/effort/` | **зеркало** отчётов (агент пишет сюда) |
| `<корень_проекта>/.effort/` | **канон** в папке самого проекта (после `publish`) |

В зеркале и в каноне одни и те же файлы:

- `effort_report.md` / `effort.json` — грязное время по дням и сессиям  
- `components.json` — правила «путь → компонент»  
- `effort_split.md` / `effort_split.json` — часы по модулям  
- `paths.md` — сводка изменённых путей (вход для агента)

---

## Как считается время

«Грязное» время: промпты + работа агента + короткие паузы (по умолчанию ≤ 30 мин от конца ответа агента до следующего действия) + события журнала терминала в каталоге проекта.

- Работа агента дольше 30 мин за ответ обрезается (скорее всего вы заняты другим).  
- Параллельные чаты на одной шкале **объединяются**, не суммируются.  
- Тексты промптов в отчёты не попадают.  
- Без журнала терминала паузы на ручную проверку приложения выглядят как перерывы.

Журнал терминала (по желанию): сниппет `…/scripts/activity_hook.sh` в `~/.bashrc` → файл `~/.local/state/cursor-effort/activity-YYYY-MM.tsv`. В allowlist хуков проекта должна быть строка `/home/<user>/.local/state/cursor-effort`.

---

## Обычный цикл обновления

Все команды — из корня `/work/portfolio_sell`.

### 1. Найти / обновить список проектов

```bash
python3 $S/effort_projects.py --base /home/vvp/.cursor/projects --out $OUT scan
```

Повторный `scan` обновляет число чатов/промптов и корни, **не сбрасывает** `skipped` и `note`. Новые проекты появляются с `skipped: false`.

### 2. Исключить ненужные (один раз)

```bash
python3 $S/effort_projects.py --out $OUT skip pdf_test vine_base …
python3 $S/effort_projects.py --out $OUT unskip <имя>   # вернуть
```

Или правка `"skipped": true` в `projects.json`. Проекты со `skipped` не входят в `docs` / `time` / `split` / `summary`; их старые файлы на диске не удаляются (чтобы другой проект мог сослаться на них в `components.extra`).

### 3. Документы архитектуры — **ваш терминал**

Читает чужие репозитории; агент это не запускает.

```bash
python3 $S/effort_projects.py --out $OUT docs
```

### 4. Пересчёт часов

```bash
python3 $S/effort_projects.py --out $OUT time
# порог простоя 45 мин:  … time --idle-min 45
```

Пишет в `$OUT/<имя>/effort/` и пытается обновить `<корень>/.effort/`. В чужие репозитории агент писать не может → после `time` из агента нужен `publish` у вас:

```bash
python3 $S/effort_projects.py --out $OUT publish
```

### 5. Разбор по модулям

**Если `components.json` уже есть** — агент не нужен:

```bash
python3 $S/effort_projects.py --out $OUT split    # в конце сам пишет components_catalog.json
python3 $S/effort_projects.py --out $OUT publish
```

**Если правил ещё нет** (новый проект или сильно сменилась структура) — попросить агента со скиллом `estimate-effort`: он читает `$OUT/<имя>/docs/` и `paths.md`, пишет `components.json` в зеркало, затем снова `split` + `publish`.

Пересобрать только итоговый JSON (без пересчёта split):

```bash
python3 $S/effort_projects.py --out $OUT rollup
```

Обратная синхронизация канона в зеркало (когда правили `.effort/` в самом проекте):

```bash
python3 $S/effort_projects.py --out $OUT pull
```

---

## Один проект (без обхода всех)

```bash
python3 $S/effort_time.py --project /work/<проект> --out $OUT/<имя>/effort
python3 $S/effort_split.py paths $OUT/<имя>/effort/effort.json
python3 $S/effort_split.py apply $OUT/<имя>/effort/effort.json $OUT/<имя>/effort/components.json
```

Для текущего репозитория канон: `/work/portfolio_sell/.effort/`.

---

## Связь проектов (пример)

Удалённый предшественник `ltc_26_vine` помечен `skipped: true`. Его часы входят в отчёт `lct_vine_final` одной строкой через `components.json`:

```json
"extra": [{
  "name": "Исследование альтернативной архитектуры (ltc_26_vine)",
  "effort": "../../ltc_26_vine/effort/effort.json"
}]
```

При `publish` такой `effort` копируется в `<проект>/.effort/extra/`, чтобы канон в репозитории был самодостаточным.

---

## Allowlist для агента

В `.cursor/hooks/workspace-allowlist.txt` этого репо должны быть (чтение):

- `/home/vvp/.cursor/projects` — транскрипты  
- `/home/vvp/.local/state/cursor-effort` — журнал терминала  

Чужие корни `/work/<проект>` агенту для записи не открыты: `docs` и `publish` запускаете вы.

---

## Итоговый JSON для оценщика

Файл `components_catalog.json` — главный артефакт «сколько ушло по дисциплинам/модулям».
Модули у проектов разные, поэтому это **не общая таблица**, а список проектов, у каждого свой
массив `components`:

```json
{
  "total_h": 291.5,
  "project_count": 6,
  "projects": [
    {
      "name": "speech_rec_test",
      "period": "2026-08-29 — 2026-09-13",
      "total_h": 86.6,
      "components": [
        {"name": "Модуль: конвейер …", "h": 8.3, "share": 0.1, "prompts": 65},
        {"name": "Обсуждение и анализ без правок файлов", "h": 24.4, "share": 0.28}
      ]
    }
  ],
  "missing_split": []
}
```

Его пишет `split` (в конце) или отдельно `rollup`. Именно его удобно читать оценщику / скриптам калибровки.

## Куда смотреть глазами

| Вопрос | Файл |
|---|---|
| Модули всех проектов (для оценки) | `components_catalog.json` |
| Сколько всего часов по проектам? | `summary.md` |
| Дни и сессии одного проекта | `<имя>/effort/effort_report.md` |
| Модули одного проекта (markdown) | `<имя>/effort/effort_split.md` |
| Кого считаем / кого нет | `projects.json` (`skipped`) |
